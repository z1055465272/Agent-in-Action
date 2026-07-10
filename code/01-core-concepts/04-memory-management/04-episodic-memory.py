"""
Episode 04: Episodic Memory — Learning from Past Experiences

Episodic memory stores specific experiences (episodes) an agent has lived
through, including what happened, the context, the action taken, and the
outcome. Unlike semantic memory (facts) or procedural memory (skills),
episodic memory is autobiographical — it captures the "what, when, and
where" of each event.

This script demonstrates:
  1. Episode creation — storing experiences as structured records
  2. Episode retrieval — finding relevant past experiences by similarity
  3. Outcome reflection — how past outcomes influence future decisions
  4. Memory consolidation — moving working memories into episodic storage
  5. Simulated LLM calls — realistic agent reasoning without an actual LLM

Run it:
    python 04-episodic-memory.py
"""

import json
import time
import textwrap
import random
from dataclasses import dataclass, field, asdict
from typing import Optional
from enum import Enum


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

class Outcome(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    PARTIAL = "partial"


@dataclass
class Episode:
    """A single episodic memory — one thing the agent experienced."""
    episode_id: int
    timestamp: float           # when it happened
    context: str               # situation / user request
    agent_action: str          # what the agent decided to do
    outcome: Outcome           # how it turned out
    reflection: str            # what the agent learned from this
    consolidated: bool = False # True once moved to long-term store

    def age_minutes(self) -> float:
        return (time.time() - self.timestamp) / 60.0

    def summary(self) -> str:
        return (
            f"[#{self.episode_id}] {self.context[:50]:50s} "
            f"-> {self.outcome.value:8s} "
            f"({self.age_minutes():.0f}m ago)"
        )


@dataclass
class WorkingMemory:
    """Short-term scratchpad before episodes are consolidated."""
    context: str
    agent_action: str
    outcome: Optional[Outcome] = None
    reflection: str = ""
    created_at: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Similarity helper (simulated embedding)
# ---------------------------------------------------------------------------

def semantic_similarity(a: str, b: str) -> float:
    """
    Simulated embedding similarity.

    In a real agent this would be cosine similarity of embeddings from a
    model like text-embedding-3-small.  Here we use a bag-of-words Jaccard
    overlap with a few domain heuristics to produce plausible scores.
    """
    a_tokens = set(a.lower().split())
    b_tokens = set(b.lower().split())
    if not a_tokens or not b_tokens:
        return 0.0
    intersection = a_tokens & b_tokens
    union = a_tokens | b_tokens
    jaccard = len(intersection) / len(union)

    # Boost when key domain words overlap (simulates embedding semantics)
    domain_words = {"error", "retry", "timeout", "config", "api", "auth",
                    "permission", "database", "deploy", "rollback", "cache"}
    domain_overlap = len(
        (a_tokens & domain_words) & (b_tokens & domain_words)
    )
    boost = min(domain_overlap * 0.05, 0.2)

    return min(jaccard + boost, 1.0)


# ---------------------------------------------------------------------------
# Simulated LLM calls
# ---------------------------------------------------------------------------

def llm_decide(context: str, relevant_episodes: list[Episode]) -> str:
    """
    Simulated LLM call: given a context and past episodes, decide an action.

    The synthetic logic checks past episodes for similar situations and
    biases the decision toward actions that previously succeeded.
    """
    if not relevant_episodes:
        # No past experience — use a default heuristic
        if any(kw in context.lower() for kw in ("error", "fail", "timeout")):
            return "retry with exponential backoff"
        if any(kw in context.lower() for kw in ("config", "setting")):
            return "validate configuration before applying"
        return "proceed with default strategy"

    # Score each candidate action by past success rate
    action_scores: dict[str, list[Outcome]] = {}
    for ep in relevant_episodes:
        action_scores.setdefault(ep.agent_action, []).append(ep.outcome)

    best_action = None
    best_score = -1.0

    for action, outcomes in action_scores.items():
        successes = sum(1 for o in outcomes if o == Outcome.SUCCESS)
        partials  = sum(1 for o in outcomes if o == Outcome.PARTIAL)
        total     = len(outcomes)
        score = (successes + 0.5 * partials) / total
        if score > best_score:
            best_score = score
            best_action = action

    if best_action is None:
        return "fallback: use safe default"

    # If the best action still failed more than half the time, adjust
    if best_score < 0.5:
        return f"modified-{best_action} (adjusted based on past failures)"

    return best_action


def llm_reflect(context: str, action: str, outcome: Outcome) -> str:
    """Simulated LLM reflection on what happened."""
    reflections = {
        Outcome.SUCCESS: (
            f"The '{action}' strategy worked well for '{context[:40]}...'. "
            "Repeating this approach in similar scenarios is advisable."
        ),
        Outcome.FAILURE: (
            f"The '{action}' strategy failed for '{context[:40]}...'. "
            "Consider alternatives — the issue may require a different approach."
        ),
        Outcome.PARTIAL: (
            f"The '{action}' strategy partially addressed '{context[:40]}...'. "
            "It helped but needs refinement for full resolution."
        ),
    }
    return reflections[outcome]


# ---------------------------------------------------------------------------
# Episodic Memory System
# ---------------------------------------------------------------------------

class EpisodicMemorySystem:
    """
    The agent's episodic memory — stores, retrieves, and consolidates
    experiences so that past outcomes inform future decisions.
    """

    def __init__(self, consolidation_threshold: int = 3):
        self.episodes: list[Episode] = []
        self.working_memories: list[WorkingMemory] = []
        self._next_id = 1
        self.consolidation_threshold = consolidation_threshold
        # Track decisions for the summary report
        self._decision_log: list[dict] = []

    # ---- Working memory ------------------------------------------------

    def remember_working(self, context: str, action: str) -> None:
        """Store an experience in working (short-term) memory."""
        wm = WorkingMemory(context=context, agent_action=action)
        self.working_memories.append(wm)
        print(f"  [WM] Working memory created for: {context[:50]}...")

    def resolve_working(self, context: str, outcome: Outcome) -> None:
        """
        Resolve a working memory with its outcome and optionally consolidate
        it into episodic (long-term) memory.
        """
        for wm in reversed(self.working_memories):
            if wm.context == context and wm.outcome is None:
                wm.outcome = outcome
                wm.reflection = llm_reflect(wm.context, wm.agent_action, outcome)
                print(f"  [WM] Resolved -> {outcome.value}")
                self._try_consolidate(wm)
                return
        print(f"  [WM] No matching working memory found for: {context[:50]}...")

    def _try_consolidate(self, wm: WorkingMemory) -> None:
        """
        Consolidate a working memory into episodic storage.
        In a real agent this might happen after N hours, on session end,
        or when the working memory buffer is full.
        """
        episode = Episode(
            episode_id=self._next_id,
            timestamp=wm.created_at,
            context=wm.context,
            agent_action=wm.agent_action,
            outcome=wm.outcome,          # type: ignore[arg-type]
            reflection=wm.reflection,
            consolidated=True,
        )
        self._next_id += 1
        self.episodes.append(episode)
        print(f"  >>> Consolidated into Episode #{episode.episode_id}")

    # ---- Retrieval -----------------------------------------------------

    def retrieve_similar(self, context: str, top_k: int = 3) -> list[Episode]:
        """
        Retrieve episodes most similar to the given context.

        In a real agent this would be a vector DB / embedding search.
        """
        scored = [
            (ep, semantic_similarity(context, ep.context))
            for ep in self.episodes
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [ep for ep, sim in scored[:top_k] if sim > 0.1]

    # ---- Decision making -----------------------------------------------

    def decide(self, context: str) -> str:
        """
        Make a decision informed by past episodic memories.

        This is the core loop: retrieve relevant experiences, simulate an
        LLM call that considers them, and return an action.
        """
        similar = self.retrieve_similar(context)

        if similar:
            print(f"  [Retrieved {len(similar)} relevant episode(s)]")
            for ep in similar:
                print(f"    {ep.summary()}")
        else:
            print("  [No relevant past episodes — exploring fresh]")

        action = llm_decide(context, similar)
        print(f"  [Decision] {action}")

        self._decision_log.append({
            "context": context,
            "action": action,
            "num_episodes_used": len(similar),
        })

        return action

    # ---- Reporting -----------------------------------------------------

    def report(self) -> str:
        """Produce a report of all episodes and the decision log."""
        lines = ["=" * 72]
        lines.append("EPISODIC MEMORY REPORT")
        lines.append("=" * 72)

        lines.append(f"\nTotal episodes stored: {len(self.episodes)}")
        lines.append(f"Working memories pending: "
                     f"{sum(1 for w in self.working_memories if w.outcome is None)}")

        if self.episodes:
            lines.append("\n--- Stored Episodes ---")
            for ep in self.episodes:
                lines.append(f"  {ep.summary()}")
                lines.append(f"       Action: {ep.agent_action}")
                lines.append(f"       Reflection: {ep.reflection[:70]}...")

        if self._decision_log:
            lines.append("\n--- Decision History ---")
            for i, d in enumerate(self._decision_log, 1):
                lines.append(f"  {i}. Context: {d['context'][:50]}...")
                lines.append(f"     Action : {d['action']}")
                lines.append(f"     Episodes consulted: {d['num_episodes_used']}")

        lines.append("\n" + "=" * 72)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main demonstration
# ---------------------------------------------------------------------------

def demo():
    print("=" * 72)
    print("  EPISODIC MEMORY DEMONSTRATION")
    print("  How past experiences shape future decisions")
    print("=" * 72)

    agent = EpisodicMemorySystem(consolidation_threshold=3)

    # ---- Scenario 1: First interaction (no history) --------------------
    print("\n" + "-" * 72)
    print("SCENARIO 1: First interaction — no episodic history yet")
    print("-" * 72)

    ctx1 = "User reports a 503 timeout on the payment API"
    action1 = agent.decide(ctx1)
    agent.remember_working(ctx1, action1)

    # Simulate outcome
    print("  [Simulating outcome: SUCCESS]")
    agent.resolve_working(ctx1, Outcome.SUCCESS)

    # ---- Scenario 2: Similar situation (should retrieve episode 1) ----
    print("\n" + "-" * 72)
    print("SCENARIO 2: Similar situation — should retrieve past episode")
    print("-" * 72)

    ctx2 = "Payment API is returning 503 errors intermittently"
    action2 = agent.decide(ctx2)
    agent.remember_working(ctx2, action2)

    print("  [Simulating outcome: SUCCESS]")
    agent.resolve_working(ctx2, Outcome.SUCCESS)

    # ---- Scenario 3: Different domain (low similarity) -----------------
    print("\n" + "-" * 72)
    print("SCENARIO 3: Unrelated context — low similarity to past episodes")
    print("-" * 72)

    ctx3 = "User wants to change their account email address"
    action3 = agent.decide(ctx3)
    agent.remember_working(ctx3, action3)
    print("  [Simulating outcome: SUCCESS]")
    agent.resolve_working(ctx3, Outcome.SUCCESS)

    # ---- Scenario 4: Failed attempt (negative learning) ----------------
    print("\n" + "-" * 72)
    print("SCENARIO 4: A failure — agent learns what NOT to do")
    print("-" * 72)

    ctx4 = "Database connection pool keeps exhausting connections"
    action4 = agent.decide(ctx4)
    agent.remember_working(ctx4, action4)
    print("  [Simulating outcome: FAILURE]")
    agent.resolve_working(ctx4, Outcome.FAILURE)

    # ---- Scenario 5: Similar to failure (should adjust strategy) -------
    print("\n" + "-" * 72)
    print("SCENARIO 5: Similar to the failure — agent should adapt")
    print("-" * 72)

    ctx5 = "Database pool is exhausted again under high load"
    action5 = agent.decide(ctx5)
    agent.remember_working(ctx5, action5)
    print("  [Simulating outcome: SUCCESS (adjusted strategy worked)]")
    agent.resolve_working(ctx5, Outcome.SUCCESS)

    # ---- Scenario 6: Partial outcome -----------------------------------
    print("\n" + "-" * 72)
    print("SCENARIO 6: Partial outcome — nuanced learning")
    print("-" * 72)

    ctx6 = "Cache invalidation is slow after config updates"
    action6 = agent.decide(ctx6)
    agent.remember_working(ctx6, action6)
    print("  [Simulating outcome: PARTIAL]")
    agent.resolve_working(ctx6, Outcome.PARTIAL)

    # ---- Final report --------------------------------------------------
    print("\n")
    print(agent.report())

    # ---- Summary of key takeaway ---------------------------------------
    print("\nKEY TAKEAWAY:")
    print("-" * 72)
    print(textwrap.dedent("""\
    Episodic memory lets an agent:
      1. Store specific experiences (episodes) with context, action, and outcome.
      2. Retrieve relevant episodes when facing a new situation.
      3. Bias decisions toward actions that historically succeeded.
      4. Learn from failures by avoiding or modifying past mistakes.
      5. Consolidate working memories into durable long-term storage.

    In a production agent, episodes would be stored in a vector database
    (e.g., Chroma, Pinecone, pgvector) and retrieved via embedding similarity.
    LLM calls would use real models (GPT-4, Claude, etc.) with the retrieved
    episodes injected into the system prompt as few-shot examples.
    """))


if __name__ == "__main__":
    demo()
