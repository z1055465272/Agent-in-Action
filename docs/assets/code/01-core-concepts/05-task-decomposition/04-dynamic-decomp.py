"""Dynamic LLM-driven task decomposition with ReAct loop (simulated, ~300 lines)."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto


class TaskStatus(Enum):
    PENDING = auto()
    IN_PROGRESS = auto()
    SUCCESS = auto()
    FAILED = auto()
    SKIPPED = auto()


@dataclass
class Task:
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    depends_on: list[str] = field(default_factory=list)
    result: str = ""

    def is_ready(self, completed: set[str]) -> bool:
        return all(d in completed for d in self.depends_on)


@dataclass
class Observation:
    source_task: str
    success: bool
    content: str
    data: dict = field(default_factory=dict)


class SimulatedLLM:
    """Mock LLM — deterministic, no external API needed."""

    @staticmethod
    def reason(state_summary: str) -> str:
        if "initial_plan" in state_summary.lower():
            return ("I need to decompose this goal into subtasks. "
                    "Start with data collection, then analysis, then synthesis.")
        if "collect_commits" in state_summary:
            return ("Commit API rate-limited. Fall back to "
                    "release-notes and changelog instead.")
        if "analyze_issues" in state_summary:
            return ("High bug density detected. I should add a "
                    "test-suite inspection subtask.")
        if "all_analysis_done" in state_summary:
            return "All analysis complete. Synthesizing final report."
        return "Checking pending and failed tasks to decide next action."

    @staticmethod
    def generate_plan(goal: str) -> list[dict]:
        return [
            {"id": "t1", "desc": "Collect recent commits from repository", "dep": []},
            {"id": "t2", "desc": "Analyze open issues and bug density", "dep": []},
            {"id": "t3", "desc": "Check dependency health and vulnerabilities", "dep": []},
            {"id": "t4", "desc": "Analyze commit patterns and velocity", "dep": ["t1"]},
            {"id": "t5", "desc": "Categorize issues by severity and component", "dep": ["t2"]},
            {"id": "t6", "desc": "Summarize dependency risks", "dep": ["t3"]},
            {"id": "t7", "desc": "Synthesize all findings into final report", "dep": ["t4", "t5", "t6"]},
        ]

    @staticmethod
    def decide_action(tasks: list[Task], completed: set[str], failed: set[str]) -> str:
        for t in tasks:
            if t.status == TaskStatus.PENDING and any(d in failed for d in t.depends_on):
                t.status = TaskStatus.SKIPPED
        ready = [t for t in tasks if t.status == TaskStatus.PENDING and t.is_ready(completed)]
        return ready[0].id if ready else "synthesize"

    @staticmethod
    def execute_task(task_id: str) -> Observation:
        results = {
            "t1": Observation("t1", False, "GitHub API rate limit exceeded.", {"error": "rate_limited"}),
            "t2": Observation("t2", True, "47 open issues, bug density 0.34, top area: auth.",
                              {"total_issues": 47, "bug_density": 0.34, "bug_count": 16}),
            "t3": Observation("t3", True, "23 deps, 2 critical (lodash, axios).",
                              {"total_deps": 23, "critical": 2}),
            "t4": Observation("t4", False, "Cannot analyze commits -- source data unavailable.",
                              {"blocked_by": "t1"}),
            "t5": Observation("t5", True, "16 bugs, 20 features, 11 tech-debt. Auth most impacted.",
                              {"bugs": 16, "features": 20, "tech_debt": 11}),
            "t6": Observation("t6", True, "6 advisories, 2 critical. Update recommended.",
                              {"advisories": 6}),
        }
        return results.get(task_id, Observation(task_id, True, f"Executed {task_id}.", {}))

    _applied_fallbacks: set[str] = set()

    @staticmethod
    def adapt_plan(original_tasks: list[Task], completed: set[str],
                   failed: set[str], observations: list[Observation]) -> list[dict] | None:
        if "t1" in failed and "t1_fallback" not in SimulatedLLM._applied_fallbacks:
            SimulatedLLM._applied_fallbacks.add("t1_fallback")
            return [
                {"id": "t1b", "desc": "Fetch release-notes and changelog (fallback)", "dep": []},
                {"id": "t4b", "desc": "Analyze changelog trends and release velocity", "dep": ["t1b"]},
            ]
        if ("test_suite_check" not in SimulatedLLM._applied_fallbacks
                and any(o.source_task == "t2" and o.data.get("bug_density", 0) > 0.3 for o in observations)):
            SimulatedLLM._applied_fallbacks.add("test_suite_check")
            return [{"id": "t8", "desc": "Inspect test suite coverage and CI pipeline health", "dep": []}]
        return None

    @staticmethod
    def synthesize_report(tasks: list[Task], observations: list[Observation]) -> str:
        lines = [f"[{o.source_task}] {'SUCCESS' if o.success else 'FAILED'}: {o.content}" for o in observations]
        report = "## Final Project Health Report\n\n" + "\n".join(lines) + "\n\n**Recommendation:** "
        successes = sum(1 for o in observations if o.success)
        ratio = successes / len(observations) if observations else 1
        if ratio == 1:
            report += "Project is healthy. No action required."
        elif ratio >= 0.6:
            report += "Moderate concerns. Address critical vulnerabilities."
        else:
            report += "Significant issues found. Schedule remediation sprint."
        return report


# ═══════════════════════════════════════════════════════════════════════
#  Agent  —  ReAct loop with dynamic plan adaptation
# ═══════════════════════════════════════════════════════════════════════

class DynamicDecompAgent:
    """ReAct loop agent: reason -> act -> observe -> repeat, with plan adaptation."""

    def __init__(self, goal: str, llm: SimulatedLLM | None = None):
        self.goal = goal
        self.llm = llm or SimulatedLLM()
        self.tasks: list[Task] = []
        self.completed: set[str] = set()
        self.failed: set[str] = set()
        self.observations: list[Observation] = []
        self.plan_version = 0

    def run(self, verbose: bool = True) -> str:
        self._log("=" * 62, verbose)
        self._log(f"GOAL: {self.goal}", verbose)
        self._log("=" * 62, verbose)
        self._reason(verbose)
        self._generate_initial_plan(verbose)

        step = 0
        while not self._all_done():
            step += 1
            self._log(f"\n--- ReAct Step {step} ---", verbose)
            self._reason(verbose)

            action = self.llm.decide_action(self.tasks, self.completed, self.failed)
            if action == "synthesize":
                if self.failed:
                    self._try_adapt_plan(verbose)
                    if not self._all_done():
                        continue
                break

            task = next(t for t in self.tasks if t.id == action)
            self._execute_task(task, verbose)
            if task.status == TaskStatus.FAILED:
                self._try_adapt_plan(verbose)

        report = self.llm.synthesize_report(self.tasks, self.observations)
        self._log("\n" + "=" * 62, verbose)
        self._log("FINAL REPORT", verbose)
        self._log(report, verbose)
        self._log("=" * 62, verbose)
        return report

    # ── Internal helpers ──────────────────────────────────────────────

    def _reason(self, verbose: bool) -> None:
        parts = []
        if self.plan_version == 0:
            parts.append("initial_plan not yet generated")
        if "t1" in self.failed:
            parts.append("collect_commits failed")
        if any(o.source_task == "t2" for o in self.observations):
            parts.append("analyze_issues done")
        if self.completed and not self.failed:
            parts.append("all_analysis_done")
        thought = self.llm.reason("; ".join(parts) or "starting state")
        self._log(f"  [REASON] {thought}", verbose)

    def _generate_initial_plan(self, verbose: bool) -> None:
        self.plan_version += 1
        self.tasks = [Task(id=p["id"], description=p["desc"], depends_on=p["dep"])
                      for p in self.llm.generate_plan(self.goal)]
        self._log(f"\n  [PLAN v{self.plan_version}] Generated {len(self.tasks)} tasks:", verbose)
        for t in self.tasks:
            deps = f" (depends on: {t.depends_on})" if t.depends_on else ""
            self._log(f"    {t.id}: {t.description}{deps}", verbose)

    def _execute_task(self, task: Task, verbose: bool) -> None:
        task.status = TaskStatus.IN_PROGRESS
        self._log(f"  [ACT] Executing {task.id}: {task.description}", verbose)
        obs = self.llm.execute_task(task.id)
        task.result = obs.content
        task.status = TaskStatus.SUCCESS if obs.success else TaskStatus.FAILED
        (self.completed if obs.success else self.failed).add(task.id)
        label = "SUCCEEDED" if obs.success else "FAILED"
        self._log(f"  [OBSERVE] {task.id} {label}: {obs.content[:80]}...", verbose)
        self.observations.append(obs)

    def _try_adapt_plan(self, verbose: bool) -> None:
        data = self.llm.adapt_plan(self.tasks, self.completed, self.failed, self.observations)
        if data is None:
            return
        self.plan_version += 1
        new_tasks = [Task(id=p["id"], description=p["desc"], depends_on=p["dep"]) for p in data]

        replacements: dict[str, str] = {}
        for nt in new_tasks:
            for existing in self.tasks:
                if existing.id != nt.id and nt.id.startswith(existing.id):
                    replacements[existing.id] = nt.id

        self.tasks.extend(new_tasks)
        for t in self.tasks:
            for old_id, new_id in replacements.items():
                if old_id in t.depends_on:
                    t.depends_on.remove(old_id)
                    t.depends_on.append(new_id)
                    self._log(f"  [ADAPT] Updated {t.id} dependency: {old_id} -> {new_id}", verbose)

        self._log(f"  [ADAPT v{self.plan_version}] Plan adapted: added {len(new_tasks)} new task(s)", verbose)
        for nt in new_tasks:
            self._log(f"    + {nt.id}: {nt.description}", verbose)

    def _all_done(self) -> bool:
        return all(t.status in (TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.SKIPPED) for t in self.tasks)

    @staticmethod
    def _log(msg: str, verbose: bool) -> None:
        if verbose:
            print(msg)


def main():
    goal = ("Analyze the health of the open-source project 'my-lib' "
            "by examining commits, issues, dependencies, and producing "
            "a final health report with actionable recommendations.")
    agent = DynamicDecompAgent(goal)
    return agent.run(verbose=True)


if __name__ == "__main__":
    main()
