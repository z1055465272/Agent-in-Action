"""
DAG-based Task Decomposition
=============================
Demonstrates how to decompose a complex task into a Directed Acyclic Graph (DAG)
of subtasks, resolve dependencies via topological sort, detect cycles, and execute
independent tasks in parallel with simulated LLM calls.

Key concepts:
  - Dependency graph modeling
  - Kahn's algorithm for topological sort
  - Cycle detection
  - Parallel execution of independent tasks via asyncio
  - Simulated LLM calls with cost tracking
"""

import asyncio
import json
import random
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

class TaskStatus(Enum):
    PENDING = auto()
    RUNNING = auto()
    COMPLETED = auto()
    FAILED = auto()


@dataclass
class LLMResult:
    """Simulated result from an LLM call."""
    content: str
    tokens_in: int
    tokens_out: int
    duration_ms: float
    model: str = "gpt-4o-mini"


@dataclass
class DAGTask:
    """A single node in the dependency graph."""
    id: str
    description: str
    prompt: str
    depends_on: list[str] = field(default_factory=list)
    result: LLMResult | None = None
    status: TaskStatus = TaskStatus.PENDING
    # Custom processing function — if None, falls back to simulate_llm_call
    processor: Callable[["DAGTask"], str] | None = None

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        deps = ", ".join(self.depends_on) if self.depends_on else "none"
        return f"Task({self.id}, deps=[{deps}], status={self.status.name})"


# ---------------------------------------------------------------------------
# Cycle detection & topological sort  (Kahn's algorithm)
# ---------------------------------------------------------------------------

def build_adjacency(tasks: list[DAGTask]) -> dict[str, list[str]]:
    """Build adjacency list from task dependency declarations."""
    adj: dict[str, list[str]] = defaultdict(list)
    all_ids = {t.id for t in tasks}
    for t in tasks:
        for dep in t.depends_on:
            if dep not in all_ids:
                raise ValueError(
                    f"Task '{t.id}' depends on unknown task '{dep}'"
                )
            adj[dep].append(t.id)
    return dict(adj)


def detect_cycles(tasks: list[DAGTask]) -> list[list[str]]:
    """
    Detect all cycles using DFS-based topological sort coloring.
    Returns a list of cycles (each cycle is a list of node IDs).
    """
    adj = build_adjacency(tasks)
    all_ids = {t.id for t in tasks}

    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[str, int] = {tid: WHITE for tid in all_ids}
    parent: dict[str, str | None] = {tid: None for tid in all_ids}
    cycles: list[list[str]] = []

    def dfs(u: str) -> None:
        color[u] = GRAY
        for v in adj.get(u, []):
            if color[v] == GRAY:
                # Back edge found — reconstruct cycle
                cycle = [v]
                cur = u
                while cur != v and cur is not None:
                    cycle.append(cur)
                    cur = parent[cur]  # type: ignore[assignment]
                cycle.append(v)
                cycle.reverse()
                cycles.append(cycle)
            elif color[v] == WHITE:
                parent[v] = u
                dfs(v)
        color[u] = BLACK

    for tid in all_ids:
        if color[tid] == WHITE:
            dfs(tid)

    return cycles


def topological_sort(tasks: list[DAGTask]) -> list[str]:
    """
    Kahn's algorithm. Returns a topologically sorted list of task IDs.
    Raises ValueError if a cycle is detected.
    """
    adj = build_adjacency(tasks)
    in_degree: dict[str, int] = {t.id: 0 for t in tasks}
    for t in tasks:
        for dep in t.depends_on:
            in_degree[t.id] = in_degree.get(t.id, 0) + 1

    queue: deque[str] = deque(
        tid for tid, deg in in_degree.items() if deg == 0
    )
    order: list[str] = []

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adj.get(u, []):
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)

    if len(order) != len(tasks):
        raise ValueError(
            f"Cycle detected: sorted {len(order)} of {len(tasks)} tasks. "
            "The dependency graph must be acyclic."
        )
    return order


# ---------------------------------------------------------------------------
# Simulated LLM call
# ---------------------------------------------------------------------------

async def simulate_llm_call(task: DAGTask) -> LLMResult:
    """
    Simulate an LLM API call with realistic latency and token counts.
    If the task has a custom processor, use it instead.
    """
    if task.processor:
        content = task.processor(task)
    else:
        # Simulate reasoning time (100-800 ms)
        delay = random.uniform(0.1, 0.8)
        await asyncio.sleep(delay)
        content = (
            f"[LLM response to: {task.prompt}]\n"
            f"Analysis for '{task.description}' completed. "
            f"Generated solution with key insights."
        )

    tokens_in = len(task.prompt.split()) * 2 + random.randint(10, 50)
    tokens_out = len(content.split()) * 2 + random.randint(5, 30)
    duration_ms = random.uniform(80, 400)
    return LLMResult(
        content=content,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        duration_ms=duration_ms,
    )


# ---------------------------------------------------------------------------
# DAG Executor — parallel execution of independent tasks
# ---------------------------------------------------------------------------

@dataclass
class DAGExecutor:
    """Executes tasks respecting dependency order, running independent tasks
    in parallel."""

    tasks: list[DAGTask]
    _task_map: dict[str, DAGTask] = field(init=False)

    def __post_init__(self) -> None:
        self._task_map = {t.id: t for t in self.tasks}

    async def execute(self) -> list[DAGTask]:
        """
        Topological-sort then execute via async wavefront:
        once all dependencies of a task complete, it becomes eligible.
        """
        # Step 1: detect cycles
        cycles = detect_cycles(self.tasks)
        if cycles:
            msg = "\n".join(" -> ".join(c) for c in cycles)
            raise ValueError(
                f"DAG contains {len(cycles)} cycle(s):\n{msg}"
            )

        # Step 2: topological order
        order = topological_sort(self.tasks)
        print(f"  Topological order: {', '.join(order)}\n")

        # Step 3: execute via wavefront
        completed: dict[str, LLMResult] = {}
        pending = set(order)
        total_cost = 0.0
        total_tokens = 0

        while pending:
            # Gather tasks whose dependencies are all satisfied
            ready: list[DAGTask] = []
            for tid in list(pending):
                task = self._task_map[tid]
                if all(dep in completed for dep in task.depends_on):
                    ready.append(task)
                    pending.remove(tid)

            if not ready and pending:
                # Should never happen if acyclicity is verified, but guard.
                raise RuntimeError(
                    f"Deadlock: no tasks ready but {len(pending)} remain."
                )

            # Run ready tasks in parallel
            for task in ready:
                task.status = TaskStatus.RUNNING

            results = await asyncio.gather(
                *(simulate_llm_call(t) for t in ready),
                return_exceptions=True,
            )

            for task, result in zip(ready, results):
                if isinstance(result, Exception):
                    task.status = TaskStatus.FAILED
                    raise RuntimeError(
                        f"Task '{task.id}' failed: {result}"
                    ) from result
                task.result = result
                task.status = TaskStatus.COMPLETED
                completed[task.id] = result

                # Simulated cost: $0.15/1K input, $0.60/1K output
                cost = (
                    result.tokens_in * 0.15
                    + result.tokens_out * 0.60
                ) / 1000
                total_cost += cost
                total_tokens += result.tokens_in + result.tokens_out

                print(
                    f"  [{task.status.name:>9}] {task.id}  "
                    f"({result.duration_ms:.0f}ms, "
                    f"{result.tokens_in}+{result.tokens_out} tokens, "
                    f"${cost:.4f})"
                )

        print(f"\n  Total tokens: {total_tokens}  |  "
              f"Total cost: ${total_cost:.4f}")
        return self.tasks


# ---------------------------------------------------------------------------
# Demo: build and run a real-world DAG
# ---------------------------------------------------------------------------

def build_research_dag() -> list[DAGTask]:
    """
    Build a DAG for a "Market Research Report" task.

    Graph structure:
           question
          /    |    \
     search  trends  competitors
          \   |   /
           analysis
              |
           report
    """
    return [
        DAGTask(
            id="question",
            description="Refine the research question",
            prompt="Given a broad topic, produce 3 specific research questions.",
        ),
        DAGTask(
            id="search",
            description="Search for latest data",
            prompt="Find the top 5 recent publications on this topic.",
            depends_on=["question"],
        ),
        DAGTask(
            id="trends",
            description="Identify market trends",
            prompt="List 3 emerging trends based on the research questions.",
            depends_on=["question"],
        ),
        DAGTask(
            id="competitors",
            description="Analyze competitor landscape",
            prompt="Identify 4 key competitors and their market positioning.",
            depends_on=["question"],
        ),
        DAGTask(
            id="analysis",
            description="Synthesize findings",
            prompt="Combine search results, trends, and competitor analysis "
                   "into a coherent market overview.",
            depends_on=["search", "trends", "competitors"],
        ),
        DAGTask(
            id="report",
            description="Write the final report",
            prompt="Produce a 3-paragraph executive summary from the analysis.",
            depends_on=["analysis"],
        ),
    ]


def build_cyclic_dag() -> list[DAGTask]:
    """Build a deliberately cyclic DAG to demonstrate cycle detection."""
    return [
        DAGTask(id="a", description="Task A", prompt="A", depends_on=["b"]),
        DAGTask(id="b", description="Task B", prompt="B", depends_on=["c"]),
        DAGTask(id="c", description="Task C", prompt="C", depends_on=["a"]),
    ]


async def main() -> None:
    print("=" * 62)
    print("  DAG-Based Task Decomposition")
    print("=" * 62)

    # ------------------------------------------------------------------
    # 1. Cycle detection demo
    # ------------------------------------------------------------------
    print("\n--- 1. Cycle Detection ---")
    cyclic_tasks = build_cyclic_dag()
    cycles = detect_cycles(cyclic_tasks)
    if cycles:
        print(f"  Detected {len(cycles)} cycle(s):")
        for cycle in cycles:
            print(f"    {' -> '.join(cycle)}")
    else:
        print("  No cycles found.")

    try:
        topological_sort(cyclic_tasks)
    except ValueError as e:
        print(f"  Kahn's algorithm correctly rejects: {e}")

    # ------------------------------------------------------------------
    # 2. Healthy DAG execution
    # ------------------------------------------------------------------
    print("\n--- 2. Healthy DAG Execution (Market Research) ---")
    tasks = build_research_dag()
    executor = DAGExecutor(tasks)
    try:
        await executor.execute()
    except ValueError as e:
        print(f"  ERROR: {e}")

    # ------------------------------------------------------------------
    # 3. Custom processor example
    # ------------------------------------------------------------------
    print("\n--- 3. Custom Processor (Override LLM) ---")

    def custom_summary(task: DAGTask) -> str:
        return (
            f"[Custom processor for '{task.id}']\n"
            f"Executive Summary:\n"
            f"- Revenue grew 18% YoY\n"
            f"- Market share expanded to 32%\n"
            f"- Top risk: supply chain volatility\n"
            f"- Recommendation: invest in automation"
        )

    custom_tasks = [
        DAGTask(
            id="gather",
            description="Gather data",
            prompt="Collect financial data",
        ),
        DAGTask(
            id="summarize",
            description="Summarize with custom logic",
            prompt="Summarize findings",
            depends_on=["gather"],
            processor=custom_summary,
        ),
    ]
    custom_executor = DAGExecutor(custom_tasks)
    await custom_executor.execute()
    print(f"\n  Custom result from 'summarize':")
    print(f"  {custom_tasks[1].result.content[:200]}...")  # type: ignore[union-attr]

    print("\n" + "=" * 62)
    print("  Done.")
    print("=" * 62)


if __name__ == "__main__":
    asyncio.run(main())
