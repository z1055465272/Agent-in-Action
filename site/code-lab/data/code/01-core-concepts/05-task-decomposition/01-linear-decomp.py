#!/usr/bin/env python3
"""
01-linear-decomp.py — Linear Task Decomposition

Demonstrates the simplest agent orchestration pattern: break a complex goal into
a sequence of discrete steps and execute them one-at-a-time with checkpointing
and error handling between each step.

Concepts shown:
  1. Planning — decompose a high-level goal into an ordered list of subtasks.
  2. Step-by-step execution — run each subtask in strict sequence.
  3. Checkpoints — serialise progress so execution can resume after a crash.
  4. Per-step error handling — catch, log, and optionally retry or skip a step.
  5. Simulated LLM calls — mock external intelligence with configurable delay
     and a controllable failure mode for testing error paths.

Run:
    python 01-linear-decomp.py
"""

from __future__ import annotations

import json
import os
import random
import sys
import textwrap
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHECKPOINT_DIR = Path(".checkpoints")
CHECKPOINT_DIR.mkdir(exist_ok=True)

# Toggle this to True to force a simulated failure at a given step index.
FORCE_FAIL_AT: int | None = None  # e.g. 2 to fail step index 2 (0-based)

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class Step:
    """A single unit of work in a linear plan."""

    index: int
    name: str
    description: str
    status: str = "pending"  # pending | running | completed | failed | skipped
    result: str | None = None
    error: str | None = None
    duration_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Step":
        return cls(**d)


@dataclass
class Checkpoint:
    """Snapshot of execution progress that can be saved/loaded."""

    plan_name: str
    steps: list[Step]
    metadata: dict[str, Any] = field(default_factory=dict)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))

    @classmethod
    def load(cls, path: Path) -> "Checkpoint":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["steps"] = [Step.from_dict(s) for s in data["steps"]]
        return cls(**data)


# ---------------------------------------------------------------------------
# Simulated LLM
# ---------------------------------------------------------------------------


def simulated_llm_call(prompt: str, temperature: float = 0.7) -> str:
    """
    Mock an LLM invocation with a realistic delay.

    Set FORCE_FAIL_AT to a step index to make that call raise an exception,
    demonstrating the error-handling path.
    """
    delay = random.uniform(0.3, 0.8)
    time.sleep(delay)

    # Controllable failure point — useful for testing error handling.
    # In a real system this would be an API error, rate-limit, or bad response.
    if FORCE_FAIL_AT is not None and f"[Step {FORCE_FAIL_AT}]" in prompt:
        raise RuntimeError(f"Simulated API failure at step {FORCE_FAIL_AT}")

    responses: dict[str, str] = {
        "research": textwrap.dedent("""\
            Key findings from research:
            - Topic has three primary subtopics: A, B, and C.
            - Subtopic A covers foundational concepts.
            - Subtopic B covers practical applications.
            - Subtopic C covers advanced considerations.
        """),
        "outline": textwrap.dedent("""\
            1. Introduction to the topic
            2. Foundational concepts (Subtopic A)
            3. Practical applications (Subtopic B)
            4. Advanced considerations (Subtopic C)
            5. Conclusion and future directions
        """),
        "summary": textwrap.dedent("""\
            This topic encompasses a broad range of ideas spanning theory
            and practice. The foundational concepts provide necessary
            background, while practical applications demonstrate real-world
            relevance. Advanced considerations highlight ongoing research
            and open challenges in the field.
        """),
        "format": textwrap.dedent("""\
            # Final Output

            ## Overview
            [Concise overview of the topic]

            ## Key Points
            - Point one from the research phase
            - Point two from the research phase
            - Point three from the research phase

            ## Next Steps
            Further reading and experimentation are recommended.
        """),
    }

    for key, text in responses.items():
        if key in prompt.lower():
            return text

    return f"Processed: {prompt[:60]}..."


# ---------------------------------------------------------------------------
# Planner: decompose a goal into a linear sequence of steps
# ---------------------------------------------------------------------------


def create_plan(goal: str) -> list[Step]:
    """
    Break a high-level goal into an ordered list of steps.

    In a production agent this would itself be an LLM call. Here we use
    a deterministic template for reproducibility.
    """
    steps = [
        Step(
            index=0,
            name="research",
            description="Gather and summarise relevant information about the goal",
        ),
        Step(
            index=1,
            name="outline",
            description="Structure findings into a logical outline",
        ),
        Step(
            index=2,
            name="write_summary",
            description="Draft a coherent summary from the outline",
        ),
        Step(
            index=3,
            name="format_output",
            description="Apply final formatting and polish",
        ),
    ]

    # Attach goal context to each step (in a real system this would be in the
    # LLM prompt).
    for s in steps:
        s.description = f"[Step {s.index}] {s.name}: {s.description} | Goal: {goal}"

    return steps


# ---------------------------------------------------------------------------
# Executor: run steps linearly with checkpointing and error handling
# ---------------------------------------------------------------------------


def _checkpoint_path(plan_name: str) -> Path:
    safe = plan_name.replace(" ", "_").replace("/", "_")
    return CHECKPOINT_DIR / f"{safe}.json"


def save_checkpoint(steps: list[Step], plan_name: str) -> None:
    """Persist current step states to disk."""
    cp = Checkpoint(plan_name=plan_name, steps=steps)
    cp.save(_checkpoint_path(plan_name))
    print(f"    [checkpoint] saved {len(steps)} step(s)")


def load_checkpoint(plan_name: str) -> list[Step] | None:
    """Restore step states from disk, or None if no checkpoint exists."""
    path = _checkpoint_path(plan_name)
    if not path.exists():
        return None
    cp = Checkpoint.load(path)
    print(f"    [checkpoint] loaded {len(cp.steps)} step(s)")
    return cp.steps


def clear_checkpoint(plan_name: str) -> None:
    """Remove checkpoint after successful completion."""
    path = _checkpoint_path(plan_name)
    if path.exists():
        path.unlink()


def execute_step(step: Step, llm_func: Callable[[str], str]) -> Step:
    """
    Run a single step: call the (simulated) LLM and capture the result.

    Error handling strategy:
      - On failure, mark the step as 'failed' and store the error message.
      - The caller decides whether to retry, skip, or abort.
    """
    print(f"  -> running: {step.name} ... ", end="", flush=True)
    step.status = "running"
    start = time.perf_counter()

    try:
        # The prompt would normally include full context from prior steps.
        # Here we simulate with a short tag.
        prompt = f"[Step {step.index}] {step.name}: {step.description}"
        result = llm_func(prompt)
        step.result = result
        step.status = "completed"
        print("OK")
    except Exception as exc:
        elapsed = (time.perf_counter() - start) * 1000
        step.status = "failed"
        step.error = f"{type(exc).__name__}: {exc}"
        step.duration_ms = round(elapsed, 1)
        print("FAILED")
        print(f"    [error] {step.error}")

    step.duration_ms = round((time.perf_counter() - start) * 1000, 1)
    return step


def run_plan(
    goal: str,
    *,
    max_retries: int = 2,
    resume: bool = True,
) -> list[Step]:
    """
    Full linear decomposition workflow:

    1. Plan (or load checkpoint)
    2. For each pending/failed step:
       a. Execute
       b. Checkpoint
       c. On failure: retry up to `max_retries` times, then skip
    3. Clear checkpoint on success
    """
    plan_name = goal.split(":")[0].strip() if ":" in goal else goal[:40]
    print(f"\n{'='*60}")
    print(f"Plan: {goal}")
    print(f"{'='*60}")

    # --- Phase 1: Plan or resume ---
    steps: list[Step]
    if resume:
        loaded = load_checkpoint(plan_name)
        if loaded is not None:
            steps = loaded
            completed = sum(1 for s in steps if s.status == "completed")
            print(f"  Resuming — {completed}/{len(steps)} steps already done.")
        else:
            steps = create_plan(goal)
    else:
        steps = create_plan(goal)

    # --- Phase 2: Execute ---
    for step in steps:
        if step.status == "completed":
            continue  # already done in a previous run

        for attempt in range(1 + max_retries):
            execute_step(step, simulated_llm_call)

            if step.status == "completed":
                break

            if attempt < max_retries:
                print(f"    [retry] attempt {attempt + 1}/{max_retries} ...")
                step.status = "pending"  # reset for retry
            else:
                print(f"    [skip] step '{step.name}' failed after {max_retries} retries")
                step.status = "skipped"

        save_checkpoint(steps, plan_name)

    # --- Phase 3: Finalise ---
    all_ok = all(s.status == "completed" for s in steps)
    if all_ok:
        clear_checkpoint(plan_name)
        print(f"\n  All {len(steps)} steps completed successfully.")
    else:
        failed = [s for s in steps if s.status in ("failed", "skipped")]
        print(f"\n  {len(failed)} step(s) did not complete:")
        for s in failed:
            print(f"    - {s.name}: [{s.status}] {s.error or 'no error'}")

    return steps


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Demonstrate linear decomposition with two scenarios."""

    # Clean up any stale checkpoints from previous runs.
    for p in CHECKPOINT_DIR.glob("*.json"):
        p.unlink()

    # ── Scenario 1: Happy path ──────────────────────────────────────────
    print("=" * 60)
    print("SCENARIO 1: Happy path — all steps succeed")
    print("=" * 60)

    steps = run_plan("Research and summarise: Quantum computing basics")
    print("\nFinal step states:")
    for s in steps:
        status_icon = {
            "completed": "[OK]",
            "skipped": "[--]",
            "failed": "[!!]",
            "pending": "[??]",
        }.get(s.status, "[  ]")
        print(f"  {status_icon} {s.name:<20s} ({s.duration_ms:>7.1f} ms)")

    # ── Scenario 2: Error path ──────────────────────────────────────────
    print("\n" + "=" * 60)
    print("SCENARIO 2: Error path — force failure at step 2")
    print("=" * 60)

    global FORCE_FAIL_AT
    FORCE_FAIL_AT = 2  # fail the "write_summary" step

    steps = run_plan("Research and summarise: Error recovery demo")

    # Show what happened.
    print("\nFinal step states:")
    for s in steps:
        status_icon = {
            "completed": "[OK]",
            "skipped": "[--]",
            "failed": "[!!]",
            "pending": "[??]",
        }.get(s.status, "[  ]")
        extra = f" — {s.error}" if s.error else ""
        print(f"  {status_icon} {s.name:<20s} ({s.duration_ms:>7.1f} ms){extra}")

    # ── Scenario 3: Resume from checkpoint ──────────────────────────────
    # Re-run with resume=True and FORCE_FAIL_AT cleared.
    # The checkpoint from scenario 2 still exists, so the completed steps
    # should be skipped and only the failed one retried.
    print("\n" + "=" * 60)
    print("SCENARIO 3: Resume from checkpoint (after failure)")
    print("=" * 60)

    FORCE_FAIL_AT = None  # no forced failure this time

    steps = run_plan("Research and summarise: Error recovery demo")
    print("\nFinal step states:")
    for s in steps:
        status_icon = {
            "completed": "[OK]",
            "skipped": "[--]",
            "failed": "[!!]",
            "pending": "[??]",
        }.get(s.status, "[  ]")
        print(f"  {status_icon} {s.name:<20s} ({s.duration_ms:>7.1f} ms)")

    # Cleanup
    for p in CHECKPOINT_DIR.glob("*.json"):
        p.unlink()

    print("\nDone.")


if __name__ == "__main__":
    main()
