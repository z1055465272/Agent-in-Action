"""
02-working-memory.py — Structured Working Memory for an Agent

Demonstrates how an agent uses a mutable working memory store to:
  - Track task state across multi-step execution
  - Accumulate intermediate results from simulated LLM calls
  - Maintain a scratchpad for reasoning
  - Recover from errors with retry logic
  - Log every memory state transition

Run:  python 02-working-memory.py
"""

from __future__ import annotations

import json
import textwrap
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any


# ── Working Memory ──────────────────────────────────────────────────────────

class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """A single unit of work tracked in working memory."""
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    result: str | None = None
    retries: int = 0
    max_retries: int = 2


@dataclass
class WorkingMemory:
    """The agent's structured working memory — mutable, inspectable, auditable.

    Fields
    ------
    task_queue       : Tasks waiting to be picked up.
    current_task     : The task being worked on right now (or None).
    completed_tasks  : Tasks that finished successfully.
    failed_tasks     : Tasks that exhausted retries.
    intermediate_results : Key-value store for data produced along the way.
    scratchpad       : Free-form text the agent uses for reasoning / planning.
    context          : Environment-level state (goal, step count, etc.).
    errors           : Rolling log of errors encountered.
    """
    task_queue: list[Task] = field(default_factory=list)
    current_task: Task | None = None
    completed_tasks: list[Task] = field(default_factory=list)
    failed_tasks: list[Task] = field(default_factory=list)
    intermediate_results: dict[str, Any] = field(default_factory=dict)
    scratchpad: str = ""
    context: dict[str, Any] = field(default_factory=lambda: {
        "goal": "",
        "step_count": 0,
        "max_steps": 10,
    })
    errors: list[dict] = field(default_factory=list)


# ── Simulated LLM ───────────────────────────────────────────────────────────

def simulated_llm_call(prompt: str, *, fail: bool = False) -> str:
    """Pretend to call an LLM.  Returns a canned response.

    When *fail* is True we raise a RuntimeError so the agent can practise
    error recovery.
    """
    time.sleep(0.15)  # tiny delay to feel more realistic
    if fail:
        raise RuntimeError("Simulated LLM API error (transient)")

    # Very simple prompt to response mapping for demo purposes.
    responses = {
        "decompose": textwrap.dedent("""\
            Subtasks identified:
            1. fetch_raw_data         - Retrieve the raw dataset from source.
            2. compute_summary        - Calculate mean, median, count.
            3. write_report           - Produce a short markdown report.
            4. finalize               - Package everything and return."""),
        "fetch":     "Raw data loaded: 1 024 records, 12 columns, 3.2 MB.",
        "summary":   "Mean=42.7  Median=38.0  Count=1024  StdDev=15.3",
        "report":    "## Analysis Report\\n\\n**Mean:** 42.7  **Median:** 38.0\\nThe distribution is slightly right-skewed.",
        "finalize":  "Final artifact written to `output/report.md`.",
    }

    # Match on a keyword embedded in the prompt.
    for keyword, answer in responses.items():
        if keyword in prompt.lower():
            return answer

    return f"Processed: {prompt[:60]}…"


# ── Agent ───────────────────────────────────────────────────────────────────

class Agent:
    """A simple agent that operates over a WorkingMemory instance."""

    def __init__(self, working_memory: WorkingMemory | None = None):
        self.memory = working_memory or WorkingMemory()
        self._step = 0

    # ── Public API ───────────────────────────────────────────────────────

    def run(self, goal: str) -> dict[str, Any]:
        """Execute a high-level goal by decomposing it and working through
        subtasks.  Returns the final state of working memory."""
        self.memory.context["goal"] = goal
        self._log_memory("INIT")

        # --- Step 1: Decompose the goal into subtasks ---
        self._llm_step("decompose",
                       f"Decompose the following goal into subtasks: {goal}",
                       on_success=self._on_decompose)

        # --- Step 2-5: Execute each subtask in order ---
        subtask_map = {
            "fetch_raw_data":  "fetch",
            "compute_summary": "summary",
            "write_report":    "report",
            "finalize":        "finalize",
        }

        for task in list(self.memory.task_queue):  # iterate over a copy
            self.memory.current_task = task
            task.status = TaskStatus.IN_PROGRESS
            self._log_memory(f"START_TASK:{task.id}")

            prompt_tag = subtask_map.get(task.id, task.id)
            # Simulate a transient failure on the first attempt of "report"
            should_fail = (task.id == "write_report"
                           and task.retries == 0)

            self._llm_step(
                prompt_tag,
                f"Execute subtask '{task.description}' and return the result.",
                on_success=lambda resp, t=task: self._on_task_ok(t, resp),
                on_error=lambda exc, t=task: self._on_task_error(t, exc),
                fail=should_fail,
            )

            if task.status == TaskStatus.COMPLETED:
                self.memory.completed_tasks.append(task)
                self.memory.current_task = None
                self._log_memory(f"END_TASK:{task.id}")

        # --- Done ---
        self.memory.context["step_count"] = self._step
        self._log_memory("FINAL")
        return asdict(self.memory)

    # ── Internals ────────────────────────────────────────────────────────

    def _llm_step(self, tag: str, prompt: str, *,
                  on_success=None, on_error=None,
                  fail: bool = False) -> None:
        """Run a simulated LLM call and dispatch to the appropriate handler."""
        self._step += 1
        try:
            response = simulated_llm_call(prompt, fail=fail)
            self.memory.intermediate_results[tag] = response
            self.memory.scratchpad += f"\n[LLM {tag}]: {response[:80]}…"
            if on_success:
                on_success(response)
        except RuntimeError as exc:
            self.memory.errors.append({
                "step": self._step,
                "tag": tag,
                "error": str(exc),
            })
            self.memory.scratchpad += f"\n[LLM {tag} ERROR]: {exc}"
            if on_error:
                on_error(exc)

    def _on_decompose(self, response: str) -> None:
        """Parse the LLM decomposition response and populate the task queue."""
        # Crude parser — lines starting with a digit and a period.
        import re
        tasks = []
        for line in response.strip().splitlines():
            m = re.match(r"\d+\.\s*(\w+)\s*[—-]\s*(.+)", line)
            if m:
                tasks.append(Task(id=m.group(1), description=m.group(2)))
        self.memory.task_queue = tasks
        self._log_memory("DECOMPOSE")

    def _on_task_ok(self, task: Task, response: str) -> None:
        task.status = TaskStatus.COMPLETED
        task.result = response

    def _on_task_error(self, task: Task, exc: Exception) -> None:
        task.retries += 1
        if task.retries < task.max_retries:
            self.memory.scratchpad += (
                f"\n[RETRY {task.retries}/{task.max_retries}] {task.id}")
            self._llm_step(
                f"{task.id}_retry{task.retries}",
                f"Retry subtask '{task.description}' (attempt {task.retries + 1}).",
                on_success=lambda resp, t=task: self._on_task_ok(t, resp),
                on_error=lambda exc2, t=task: self._on_task_error(t, exc2),
            )
        else:
            task.status = TaskStatus.FAILED
            self.memory.failed_tasks.append(task)
            self.memory.scratchpad += (
                f"\n[FAILED] {task.id} after {task.max_retries} retries.")

    # ── Memory logging ───────────────────────────────────────────────────

    def _log_memory(self, label: str) -> None:
        """Print a readable snapshot of working memory at this transition."""
        sep = "=" * 62
        print(f"\n{sep}")
        print(f"  WORKING MEMORY  --  [{label}]")
        print(sep)

        ctx = self.memory.context
        print(f"  Goal        : {ctx['goal']}")
        print(f"  Step        : {ctx['step_count']}/{ctx['max_steps']}")

        print(f"  Task queue  : {[t.id for t in self.memory.task_queue]}")
        cur = self.memory.current_task
        print(f"  Current     : {cur.id if cur else '-'}  "
              f"status={cur.status.value if cur else '-'}")
        print(f"  Completed   : {[t.id for t in self.memory.completed_tasks]}")
        print(f"  Failed      : {[t.id for t in self.memory.failed_tasks]}")

        print("  Intermediate results:")
        for k, v in self.memory.intermediate_results.items():
            short = v[:60].replace("\n", " ")
            print(f"    {k:20s}  →  {short}")

        scratch = self.memory.scratchpad[-120:].replace("\n", "\\n")
        print(f"  Scratchpad  : …{scratch}")

        if self.memory.errors:
            print("  Errors      :")
            for e in self.memory.errors:
                print(f"    step={e['step']}  tag={e['tag']}  err={e['error']}")
        print(sep)


# ── Main ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    agent = Agent()
    final_state = agent.run(
        goal="Analyse the dataset, compute summary statistics, and write a report."
    )

    # ── Summary table ────────────────────────────────────────────────────
    print("\n")
    print("=" * 62)
    print("  EXECUTION SUMMARY")
    print("=" * 62)
    print(f"  Goal            : {final_state['context']['goal']}")
    print(f"  Steps executed  : {final_state['context']['step_count']}")
    ok = [t["id"] for t in final_state["completed_tasks"]]
    fail = [t["id"] for t in final_state["failed_tasks"]]
    print(f"  Tasks completed : {ok}")
    print(f"  Tasks failed    : {fail or '-'}")
    print(f"  Errors logged   : {len(final_state['errors'])}")
    print(f"  Scratchpad len  : {len(final_state['scratchpad'])} chars")
    print("=" * 62)
