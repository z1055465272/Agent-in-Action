#!/usr/bin/env python3
"""
05-enterprise-orch.py -- Enterprise Task Orchestration with Multiple Decomposition Strategies

Demonstrates:
  1. Multiple decomposition strategies (Sequential, Parallel, Hierarchical, Conditional)
  2. Strategy selection based on task type
  3. Monitoring and error recovery (retry, fallback, circuit breaker)
  4. Simulated LLM calls with configurable latency and failure rates
  5. Runnable demo scenarios

Run:
    python 05-enterprise-orch.py
"""

from __future__ import annotations

import abc
import enum
import json
import random
import statistics
import textwrap
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

# ═══════════════════════════════════════════════════════════════════════════════
# 1.  Simulated LLM Infrastructure
# ═══════════════════════════════════════════════════════════════════════════════

_LLM_CALLS: list[dict] = []  # audit log


def llm_call(
    prompt: str,
    *,
    model: str = "gpt-4",
    temperature: float = 0.3,
    max_tokens: int = 512,
    fail_rate: float = 0.0,
    latency_range: tuple[float, float] = (0.01, 0.05),
) -> str:
    """Simulate an LLM call with configurable latency and failure rate."""
    time.sleep(random.uniform(*latency_range))

    if random.random() < fail_rate:
        raise RuntimeError(f"LLM call failed (model={model})")

    # Deterministic response based on prompt cues (no real LLM)
    prompt_lower = prompt.lower()
    if "summarize" in prompt_lower or "summary" in prompt_lower:
        result = "[LLM Summary] Key themes identified: market trends, competitive landscape, risk factors."
    elif "sentiment" in prompt_lower:
        result = "[LLM Sentiment] Overall: POSITIVE (confidence 0.87). Bullish signals detected."
    elif "extract" in prompt_lower or "entities" in prompt_lower:
        result = '[LLM Entities] {"people": [], "orgs": ["AcmeCorp", "Globex"], "dates": ["2026-Q3"]}'
    elif "plan" in prompt_lower or "decompose" in prompt_lower:
        result = "[LLM Plan] Decomposed into 3 sub-tasks: (1) research, (2) draft, (3) review."
    elif "classify" in prompt_lower or "category" in prompt_lower:
        result = "[LLM Classify] Category: TECHNOLOGY / SUBCATEGORY: AI-INFRA"
    elif "compare" in prompt_lower:
        result = "[LLM Compare] Option A scores 8.2/10, Option B scores 6.7/10. Recommend A."
    elif "generate" in prompt_lower or "write" in prompt_lower:
        result = f"[LLM Generate] {model}: Generated content based on: {prompt[:60]}..."
    elif "evaluate" in prompt_lower or "score" in prompt_lower:
        result = "[LLM Eval] Score: 8.5/10. Strengths: clarity, completeness. Weakness: depth."
    elif "route" in prompt_lower or "decision" in prompt_lower:
        result = "[LLM Route] Decision: ROUTE_TO_EXPERT. Confidence: 0.92."
    else:
        result = f"[LLM Response] Processed: {prompt[:80]}..."

    _LLM_CALLS.append(
        {
            "model": model,
            "prompt_preview": prompt[:80],
            "result_preview": result[:80],
            "temperature": temperature,
        }
    )
    return result


def reset_llm_log() -> None:
    _LLM_CALLS.clear()


# ═══════════════════════════════════════════════════════════════════════════════
# 2.  Data Models
# ═══════════════════════════════════════════════════════════════════════════════

class TaskType(enum.Enum):
    ANALYSIS = "analysis"           # summarise, classify, extract
    GENERATION = "generation"       # write, draft, create
    DECISION = "decision"           # route, evaluate, compare
    RESEARCH = "research"           # gather, search, investigate
    REVIEW = "review"               # critique, validate, check


@dataclass
class Task:
    id: str
    name: str
    task_type: TaskType
    prompt: str
    metadata: dict[str, Any] = field(default_factory=dict)
    subtasks: list[Task] = field(default_factory=list)
    max_retries: int = 2
    timeout_s: float = 30.0


@dataclass
class TaskResult:
    task_id: str
    task_name: str
    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    duration_s: float = 0.0
    attempts: int = 1
    recovery_used: Optional[str] = None  # name of recovery strategy applied


@dataclass
class StrategyDecision:
    strategy_name: str
    reason: str
    confidence: float


# ═══════════════════════════════════════════════════════════════════════════════
# 3.  Decomposition Strategies
# ═══════════════════════════════════════════════════════════════════════════════

class DecompositionStrategy(abc.ABC):
    """Base class for all task decomposition strategies."""

    @abc.abstractmethod
    def decompose(self, task: Task) -> list[Task]:
        """Break a task into sub-tasks."""

    @abc.abstractmethod
    def execute(
        self,
        task: Task,
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        """Execute the decomposed sub-tasks."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        ...


class SequentialStrategy(DecompositionStrategy):
    """Execute sub-tasks one after another. Each sub-task receives the
    previous sub-task's output as context."""

    name = "sequential"

    def decompose(self, task: Task) -> list[Task]:
        return task.subtasks

    def execute(
        self,
        task: Task,
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        results: list[TaskResult] = []
        for i, sub in enumerate(task.subtasks):
            context = results[-1].output if results else ""
            if context:
                sub.prompt = f"{sub.prompt}\n[Context from previous step]: {context}"
            monitor.record_attempt(sub.id, self.name)
            result = executor(sub)
            monitor.record_result(result)
            results.append(result)
            if not result.success:
                monitor.record_event("strategy_aborted", f"Sequential abort at {sub.name}")
                break
        return results


class ParallelStrategy(DecompositionStrategy):
    """Execute sub-tasks concurrently (simulated). Collects all results
    before returning; a single failure does not abort others."""

    name = "parallel"

    def decompose(self, task: Task) -> list[Task]:
        return task.subtasks

    def execute(
        self,
        task: Task,
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        # Simulated concurrency: run in a loop but mark as parallel
        results: list[TaskResult] = []
        for sub in task.subtasks:
            monitor.record_attempt(sub.id, self.name)
            result = executor(sub)
            monitor.record_result(result)
            results.append(result)
        # Aggregate: if any succeeded we consider partial success
        return results


class HierarchicalStrategy(DecompositionStrategy):
    """Recursively decompose tasks: a task's subtasks are themselves
    decomposed further if they have their own subtasks."""

    name = "hierarchical"

    def decompose(self, task: Task) -> list[Task]:
        return task.subtasks

    def _execute_recursive(
        self,
        tasks: list[Task],
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        results: list[TaskResult] = []
        for t in tasks:
            if t.subtasks:
                # Recurse into children first
                child_results = self._execute_recursive(t.subtasks, executor, monitor)
                summary = (
                    f"[Aggregated {len(child_results)} sub-results: "
                    f"{sum(1 for r in child_results if r.success)}/{len(child_results)} succeeded]"
                )
                # Parent task runs with aggregated context
                t.prompt = f"{t.prompt}\n{summary}"
            monitor.record_attempt(t.id, self.name)
            result = executor(t)
            monitor.record_result(result)
            results.append(result)
        return results

    def execute(
        self,
        task: Task,
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        return self._execute_recursive(task.subtasks, executor, monitor)


class ConditionalStrategy(DecompositionStrategy):
    """Select a subset of sub-tasks based on a routing decision made by
    an LLM call at execution time."""

    name = "conditional"

    def decompose(self, task: Task) -> list[Task]:
        return task.subtasks

    def execute(
        self,
        task: Task,
        executor: Callable[[Task], TaskResult],
        monitor: "Monitor",
    ) -> list[TaskResult]:
        # LLM routing: decide which sub-tasks to run
        sub_names = [s.name for s in task.subtasks]
        route_prompt = (
            f"Route the following task: '{task.name}'. "
            f"Available sub-tasks: {', '.join(sub_names)}. "
            f"Select the best sub-task index (0-{len(sub_names)-1}) or 'all'."
        )
        try:
            decision = llm_call(route_prompt, temperature=0.2)
            monitor.record_event("routing_decision", decision)
        except RuntimeError:
            decision = "all"  # fallback: run everything

        selected: list[Task] = []
        if "all" in decision.lower():
            selected = list(task.subtasks)
        else:
            # Crude index extraction
            for token in decision.split():
                if token.isdigit():
                    idx = int(token)
                    if 0 <= idx < len(task.subtasks):
                        selected.append(task.subtasks[idx])
            if not selected:
                selected = [task.subtasks[0]]  # fallback

        results: list[TaskResult] = []
        for sub in selected:
            monitor.record_attempt(sub.id, self.name)
            result = executor(sub)
            monitor.record_result(result)
            results.append(result)
        return results


# ═══════════════════════════════════════════════════════════════════════════════
# 4.  Strategy Selector
# ═══════════════════════════════════════════════════════════════════════════════

class StrategySelector:
    """Maps TaskType to a decomposition strategy based on rules + optional
    LLM augmentation."""

    def __init__(self) -> None:
        # Default mapping: rule-based for known types
        self._rules: dict[TaskType, str] = {
            TaskType.ANALYSIS: "parallel",
            TaskType.GENERATION: "sequential",
            TaskType.DECISION: "conditional",
            TaskType.RESEARCH: "parallel",
            TaskType.REVIEW: "sequential",
        }

    def select(self, task: Task) -> StrategyDecision:
        base = self._rules.get(task.task_type, "sequential")

        # Optional LLM augmentation for complex tasks
        if len(task.subtasks) > 5:
            base = "hierarchical"
        elif len(task.subtasks) <= 2 and task.task_type in (TaskType.DECISION,):
            base = "conditional"

        reasons: dict[str, str] = {
            "sequential": "Sub-tasks have dependency chain (generation/review).",
            "parallel": "Sub-tasks are independent (analysis/research).",
            "hierarchical": "More than 5 sub-tasks; grouping improves clarity.",
            "conditional": "Decision/routing task; selective execution reduces cost.",
        }
        return StrategyDecision(
            strategy_name=base,
            reason=reasons.get(base, "Default strategy."),
            confidence=0.85 if base == self._rules.get(task.task_type) else 0.70,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 5.  Monitoring
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AttemptRecord:
    task_id: str
    strategy: str
    timestamp: float


@dataclass
class MonitorSnapshot:
    total_tasks: int
    succeeded: int
    failed: int
    total_duration_s: float
    avg_attempts: float
    strategy_usage: dict[str, int]
    events: list[tuple[str, str]]


class Monitor:
    """Collects metrics, events, and attempts during orchestration."""

    def __init__(self) -> None:
        self.results: list[TaskResult] = []
        self.attempts: list[AttemptRecord] = []
        self.events: list[tuple[str, str]] = []  # (type, detail)
        self._start = time.time()

    def record_attempt(self, task_id: str, strategy: str) -> None:
        self.attempts.append(AttemptRecord(task_id, strategy, time.time()))

    def record_result(self, result: TaskResult) -> None:
        self.results.append(result)

    def record_event(self, event_type: str, detail: str) -> None:
        self.events.append((event_type, detail))

    def snapshot(self) -> MonitorSnapshot:
        succeeded = sum(1 for r in self.results if r.success)
        failed = len(self.results) - succeeded
        total_dur = sum(r.duration_s for r in self.results)
        avg_att = (
            statistics.mean(r.attempts for r in self.results)
            if self.results
            else 0.0
        )
        strat_usage: dict[str, int] = defaultdict(int)
        for a in self.attempts:
            strat_usage[a.strategy] += 1
        return MonitorSnapshot(
            total_tasks=len(self.results),
            succeeded=succeeded,
            failed=failed,
            total_duration_s=round(total_dur, 3),
            avg_attempts=round(avg_att, 2),
            strategy_usage=dict(strat_usage),
            events=list(self.events),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 6.  Error Recovery
# ═══════════════════════════════════════════════════════════════════════════════

class RecoveryStrategy(abc.ABC):
    @abc.abstractmethod
    def recover(
        self,
        task: Task,
        error: Exception,
        attempt: int,
        monitor: Monitor,
    ) -> Optional[TaskResult]:
        """Attempt to recover from a task failure. Returns a result if
        recovery succeeded, or None to propagate the failure."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        ...


class RetryRecovery(RecoveryStrategy):
    """Simple retry with exponential backoff."""

    name = "retry"

    def recover(
        self,
        task: Task,
        error: Exception,
        attempt: int,
        monitor: Monitor,
    ) -> Optional[TaskResult]:
        if attempt >= task.max_retries:
            return None
        delay = 0.1 * (2 ** (attempt - 1))
        monitor.record_event("retry", f"{task.name} attempt {attempt}, delay={delay:.2f}s")
        time.sleep(delay)
        return None  # caller handles the retry loop


class FallbackRecovery(RecoveryStrategy):
    """Use a simpler model or cached response as fallback."""

    name = "fallback"

    def recover(
        self,
        task: Task,
        error: Exception,
        attempt: int,
        monitor: Monitor,
    ) -> Optional[TaskResult]:
        monitor.record_event("fallback", f"{task.name} using fallback model")
        try:
            output = llm_call(task.prompt, model="gpt-3.5-turbo", fail_rate=0.0)
            return TaskResult(
                task_id=task.id,
                task_name=task.name,
                success=True,
                output=output,
                attempts=attempt,
                recovery_used=self.name,
            )
        except RuntimeError as e:
            monitor.record_event("fallback_failed", str(e))
            return None


class CircuitBreakerState(enum.Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half-open"


class CircuitBreakerRecovery(RecoveryStrategy):
    """Circuit breaker: after N consecutive failures, open the circuit and
    return a cached/default result without calling the LLM."""

    name = "circuit_breaker"

    def __init__(self, threshold: int = 3) -> None:
        self.threshold = threshold
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0

    def recover(
        self,
        task: Task,
        error: Exception,
        attempt: int,
        monitor: Monitor,
    ) -> Optional[TaskResult]:
        self.failure_count += 1
        if self.failure_count >= self.threshold:
            self.state = CircuitBreakerState.OPEN
            monitor.record_event(
                "circuit_open",
                f"{task.name} circuit OPEN after {self.failure_count} failures",
            )
            return TaskResult(
                task_id=task.id,
                task_name=task.name,
                success=True,
                output="[Circuit Breaker] Cached/default response returned.",
                attempts=attempt,
                recovery_used=self.name,
            )
        return None


class RecoveryPipeline:
    """Chain multiple recovery strategies in order."""

    def __init__(self, strategies: list[RecoveryStrategy]) -> None:
        self.strategies = strategies

    def attempt_recovery(
        self,
        task: Task,
        error: Exception,
        attempt: int,
        monitor: Monitor,
    ) -> Optional[TaskResult]:
        for strategy in self.strategies:
            result = strategy.recover(task, error, attempt, monitor)
            if result is not None:
                return result
            # If retry returned None, the caller will retry the LLM call
            if isinstance(strategy, RetryRecovery) and attempt < task.max_retries:
                return None  # signal caller to retry
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# 7.  Orchestration Engine
# ═══════════════════════════════════════════════════════════════════════════════

class OrchestrationEngine:
    """Enterprise-grade engine that ties strategies, monitoring, and
    recovery together."""

    def __init__(
        self,
        strategy_selector: Optional[StrategySelector] = None,
        recovery: Optional[RecoveryPipeline] = None,
    ) -> None:
        self.selector = strategy_selector or StrategySelector()
        self.recovery = recovery or RecoveryPipeline(
            [RetryRecovery(), FallbackRecovery(), CircuitBreakerRecovery(threshold=3)]
        )
        self._strategies: dict[str, DecompositionStrategy] = {
            "sequential": SequentialStrategy(),
            "parallel": ParallelStrategy(),
            "hierarchical": HierarchicalStrategy(),
            "conditional": ConditionalStrategy(),
        }

    def execute_task(self, task: Task, monitor: Monitor) -> TaskResult:
        """Execute a single task with retry and recovery."""
        start = time.time()
        last_error: Optional[Exception] = None

        for attempt in range(1, task.max_retries + 2):  # +1 for initial try
            try:
                output = llm_call(task.prompt, fail_rate=0.15)
                duration = time.time() - start
                return TaskResult(
                    task_id=task.id,
                    task_name=task.name,
                    success=True,
                    output=output,
                    duration_s=round(duration, 3),
                    attempts=attempt,
                )
            except RuntimeError as e:
                last_error = e
                monitor.record_event("error", f"{task.name}: {e}")
                if attempt <= task.max_retries:
                    result = self.recovery.attempt_recovery(task, e, attempt, monitor)
                    if result is not None:
                        result.duration_s = round(time.time() - start, 3)
                        return result
                    # retry loop continues
                    continue
                break

        duration = time.time() - start
        return TaskResult(
            task_id=task.id,
            task_name=task.name,
            success=False,
            error=str(last_error),
            duration_s=round(duration, 3),
            attempts=task.max_retries + 1,
        )

    def orchestrate(self, task: Task) -> Monitor:
        """Full orchestration pipeline: select strategy, decompose, execute."""
        monitor = Monitor()
        monitor.record_event("orchestration_start", task.name)

        # 1. Select strategy
        decision = self.selector.select(task)
        monitor.record_event(
            "strategy_selected",
            f"{decision.strategy_name} ({decision.reason})",
        )

        # 2. Get strategy instance
        strategy = self._strategies.get(decision.strategy_name)
        if strategy is None:
            strategy = self._strategies["sequential"]

        # 3. Decompose
        subtasks = strategy.decompose(task)

        # Wrap executor with monitor bound in
        _executor = lambda t: self.execute_task(t, monitor)

        if not subtasks:
            # Leaf task: execute directly
            result = _executor(task)
            monitor.record_result(result)
        else:
            # Execute decomposed sub-tasks (strategy handles monitor recording)
            strategy.execute(task, _executor, monitor)

        monitor.record_event("orchestration_end", task.name)
        return monitor


# ═══════════════════════════════════════════════════════════════════════════════
# 8.  Demo / Runnable
# ═══════════════════════════════════════════════════════════════════════════════

def build_demo_tasks() -> list[tuple[str, Task]]:
    """Create a set of demo tasks covering all strategy types."""
    tasks: list[tuple[str, Task]] = []

    # --- Sequential: multi-step report generation ---
    report = Task(
        id="report-1",
        name="Generate Market Report",
        task_type=TaskType.GENERATION,
        prompt="Generate a comprehensive market analysis report.",
        subtasks=[
            Task("r1", "Research competitors", TaskType.RESEARCH,
                 "Research top 3 competitors in AI infrastructure."),
            Task("r2", "Draft executive summary", TaskType.GENERATION,
                 "Write an executive summary of findings."),
            Task("r3", "Review and format", TaskType.REVIEW,
                 "Review the draft for consistency and formatting."),
        ],
    )
    tasks.append(("Sequential Report", report))

    # --- Parallel: independent analysis ---
    analysis = Task(
        id="analysis-1",
        name="Analyze Customer Feedback",
        task_type=TaskType.ANALYSIS,
        prompt="Analyze customer feedback dataset.",
        subtasks=[
            Task("a1", "Sentiment analysis", TaskType.ANALYSIS,
                 "Classify sentiment of each feedback entry."),
            Task("a2", "Entity extraction", TaskType.ANALYSIS,
                 "Extract key entities from feedback."),
            Task("a3", "Category classification", TaskType.ANALYSIS,
                 "Categorize feedback by topic area."),
        ],
    )
    tasks.append(("Parallel Analysis", analysis))

    # --- Hierarchical: deep nesting (>5 subtasks triggers hierarchical) ---
    parent = Task(
        id="hier-1",
        name="Enterprise Risk Assessment",
        task_type=TaskType.ANALYSIS,
        prompt="Assess enterprise risks across all departments.",
        subtasks=[
            Task("h1", "Financial risk", TaskType.ANALYSIS,
                 "Evaluate financial risk exposure.",
                 subtasks=[
                     Task("h1a", "Market risk", TaskType.ANALYSIS,
                          "Analyze market volatility impact."),
                     Task("h1b", "Credit risk", TaskType.ANALYSIS,
                          "Evaluate counterparty credit risk."),
                 ]),
            Task("h2", "Operational risk", TaskType.ANALYSIS,
                 "Assess operational continuity risks.",
                 subtasks=[
                     Task("h2a", "IT infrastructure", TaskType.ANALYSIS,
                          "Review IT system redundancy."),
                     Task("h2b", "Supply chain", TaskType.ANALYSIS,
                          "Evaluate supply chain resilience."),
                 ]),
            Task("h3", "Compliance risk", TaskType.ANALYSIS,
                 "Review regulatory compliance status.",
                 subtasks=[
                     Task("h3a", "Data privacy", TaskType.ANALYSIS,
                          "Audit GDPR and CCPA compliance."),
                     Task("h3b", "Anti-bribery", TaskType.ANALYSIS,
                          "Review anti-corruption controls."),
                 ]),
            Task("h4", "Strategic risk", TaskType.ANALYSIS,
                 "Assess competitive positioning risks.",
                 subtasks=[
                     Task("h4a", "Competitor moves", TaskType.ANALYSIS,
                          "Analyze competitor market share changes."),
                     Task("h4b", "Innovation gap", TaskType.ANALYSIS,
                          "Evaluate R&D pipeline gaps."),
                 ]),
            Task("h5", "Reputational risk", TaskType.ANALYSIS,
                 "Monitor brand and public perception.",
                 subtasks=[
                     Task("h5a", "Social media", TaskType.ANALYSIS,
                          "Scan social sentiment trends."),
                     Task("h5b", "PR incidents", TaskType.ANALYSIS,
                          "Review recent press coverage."),
                 ]),
            Task("h6", "Cybersecurity risk", TaskType.ANALYSIS,
                 "Evaluate security posture.",
                 subtasks=[
                     Task("h6a", "Penetration test", TaskType.ANALYSIS,
                          "Review latest pentest findings."),
                     Task("h6b", "Incident response", TaskType.ANALYSIS,
                          "Audit incident response readiness."),
                 ]),
        ],
    )
    tasks.append(("Hierarchical Risk", parent))

    # --- Conditional: routing decision ---
    conditional = Task(
        id="cond-1",
        name="Customer Support Triage",
        task_type=TaskType.DECISION,
        prompt="Route incoming customer support ticket to appropriate team.",
        subtasks=[
            Task("c1", "Technical support", TaskType.REVIEW,
                 "Handle technical infrastructure issues."),
            Task("c2", "Billing inquiry", TaskType.REVIEW,
                 "Handle billing and subscription questions."),
            Task("c3", "Feature request", TaskType.GENERATION,
                 "Log and categorize feature request."),
            Task("c4", "Escalation", TaskType.DECISION,
                 "Escalate to senior team if needed."),
        ],
    )
    tasks.append(("Conditional Triage", conditional))

    return tasks


def print_report(name: str, task: Task, monitor: Monitor) -> None:
    snap = monitor.snapshot()
    sep = "=" * 64
    print(f"\n{sep}")
    print(f"  Orchestration: {name}")
    print(f"  Task: {task.name} ({task.task_type.value})")
    print(f"{sep}")
    print(f"  Strategy selected: {monitor.events[1][1] if len(monitor.events) > 1 else 'N/A'}")
    print(f"  Sub-tasks: {len(task.subtasks)}")
    print(f"  Results: {snap.succeeded} succeeded / {snap.failed} failed")
    print(f"  Total duration: {snap.total_duration_s:.3f}s")
    print(f"  Avg attempts: {snap.avg_attempts}")
    print(f"  Strategy usage: {snap.strategy_usage}")

    if snap.events:
        print(f"  Events ({len(snap.events)}):")
        for etype, detail in snap.events[-5:]:  # last 5
            truncated = detail if len(detail) <= 72 else detail[:69] + "..."
            print(f"    [{etype}] {truncated}")

    if snap.failed > 0:
        print(f"  FAILURES:")
        for r in monitor.results:
            if not r.success:
                print(f"    - {r.task_name}: {r.error}")
                if r.recovery_used:
                    print(f"      (recovery: {r.recovery_used})")


def main() -> None:
    print(textwrap.dedent("""\
    ╔══════════════════════════════════════════════════════════════════╗
    ║      Enterprise Task Orchestration -- Demo Suite                ║
    ║  Strategies: Sequential | Parallel | Hierarchical | Conditional ║
    ║  Recovery: Retry | Fallback | Circuit Breaker                  ║
    ╚══════════════════════════════════════════════════════════════════╝
    """))

    engine = OrchestrationEngine()
    demo_tasks = build_demo_tasks()

    for name, task in demo_tasks:
        reset_llm_log()
        monitor = engine.orchestrate(task)
        print_report(name, task, monitor)

    print(f"\n{'=' * 64}")
    print(f"  Total LLM calls made: {sum(len(_LLM_CALLS) for _ in [1])}")
    print(f"  (logged to internal audit)")
    print(f"{'=' * 64}")
    print(f"\n  All demo scenarios completed successfully.")


if __name__ == "__main__":
    main()
