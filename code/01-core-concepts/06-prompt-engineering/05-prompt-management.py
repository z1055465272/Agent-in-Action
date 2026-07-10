"""
prompt-management.py — Enterprise Prompt Management System

A self-contained demonstration of production-grade prompt engineering infrastructure
including registration, versioning, A/B testing, evaluation, and simulated LLM calls.

Usage:
    python 05-prompt-management.py
"""

from __future__ import annotations

import datetime
import hashlib
import json
import random
import statistics
import textwrap
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple


# ──────────────────────────────────────────────────────────────────────────────
# 1. Prompt Template & Versioning
# ──────────────────────────────────────────────────────────────────────────────

class PromptRole(Enum):
    """Role classification for prompts."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    FEW_SHOT = "few_shot"


@dataclass
class PromptTemplate:
    """A single prompt template with variable placeholders and metadata."""

    template_id: str
    name: str
    role: PromptRole
    template: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    created_at: datetime.datetime = field(default_factory=datetime.datetime.utcnow)

    def render(self, **variables: Any) -> str:
        """Render the template by substituting {variable} placeholders."""
        try:
            return self.template.format(**variables)
        except KeyError as e:
            raise ValueError(f"Missing variable {e} in template '{self.name}'") from e

    def variables(self) -> List[str]:
        """Extract variable names from the template string."""
        names: List[str] = []
        in_brace = False
        buf: List[str] = []
        for ch in self.template:
            if ch == "{":
                in_brace = True
                buf = []
            elif ch == "}":
                in_brace = False
                var = "".join(buf).strip()
                if var and not var.startswith("{"):
                    names.append(var)
            elif in_brace:
                buf.append(ch)
        return sorted(set(names))

    def fingerprint(self) -> str:
        """Return a content-based hash for deduplication / version tracking."""
        raw = f"{self.role.value}||{self.template}||{self.description}"
        return hashlib.sha256(raw.encode()).hexdigest()[:12]


@dataclass
class PromptVersion:
    """A versioned snapshot of a prompt template."""

    version_id: str
    prompt_id: str
    version_number: int
    template: PromptTemplate
    parent_version_id: Optional[str] = None
    change_log: str = ""
    created_at: datetime.datetime = field(default_factory=datetime.datetime.utcnow)
    metrics_cache: Dict[str, float] = field(default_factory=dict)


# ──────────────────────────────────────────────────────────────────────────────
# 2. Prompt Registry
# ──────────────────────────────────────────────────────────────────────────────

class PromptRegistry:
    """Central registry for managing prompt templates and their versions."""

    def __init__(self) -> None:
        self._templates: Dict[str, PromptTemplate] = {}
        self._versions: Dict[str, List[PromptVersion]] = {}

    # ---- Template CRUD -------------------------------------------------------

    def register(self, template: PromptTemplate) -> PromptVersion:
        """Register a new prompt template (creates version 1)."""
        if template.template_id in self._templates:
            raise KeyError(f"Prompt '{template.template_id}' already exists")

        self._templates[template.template_id] = template
        version = PromptVersion(
            version_id=str(uuid.uuid4())[:8],
            prompt_id=template.template_id,
            version_number=1,
            template=template,
            change_log="Initial version",
        )
        self._versions[template.template_id] = [version]
        return version

    def get_template(self, prompt_id: str) -> Optional[PromptTemplate]:
        return self._templates.get(prompt_id)

    def list_templates(self) -> List[PromptTemplate]:
        return list(self._templates.values())

    def delete_template(self, prompt_id: str) -> None:
        self._templates.pop(prompt_id, None)
        self._versions.pop(prompt_id, None)

    # ---- Versioning ----------------------------------------------------------

    def create_version(
        self,
        prompt_id: str,
        new_template: PromptTemplate,
        change_log: str = "",
    ) -> PromptVersion:
        """Create a new version of an existing prompt template."""
        if prompt_id not in self._templates:
            raise KeyError(f"Prompt '{prompt_id}' not found")

        current = self._versions[prompt_id]
        parent = current[-1] if current else None
        version_number = (parent.version_number + 1) if parent else 1

        version = PromptVersion(
            version_id=str(uuid.uuid4())[:8],
            prompt_id=prompt_id,
            version_number=version_number,
            template=new_template,
            parent_version_id=parent.version_id if parent else None,
            change_log=change_log or f"Version {version_number}",
        )
        # Update the registered template
        self._templates[prompt_id] = new_template
        self._versions[prompt_id].append(version)
        return version

    def get_versions(self, prompt_id: str) -> List[PromptVersion]:
        return self._versions.get(prompt_id, [])

    def get_version(self, prompt_id: str, version_number: int) -> Optional[PromptVersion]:
        versions = self._versions.get(prompt_id, [])
        for v in versions:
            if v.version_number == version_number:
                return v
        return None


# ──────────────────────────────────────────────────────────────────────────────
# 3. Simulated LLM
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class LLMResponse:
    content: str
    latency_ms: float
    token_count: int
    model: str = "simulated-gpt-4"
    finish_reason: str = "stop"


class SimulatedLLM:
    """Mock LLM that returns simulated responses based on prompt content analysis."""

    def __init__(self, model: str = "simulated-gpt-4", base_latency: float = 200.0) -> None:
        self.model = model
        self.base_latency = base_latency
        self.call_count = 0

    def generate(self, prompt_text: str, temperature: float = 0.7) -> LLMResponse:
        """Simulate an LLM call — returns content derived from the prompt."""
        self.call_count += 1

        # Simulate latency with some jitter
        latency = self.base_latency + random.gauss(0, self.base_latency * 0.15)
        latency = max(50.0, latency)

        # Derive a response from prompt characteristics
        word_count = len(prompt_text.split())
        is_instructional = any(kw in prompt_text.lower()
                               for kw in ["you are", "act as", "role:", "system"])
        has_examples = "example" in prompt_text.lower() or "few_shot" in prompt_text.lower()
        has_json = "json" in prompt_text.lower() or "{" in prompt_text

        if is_instructional:
            quality = random.uniform(0.80, 0.98)
        elif has_examples:
            quality = random.uniform(0.75, 0.95)
        else:
            quality = random.uniform(0.55, 0.85)

        content_lines = [
            f"[Simulated response for {word_count}-word prompt]",
            f"Quality estimate: {quality:.1%}",
        ]

        if has_json:
            content_lines.append(
                json.dumps({"status": "ok", "quality": round(quality, 3)})
            )
        else:
            content_lines.append(
                f"Processed input of {word_count} tokens with confidence {quality:.2f}."
            )

        # Token count scales with prompt length
        token_count = max(10, int(word_count * 0.4 + random.gauss(0, 5)))

        return LLMResponse(
            content="\n".join(content_lines),
            latency_ms=round(latency, 1),
            token_count=token_count,
            model=self.model,
        )


# ──────────────────────────────────────────────────────────────────────────────
# 4. Evaluation Metrics
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class EvalResult:
    prompt_id: str
    version_number: int
    quality_score: float
    latency_ms: float
    token_count: int
    cost_estimate: float
    timestamp: datetime.datetime = field(default_factory=datetime.datetime.utcnow)


class PromptEvaluator:
    """Evaluate prompt quality using simulated metrics."""

    TOKEN_COST_PER_1K = 0.03   # $0.03 per 1K tokens (approximate GPT-4 pricing)

    def __init__(self, llm: SimulatedLLM, num_trials: int = 5) -> None:
        self.llm = llm
        self.num_trials = num_trials
        self.history: List[EvalResult] = []

    def evaluate(
        self,
        prompt_text: str,
        prompt_id: str,
        version_number: int,
    ) -> EvalResult:
        """Run multiple trials and aggregate metrics."""
        scores: List[float] = []
        latencies: List[float] = []
        tokens: List[int] = []

        for _ in range(self.num_trials):
            resp = self.llm.generate(prompt_text)
            # Parse quality from response
            quality = self._extract_quality(resp.content)
            scores.append(quality)
            latencies.append(resp.latency_ms)
            tokens.append(resp.token_count)

        avg_quality = statistics.mean(scores)
        avg_latency = statistics.mean(latencies)
        avg_tokens = int(statistics.mean(tokens))
        cost = (avg_tokens / 1000) * self.TOKEN_COST_PER_1K

        result = EvalResult(
            prompt_id=prompt_id,
            version_number=version_number,
            quality_score=round(avg_quality, 4),
            latency_ms=round(avg_latency, 1),
            token_count=avg_tokens,
            cost_estimate=round(cost, 6),
        )
        self.history.append(result)
        return result

    @staticmethod
    def _extract_quality(content: str) -> float:
        """Extract a quality score from a simulated response."""
        import re
        m = re.search(r"Quality estimate:\s*([\d.]+%)", content)
        if m:
            return float(m.group(1).replace("%", "")) / 100.0
        m = re.search(r"confidence\s+([\d.]+)", content)
        if m:
            return float(m.group(1))
        return random.uniform(0.5, 0.9)

    def summary(self, result: EvalResult) -> str:
        return (
            f"  Quality:       {result.quality_score:.2%}\n"
            f"  Latency:       {result.latency_ms:.0f} ms\n"
            f"  Tokens:        {result.token_count}\n"
            f"  Cost (est.):   ${result.cost_estimate:.6f}"
        )


# ──────────────────────────────────────────────────────────────────────────────
# 5. A/B Testing
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class ABTestConfig:
    name: str
    prompt_id: str
    variant_a_version: int
    variant_b_version: int
    split_ratio: float = 0.5  # fraction of traffic to variant B
    sample_size: int = 30

    def pick_variant(self) -> str:
        """Randomly assign a variant ('A' or 'B') based on split ratio."""
        return "B" if random.random() < self.split_ratio else "A"


@dataclass
class ABTestResult:
    config: ABTestConfig
    variant_a_metrics: EvalResult
    variant_b_metrics: EvalResult
    improvement_pct: float
    winner: str  # "A", "B", or "tie"

    def report(self) -> str:
        lines = [
            f"\n{'='*60}",
            f"  A/B Test: {self.config.name}",
            f"{'='*60}",
            f"  Variant A (v{self.config.variant_a_version}):",
            f"    Quality: {self.variant_a_metrics.quality_score:.2%}",
            f"    Latency: {self.variant_a_metrics.latency_ms:.0f} ms",
            f"    Cost:    ${self.variant_a_metrics.cost_estimate:.6f}",
            f"  Variant B (v{self.config.variant_b_version}):",
            f"    Quality: {self.variant_b_metrics.quality_score:.2%}",
            f"    Latency: {self.variant_b_metrics.latency_ms:.0f} ms",
            f"    Cost:    ${self.variant_b_metrics.cost_estimate:.6f}",
            f"  Improvement: {self.improvement_pct:+.2%}",
            f"  Winner:      {self.winner}",
            f"{'='*60}",
        ]
        return "\n".join(lines)


class ABTestingEngine:
    """Orchestrates A/B tests between prompt versions."""

    def __init__(self, registry: PromptRegistry, evaluator: PromptEvaluator) -> None:
        self.registry = registry
        self.evaluator = evaluator
        self.results: List[ABTestResult] = []

    def run_test(self, config: ABTestConfig, render_vars: Dict[str, Any]) -> ABTestResult:
        """Run an A/B test comparing two versions of a prompt."""
        version_a = self.registry.get_version(config.prompt_id, config.variant_a_version)
        version_b = self.registry.get_version(config.prompt_id, config.variant_b_version)

        if not version_a or not version_b:
            raise ValueError("One or both versions not found")

        text_a = version_a.template.render(**render_vars)
        text_b = version_b.template.render(**render_vars)

        metrics_a = self.evaluator.evaluate(text_a, config.prompt_id, config.variant_a_version)
        metrics_b = self.evaluator.evaluate(text_b, config.prompt_id, config.variant_b_version)

        improvement = metrics_b.quality_score - metrics_a.quality_score
        winner = "B" if improvement > 0.01 else ("A" if improvement < -0.01 else "tie")

        result = ABTestResult(
            config=config,
            variant_a_metrics=metrics_a,
            variant_b_metrics=metrics_b,
            improvement_pct=round(improvement, 4),
            winner=winner,
        )
        self.results.append(result)
        return result


# ──────────────────────────────────────────────────────────────────────────────
# 6. Main — Runnable Demo
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 60)
    print("  Enterprise Prompt Management — Demo")
    print("=" * 60)

    # --- Setup ---
    registry = PromptRegistry()
    llm = SimulatedLLM(model="simulated-gpt-4", base_latency=180.0)
    evaluator = PromptEvaluator(llm, num_trials=3)
    ab_engine = ABTestingEngine(registry, evaluator)

    # --- Step 1: Register prompts ---
    print("\n[1] Registering prompt templates...")

    system_prompt = PromptTemplate(
        template_id="summarizer-v1",
        name="Document Summarizer",
        role=PromptRole.SYSTEM,
        template=textwrap.dedent("""\
            You are an expert document summarizer. Your task is to:
            - Read the following {document_type} carefully
            - Produce a {style} summary of no more than {max_words} words
            - Focus on key facts and actionable insights
            - Ignore minor details and redundant information

            Document:
            {document_text}
        """).strip(),
        description="System prompt for document summarization",
        tags=["summarization", "system"],
    )

    user_prompt = PromptTemplate(
        template_id="qa-assistant-v1",
        name="Q&A Assistant",
        role=PromptRole.USER,
        template=textwrap.dedent("""\
            Context:
            {context}

            Question:
            {question}

            Please answer concisely based on the context above. If the context
            does not contain enough information, say so clearly.
        """).strip(),
        description="User prompt for question answering",
        tags=["qa", "user"],
    )

    v1_sys = registry.register(system_prompt)
    v1_user = registry.register(user_prompt)

    print(f"  Registered '{system_prompt.name}' (v{v1_sys.version_number}, id={v1_sys.version_id})")
    print(f"  Registered '{user_prompt.name}' (v{v1_user.version_number}, id={v1_user.version_id})")

    # --- Step 2: Create a new version ---
    print("\n[2] Creating version 2 of 'summarizer-v1' (few-shot variant)...")

    v2_template = PromptTemplate(
        template_id="summarizer-v1",
        name="Document Summarizer (few-shot)",
        role=PromptRole.SYSTEM,
        template=textwrap.dedent("""\
            You are an expert document summarizer.

            Example 1:
            Document: "Q3 revenue grew 12% to $2.1B driven by cloud services."
            Summary: "Q3 cloud-driven revenue up 12% to $2.1B."

            Example 2:
            Document: "The board approved a $500M buyback and a 15% dividend increase."
            Summary: "Board approved $500M buyback; dividend up 15%."

            Now summarize the following {document_type} in {style} style,
            max {max_words} words:

            {document_text}
        """).strip(),
        description="Few-shot variant with examples",
        tags=["summarization", "system", "few-shot"],
    )

    v2_sys = registry.create_version(
        "summarizer-v1",
        v2_template,
        change_log="Added few-shot examples for improved summarization quality",
    )
    print(f"  Created v{v2_sys.version_number} (id={v2_sys.version_id})")

    # --- Step 3: List templates & versions ---
    print("\n[3] Registry contents:")
    for t in registry.list_templates():
        versions = registry.get_versions(t.template_id)
        print(f"  - {t.name} ({t.template_id}): {len(versions)} version(s)")
        for v in versions:
            print(f"      v{v.version_number}: {v.version_id}  [{v.change_log}]")

    # --- Step 4: Render a prompt ---
    print("\n[4] Rendering prompt template...")
    rendered = system_prompt.render(
        document_type="financial report",
        style="concise",
        max_words=100,
        document_text="This is a sample financial document with many details.",
    )
    print(f"  Rendered prompt ({len(rendered.split())} words):")
    for line in rendered.split("\n"):
        print(f"    | {line}")

    # --- Step 5: Simulated LLM calls ---
    print("\n[5] Simulating LLM calls...")
    resp1 = llm.generate(rendered)
    print(f"  Call 1: {resp1.latency_ms:.0f} ms, {resp1.token_count} tokens")
    print(f"    {resp1.content.split(chr(10))[0]}")

    resp2 = llm.generate(rendered, temperature=0.3)
    print(f"  Call 2: {resp2.latency_ms:.0f} ms, {resp2.token_count} tokens")
    print(f"    {resp2.content.split(chr(10))[0]}")

    # --- Step 6: Evaluation ---
    print("\n[6] Evaluating prompt versions...")

    render_args = dict(
        document_type="technical report",
        style="bullet-point",
        max_words=80,
        document_text="A long technical document with lots of data.",
    )

    v1_text = v1_sys.template.render(**render_args)
    v2_text = v2_sys.template.render(**render_args)

    print("  Version 1 (base):")
    eval_v1 = evaluator.evaluate(v1_text, "summarizer-v1", v1_sys.version_number)
    print(evaluator.summary(eval_v1))

    print("  Version 2 (few-shot):")
    eval_v2 = evaluator.evaluate(v2_text, "summarizer-v1", v2_sys.version_number)
    print(evaluator.summary(eval_v2))

    # --- Step 7: A/B Test ---
    print("\n[7] Running A/B test...")
    ab_config = ABTestConfig(
        name="Summarizer v1 vs v2",
        prompt_id="summarizer-v1",
        variant_a_version=1,
        variant_b_version=2,
        sample_size=30,
    )
    ab_result = ab_engine.run_test(ab_config, render_args)
    print(ab_result.report())

    # --- Step 8: Summary ---
    print("\n[8] Evaluation history summary:")
    print(f"  Total evaluations run: {len(evaluator.history)}")
    for i, ev in enumerate(evaluator.history, 1):
        print(f"  {i}. {ev.prompt_id} v{ev.version_number}: "
              f"quality={ev.quality_score:.2%}, latency={ev.latency_ms:.0f}ms, "
              f"cost=${ev.cost_estimate:.6f}")

    print("\n" + "=" * 60)
    print("  Demo complete.")
    print("=" * 60)


if __name__ == "__main__":
    main()
