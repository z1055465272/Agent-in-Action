"""
03-vector-memory.py — Vector-Based Memory Store (TF-IDF + Cosine Similarity)

A self-contained demonstration of:
  1. Building an in-memory vector store using TF-IDF from scratch
  2. Storing text chunks as sparse vectors
  3. Retrieving the most semantically relevant chunks via cosine similarity
  4. Using retrieved chunks in a retrieval-augmented conversation prompt
  5. Explaining *why* each chunk was retrieved (term contribution breakdown)

No external dependencies — pure Python standard library.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable


# ═══════════════════════════════════════════════════════════════════════════════
# 1.  Tokeniser & stop-word list
# ═══════════════════════════════════════════════════════════════════════════════

_DEFAULT_STOP_WORDS: frozenset[str] = frozenset(
    "a an the and or but in on at to for of with by from as is it are was were "
    "be been being have has had do does did will would shall should may might "
    "can could must its their your our my me we you he she they this that "
    "these those what which who whom not no nor if then else so".split()
)


def _tokenise(text: str, stop_words: frozenset[str] = _DEFAULT_STOP_WORDS) -> list[str]:
    """Lower-case, split on non-alpha, filter short tokens and stop words."""
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in stop_words]


# ═══════════════════════════════════════════════════════════════════════════════
# 2.  TF-IDF vectoriser (incremental)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TfIdfVectoriser:
    """Incremental TF-IDF vectoriser that learns from every document added."""

    # document frequency: term -> number of documents containing it
    _df: Counter[str] = field(default_factory=Counter, init=False, repr=False)
    _n_docs: int = field(default=0, init=False, repr=False)
    _vocab: dict[str, int] = field(default_factory=dict, init=False, repr=False)
    _frozen: bool = field(default=False, init=False, repr=False)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fit(self, documents: list[str]) -> "TfIdfVectoriser":
        """Learn vocabulary and document frequencies from a list of texts."""
        for doc in documents:
            self._add_document(doc)
        self._frozen = True
        return self

    def partial_fit(self, documents: list[str]) -> "TfIdfVectoriser":
        """Learn from more documents without resetting existing state."""
        for doc in documents:
            self._add_document(doc)
        return self

    def transform(self, text: str) -> dict[str, float]:
        """Return a sparse vector (term -> tf-idf weight) for *text*."""
        tokens = _tokenise(text)
        if not tokens:
            return {}

        tf = Counter(tokens)
        max_tf = max(tf.values())
        n = max(self._n_docs, 1)  # guard against zero docs

        vector: dict[str, float] = {}
        for term, count in tf.items():
            if term not in self._vocab:
                continue  # skip unknown terms (vocabulary mismatch)
            # TF = 0.5 + 0.5 * (term_freq / max_term_freq)   — augmented frequency
            tf_weight = 0.5 + 0.5 * (count / max_tf)
            idf = math.log((1 + n) / (1 + self._df[term])) + 1.0  # smooth idf
            vector[term] = round(tf_weight * idf, 6)
        return vector

    def fit_transform(self, text: str) -> dict[str, float]:
        """Convenience: partial_fit then transform (used for store)."""
        self._add_document(text)
        return self.transform(text)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _add_document(self, doc: str) -> None:
        if self._frozen:
            raise RuntimeError("Vectoriser is frozen — call partial_fit to extend.")
        tokens = _tokenise(doc)
        if not tokens:
            return
        self._n_docs += 1
        for term in set(tokens):
            self._df[term] += 1
            if term not in self._vocab:
                self._vocab[term] = len(self._vocab)

    # ------------------------------------------------------------------
    # Introspection helpers (for explanations)
    # ------------------------------------------------------------------

    @property
    def vocabulary_size(self) -> int:
        return len(self._vocab)

    def idf(self, term: str) -> float:
        n = max(self._n_docs, 1)
        return round(math.log((1 + n) / (1 + self._df.get(term, 0))) + 1.0, 4)

    def document_frequency(self, term: str) -> int:
        return self._df.get(term, 0)


# ═══════════════════════════════════════════════════════════════════════════════
# 3.  Cosine similarity between two sparse vectors
# ═══════════════════════════════════════════════════════════════════════════════

def cosine_similarity(a: dict[str, float], b: dict[str, float]) -> float:
    """Cosine similarity between two sparse term -> weight dicts."""
    if not a or not b:
        return 0.0

    intersection = set(a) & set(b)
    if not intersection:
        return 0.0

    dot = sum(a[t] * b[t] for t in intersection)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return round(dot / (norm_a * norm_b), 6)


# ═══════════════════════════════════════════════════════════════════════════════
# 4.  Vector Memory Store
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class VectorMemory:
    """
    In-memory store that maintains a text chunk alongside its TF-IDF vector.
    Supports semantic (cosine) search with per-term contribution breakdown.
    """

    _vectoriser: TfIdfVectoriser = field(default_factory=TfIdfVectoriser)
    _chunks: list[str] = field(default_factory=list, init=False, repr=False)
    _vectors: list[dict[str, float]] = field(default_factory=list, init=False, repr=False)

    # ------------------------------------------------------------------
    # Insert
    # ------------------------------------------------------------------

    def add(self, text: str) -> None:
        """Add a single text chunk to memory (updates vectoriser + stores vector)."""
        self._vectoriser.partial_fit([text])
        vec = self._vectoriser.transform(text)
        self._chunks.append(text)
        self._vectors.append(vec)

    def add_many(self, texts: list[str]) -> None:
        """Add multiple chunks at once."""
        for t in texts:
            self.add(t)

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    @dataclass
    class SearchResult:
        chunk: str
        score: float
        index: int
        term_breakdown: dict[str, float] = field(default_factory=dict)

    def search(
        self,
        query: str,
        k: int = 3,
        threshold: float = 0.0,
        explain: bool = True,
    ) -> list[SearchResult]:
        """
        Return top-k chunks most semantically similar to *query*.

        Parameters
        ----------
        query : str
            The search query.
        k : int
            Number of results to return.
        threshold : float
            Minimum cosine similarity score.
        explain : bool
            If True, include per-term contribution breakdown.

        Returns
        -------
        list[SearchResult]
            Results sorted by descending score.
        """
        q_vec = self._vectoriser.transform(query)
        if not q_vec:
            return []

        scored: list[VectorMemory.SearchResult] = []
        for idx, (chunk, doc_vec) in enumerate(zip(self._chunks, self._vectors)):
            score = cosine_similarity(q_vec, doc_vec)
            if score < threshold:
                continue

            r = VectorMemory.SearchResult(
                chunk=chunk,
                score=score,
                index=idx,
            )
            if explain:
                # Breakdown: for each query term present in the doc, show
                # its contribution to the dot product (weighted by both vectors)
                common = set(q_vec) & set(doc_vec)
                r.term_breakdown = {
                    t: round(q_vec[t] * doc_vec[t], 6) for t in sorted(common)
                }
            scored.append(r)

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:k]

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    @property
    def size(self) -> int:
        return len(self._chunks)

    def stats(self) -> dict:
        return {
            "chunks": self.size,
            "vocabulary": self._vectoriser.vocabulary_size,
            "doc_frequencies": dict(
                sorted(self._vectoriser._df.items(), key=lambda x: -x[1])[:10]
            ),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 5.  Retrieval-Augmented "Conversation" helper
# ═══════════════════════════════════════════════════════════════════════════════

def retrieval_augmented_prompt(
    memory: VectorMemory,
    user_query: str,
    k: int = 3,
) -> str:
    """
    Retrieve relevant context from memory and build a prompt that includes it.
    Returns both the prompt text and prints the retrieval reasoning.
    """
    results = memory.search(user_query, k=k, explain=True)

    print(f"\n{'=' * 72}")
    print(f"  QUERY: \"{user_query}\"")
    print(f"{'=' * 72}")

    if not results:
        print("  (No relevant context found in memory.)\n")
        return f"User: {user_query}\n\n(No relevant context retrieved.)"

    print(f"\n  Top-{len(results)} retrieved chunks:\n")

    for i, r in enumerate(results, 1):
        print(f"  --- Result #{i} (score={r.score:.4f}) ---")
        print(f"      Chunk:  \"{r.chunk[:100]}{'...' if len(r.chunk) > 100 else ''}\"")
        if r.term_breakdown:
            print(f"      Why:    The following query terms matched, each contributing")
            print(f"              query_tfidf * doc_tfidf to the dot product:")
            for term, contrib in sorted(r.term_breakdown.items(), key=lambda x: -x[1]):
                print(f"                \"{term}\"  ->  contrib = {contrib:.6f}")
        print()

    context = "\n".join(f"[{i}] {r.chunk}" for i, r in enumerate(results, 1))
    prompt = (
        "You are a helpful assistant. Use the following retrieved context to answer "
        "the user's question. If the context is insufficient, say so.\n\n"
        f"--- Retrieved Context ---\n{context}\n"
        f"--- End Context ---\n\nUser: {user_query}\nAssistant:"
    )
    return prompt


# ═══════════════════════════════════════════════════════════════════════════════
# 6.  Demonstration (runs when script is executed directly)
# ═══════════════════════════════════════════════════════════════════════════════

def _demo() -> None:
    print("=" * 72)
    print("  VECTOR MEMORY DEMONSTRATION")
    print("  (TF-IDF + Cosine Similarity, zero external dependencies)")
    print("=" * 72)

    # --- Populate memory with knowledge chunks ---
    memory = VectorMemory()

    knowledge_base = [
        # AI / ML concepts
        "The Transformer architecture uses self-attention mechanisms to process "
        "sequential data in parallel, enabling efficient training on large text corpora.",
        "Reinforcement learning trains an agent to maximise cumulative reward through "
        "trial-and-error interaction with an environment.",
        "Convolutional neural networks (CNNs) use convolutional filters to extract "
        "spatial features from grid-like data such as images.",
        "Gradient descent is an optimisation algorithm that iteratively adjusts model "
        "parameters to minimise a loss function.",
        # Programming topics
        "Python's Global Interpreter Lock (GIL) prevents multiple native threads from "
        "executing Python bytecodes simultaneously, limiting CPU-bound parallelism.",
        "Asyncio is a Python library for writing concurrent code using the async/await "
        "syntax, ideal for I/O-bound workloads.",
        "A decorator in Python is a function that takes another function and extends "
        "its behaviour without explicitly modifying its source code.",
        # General knowledge
        "The Amazon rainforest produces about 20% of the world's oxygen and is home to "
        "an estimated 390 billion individual trees across 16,000 species.",
        "Venus has a thick carbon-dioxide atmosphere that creates a runaway greenhouse "
        "effect, making it the hottest planet in the solar system.",
    ]

    print("\n  Storing knowledge chunks...")
    memory.add_many(knowledge_base)
    print(f"  Stored {memory.size} chunks (vocabulary size: {memory.stats()['vocabulary']})")

    # --- Semantic search queries ---
    queries = [
        "How do transformers work?",
        "What limits Python threading?",
        "Tell me about rainforests",
        "How does backpropagation work?",  # Not in memory — shows graceful degradation
    ]

    for q in queries:
        prompt = retrieval_augmented_prompt(memory, q, k=2)
        print(f"  Generated prompt ({len(prompt)} chars):\n")
        # Show only first 200 chars to keep output tidy
        print(f"    {prompt[:200]}...")
        print(f"    [... prompt truncated for display ...]")
        print()

    # --- Show memory stats ---
    print(f"\n  Final memory stats: {memory.stats()}")
    print("=" * 72)
    print("  Demonstration complete.")


if __name__ == "__main__":
    _demo()
