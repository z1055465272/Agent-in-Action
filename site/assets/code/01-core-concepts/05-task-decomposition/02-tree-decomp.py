"""
Tree-Based Task Decomposition
==============================
Demonstrates recursive breakdown of a complex goal into a tree of subtasks,
with parent-child dependency tracking, progress simulation, and a run loop.

Key concepts shown:
  - Recursive task breakdown (DFS)
  - Tree data structure (Node / TaskNode)
  - Simulated LLM calls with plausible decomposition heuristics
  - Progress aggregation (roll-up from leaves to root)
  - Runnable main() with a simple CLI interaction
"""

from __future__ import annotations

import json
import random
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable, Optional


# ---------------------------------------------------------------------------
# 1.  Domain types
# ---------------------------------------------------------------------------

class TaskStatus(Enum):
    PENDING = auto()
    IN_PROGRESS = auto()
    COMPLETED = auto()
    FAILED = auto()


@dataclass
class TaskNode:
    """A single node in the task decomposition tree."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    title: str = ""
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0  # 0.0 – 1.0
    children: list[TaskNode] = field(default_factory=list)
    parent: Optional[TaskNode] = None

    # --- structural helpers ------------------------------------------------

    def add_child(self, child: TaskNode) -> None:
        child.parent = self
        self.children.append(child)

    def is_leaf(self) -> bool:
        return len(self.children) == 0

    def depth(self) -> int:
        d = 0
        p = self.parent
        while p:
            d += 1
            p = p.parent
        return d

    # --- progress roll-up --------------------------------------------------

    def rollup_progress(self) -> float:
        """Recursively aggregate progress from leaves upward."""
        if self.is_leaf():
            return self.progress
        if not self.children:
            return self.progress
        total = sum(c.rollup_progress() for c in self.children)
        self.progress = total / len(self.children)
        return self.progress

    # --- serialisation (for display / debugging) ---------------------------

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status.name,
            "progress": round(self.progress, 3),
            "children": [c.to_dict() for c in self.children],
        }

    # --- tree-walking helpers ----------------------------------------------

    def leaves(self) -> list[TaskNode]:
        """Return all leaf nodes under this node (DFS)."""
        if self.is_leaf():
            return [self]
        result: list[TaskNode] = []
        stack = [self]
        while stack:
            node = stack.pop()
            if node.is_leaf():
                result.append(node)
            else:
                stack.extend(reversed(node.children))
        return result

    def all_nodes(self) -> list[TaskNode]:
        """Return every node in the subtree (BFS)."""
        nodes: list[TaskNode] = []
        queue: deque[TaskNode] = deque([self])
        while queue:
            node = queue.popleft()
            nodes.append(node)
            queue.extend(node.children)
        return nodes


# ---------------------------------------------------------------------------
# 2.  Simulated LLM
# ---------------------------------------------------------------------------

# Heuristic templates the "LLM" uses to break down tasks.
# Each entry: (subtask_titles, stop_reason)
DECOMPOSITION_TEMPLATES: dict[str, tuple[list[str], str]] = {
    "write report": (
        [
            "Research & gather data",
            "Outline structure",
            "Draft introduction",
            "Write body sections",
            "Compile references",
            "Review & edit",
        ],
        "sufficient granularity reached",
    ),
    "build feature": (
        [
            "Design architecture",
            "Implement backend API",
            "Create database schema",
            "Build frontend UI",
            "Write integration tests",
            "Deploy to staging",
        ],
        "feature broken into actionable units",
    ),
    "analyze data": (
        [
            "Collect raw data",
            "Clean & preprocess",
            "Exploratory analysis",
            "Build model",
            "Evaluate results",
            "Document findings",
        ],
        "analysis pipeline defined",
    ),
    "learn topic": (
        [
            "Find learning resources",
            "Study fundamentals",
            "Practice with exercises",
            "Build a small project",
            "Teach others to solidify",
        ],
        "learning path created",
    ),
    "default": (
        [
            "Clarify requirements",
            "Research options",
            "Draft solution",
            "Implement",
            "Test",
            "Review",
        ],
        "generic decomposition applied",
    ),
}


def llm_decompose(task_title: str, task_description: str) -> list[dict]:
    """
    Simulate an LLM call that returns a list of subtask dicts.

    In a real system this would be an API call to an LLM; here we use
    heuristic pattern-matching and a touch of randomness.
    """
    # Simulate network latency
    time.sleep(0.05 * random.uniform(0.8, 1.2))

    key = task_title.lower().strip()
    match = None
    for pattern, (subtitles, _) in DECOMPOSITION_TEMPLATES.items():
        if pattern in key:
            match = (subtitles, _)
            break
    if match is None:
        match = DECOMPOSITION_TEMPLATES["default"]

    subtitles, reason = match
    # Inject a bit of noise to make each run slightly different
    n = len(subtitles)
    if random.random() < 0.3 and n > 2:
        # sometimes split the last subtask further to show deeper nesting
        pass  # keep flat for clarity

    subtasks = []
    for i, title in enumerate(subtitles):
        subtasks.append(
            {
                "title": title,
                "description": f"{task_title} -> {title}",
                "decomposition_reason": reason if i == 0 else "",
            }
        )
    return subtasks


# ---------------------------------------------------------------------------
# 3.  Recursive tree builder
# ---------------------------------------------------------------------------

MAX_DEPTH = 3  # prevent infinite recursion
MAX_BREADTH = 5


def build_task_tree(
    title: str,
    description: str = "",
    depth: int = 0,
    llm_func: Callable = llm_decompose,
) -> TaskNode:
    """
    Recursively build a TaskNode tree by asking the (simulated) LLM
    to decompose the task.  Stops when MAX_DEPTH is reached or the LLM
    returns a single-element list (indicating an atomic task).
    """
    node = TaskNode(title=title, description=description)

    if depth >= MAX_DEPTH:
        # Leaf node – no further decomposition
        return node

    subtask_dicts = llm_func(title, description)

    # If the LLM says this is atomic (1 subtask), treat as leaf
    if len(subtask_dicts) <= 1:
        return node

    for i, sd in enumerate(subtask_dicts):
        if i >= MAX_BREADTH:
            break
        child = build_task_tree(
            title=sd["title"],
            description=sd.get("description", ""),
            depth=depth + 1,
            llm_func=llm_func,
        )
        node.add_child(child)

    return node


# ---------------------------------------------------------------------------
# 4.  Progress simulation (execution)
# ---------------------------------------------------------------------------

def simulate_execution(
    node: TaskNode,
    tick: float = 0.1,
    on_update: Optional[Callable[[TaskNode], None]] = None,
) -> None:
    """
    Walk the tree bottom-up (post-order) and simulate completing each leaf,
    rolling up progress after each change.
    """
    # Post-order traversal: children first
    for child in node.children:
        simulate_execution(child, tick, on_update)

    if node.is_leaf():
        node.status = TaskStatus.IN_PROGRESS
        if on_update:
            on_update(node)

        # Simulate gradual progress
        steps = random.randint(3, 6)
        for s in range(1, steps + 1):
            time.sleep(tick * random.uniform(0.5, 1.5))
            node.progress = s / steps
            if on_update:
                on_update(node)

        node.status = TaskStatus.COMPLETED
        node.progress = 1.0
        if on_update:
            on_update(node)
    else:
        # Aggregate children progress upward
        node.rollup_progress()
        if all(c.status == TaskStatus.COMPLETED for c in node.children):
            node.status = TaskStatus.COMPLETED
        elif any(c.status == TaskStatus.FAILED for c in node.children):
            node.status = TaskStatus.FAILED
        else:
            node.status = TaskStatus.IN_PROGRESS

        if on_update:
            on_update(node)


# ---------------------------------------------------------------------------
# 5.  Display / rendering
# ---------------------------------------------------------------------------

def print_tree(node: TaskNode, indent: int = 0, show_progress: bool = True) -> None:
    """Pretty-print the task tree with progress bars."""
    prefix = "  " * indent
    bar_len = 20
    filled = int(node.progress * bar_len)
    bar = "[" + "#" * filled + "-" * (bar_len - filled) + "]"
    status_icon = {
        TaskStatus.PENDING: " ",
        TaskStatus.IN_PROGRESS: ">",
        TaskStatus.COMPLETED: "v",
        TaskStatus.FAILED: "x",
    }[node.status]

    line = f"{prefix}{status_icon} {node.title}"
    if show_progress:
        line += f"  {bar} {node.progress * 100:5.1f}%"
    print(line)

    for child in node.children:
        print_tree(child, indent + 1, show_progress)


# ---------------------------------------------------------------------------
# 6.  main — runnable entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("  Tree-Based Task Decomposition Demo")
    print("=" * 60)

    # --- Step 1: build the tree via simulated LLM ---
    goal = "Build a customer analytics dashboard"
    print(f"\nGoal: {goal}\n")
    print("Decomposing via simulated LLM...\n")

    root = build_task_tree(title=goal, description="A dashboard showing user metrics")

    print("Initial task tree:")
    print_tree(root)
    print(f"\nTotal nodes: {len(root.all_nodes())}")
    print(f"Leaf nodes:  {len(root.leaves())}")

    # --- Step 2: simulate execution ---
    print("\nSimulating execution (watch progress update)...\n")

    def on_update(node: TaskNode) -> None:
        # Clear previous lines and re-render (simple approach for terminal)
        pass  # We'll batch-print at the end for readability

    simulate_execution(root, tick=0.08, on_update=on_update)

    # --- Step 3: final state ---
    print("\nFinal task tree:")
    print_tree(root)
    print(f"\nRoot progress: {root.progress * 100:.1f}%")
    print(f"Root status:   {root.status.name}")
    print(f"\nJSON snapshot:\n{json.dumps(root.to_dict(), indent=2)}")


if __name__ == "__main__":
    main()
