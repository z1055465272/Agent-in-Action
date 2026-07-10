"""
fewshot-cot.py
========================================================
Few-Shot & Chain-of-Thought (CoT) Prompting — 对比演示

本脚本模拟 LLM 调用，通过三个实验展示：
  1. Few-shot 学习 —— 提供示例引导模型输出格式与推理模式
  2. Chain-of-Thought —— 让模型逐步推理再给出答案
  3. Direct vs CoT 对比 —— 同一问题上两种策略的准确率差异

完全自包含，无需 API Key，直接 python 运行即可。
"""

from __future__ import annotations

import re
import json
import random
from typing import Any

random.seed(42)

# ============================================================================
#  一、模拟 LLM 引擎
# ============================================================================

class SimulatedLLM:
    """一个基于规则 + 小概率随机性的模拟语言模型。

    主要能力：
    - 算术推理（加 / 减 / 乘 / 除）
    - 情感分类
    - 多步逻辑推理
    - 字符串反转（规则）
    """

    def __init__(self, model_name: str = "sim-gpt-4o-mini") -> None:
        self.model_name = model_name
        self.call_count = 0

    def _arithmetic(self, expr: str) -> int | float | None:
        """安全计算四则运算表达式（仅整数与简单除法）。"""
        # 仅允许安全字符
        cleaned = re.sub(r"[^0-9+\-*/(). ]", "", expr.strip())
        if not cleaned:
            return None
        try:
            # 使用 eval 但仅限字面量运算 —— 模拟环境中可以接受
            result = eval(cleaned, {"__builtins__": {}}, {})  # noqa: S307
            if isinstance(result, (int, float)):
                return result
        except Exception:
            return None
        return None

    def _reverse_string(self, s: str) -> str:
        return s[::-1]

    def _sentiment(self, text: str) -> str:
        """简单基于关键词的情感分析。"""
        positive = {"good", "great", "excellent", "happy", "love", "wonderful", "amazing", "fantastic"}
        negative = {"bad", "terrible", "awful", "sad", "hate", "horrible", "poor", "disgusting"}
        words = set(text.lower().split())
        pos_score = len(words & positive)
        neg_score = len(words & negative)
        if pos_score > neg_score:
            return "positive"
        elif neg_score > pos_score:
            return "negative"
        return "neutral"

    def generate(self, prompt: str, do_cot: bool = False) -> str:
        """模拟 LLM 生成。

        Parameters
        ----------
        prompt : str
            输入 prompt。
        do_cot : bool
            是否要求"逐步推理"模式。

        Returns
        -------
        str
            模型输出文本。
        """
        self.call_count += 1

        # ---------- 判断 prompt 类型 ----------
        # 1. 情感分类
        if "sentiment" in prompt.lower() or "情感" in prompt:
            # 从 prompt 中提取待分类文本
            match = re.search(r"(?:text|文本|sentence|句子)[：:]?\s*[\"']?(.+?)[\"']?\s*$", prompt, re.MULTILINE)
            if not match:
                # 尝试取最后一行
                lines = [l.strip() for l in prompt.strip().split("\n") if l.strip()]
                text = lines[-1] if lines else ""
            else:
                text = match.group(1)

            sentiment = self._sentiment(text)

            if do_cot:
                # CoT 输出：先推理再结论
                keywords = [w for w in text.lower().split() if w in {"good", "bad", "great", "terrible", "happy", "sad", "love", "hate", "wonderful", "awful", "amazing", "horrible", "fantastic", "poor"}]
                return (
                    f"Let's analyze step by step.\n"
                    f"1. Sentence: \"{text}\"\n"
                    f"2. Keywords found: {keywords}\n"
                    f"3. Positive words count: {sum(1 for w in keywords if w in {'good', 'great', 'excellent', 'happy', 'love', 'wonderful', 'amazing', 'fantastic'})}\n"
                    f"4. Negative words count: {sum(1 for w in keywords if w in {'bad', 'terrible', 'awful', 'sad', 'hate', 'horrible', 'poor', 'disgusting'})}\n"
                    f"5. Conclusion: The sentiment is **{sentiment}**."
                )
            return sentiment

        # 2. 算术题
        if "=" in prompt and re.search(r"\d+\s*[+\-*/]", prompt):
            expr_match = re.search(r"(\d+[\s]*[+\-*/][\s]*\d+(?:[\s]*[+\-*/][\s]*\d+)*)", prompt)
            if expr_match:
                expr = expr_match.group(1)
                result = self._arithmetic(expr)
                if result is not None:
                    if do_cot:
                        parts = re.split(r"([+\-*/])", expr.replace(" ", ""))
                        steps = []
                        if len(parts) >= 3:
                            steps.append(f"Step 1: Start with {parts[0]}")
                            for i in range(1, len(parts) - 1, 2):
                                op = parts[i]
                                num = parts[i + 1]
                                partial = self._arithmetic("".join(parts[: i + 2]))
                                steps.append(f"Step {i//2 + 2}: {op} {num} -> intermediate = {partial}")
                        steps.append(f"Final: Result = {result}")
                        return "\n".join(steps)
                    return str(result)

        # 3. 字符串反转
        if "reverse" in prompt.lower() or "反转" in prompt:
            match = re.search(r"[\"'](.+?)[\"']", prompt)
            if match:
                s = match.group(1)
                reversed_s = self._reverse_string(s)
                if do_cot:
                    return (
                        f"Step-by-step:\n"
                        f"  Original: \"{s}\"\n"
                        f"  Characters: {list(s)}\n"
                        f"  Reversed order: {list(reversed(s))}\n"
                        f"  Result: \"{reversed_s}\""
                    )
                return reversed_s

        # 4. 逻辑推理 (默认 fallback)
        if do_cot:
            return (
                f"Let's reason step by step.\n"
                f"1. Understanding the question.\n"
                f"2. Gathering relevant facts.\n"
                f"3. Drawing conclusions.\n"
                f"Answer: (simulated reasoning result)"
            )
        return "(simulated direct answer)"


# ============================================================================
#  二、Few-shot 学习实验
# ============================================================================

def experiment_fewshot() -> None:
    """实验1：Few-shot 示例对输出格式的引导。"""
    print("=" * 72)
    print("  实验1：Few-shot Prompting — 用示例引导输出格式")
    print("=" * 72)

    llm = SimulatedLLM()

    # ---- 零样本 (zero-shot) ----
    zero_shot_prompt = """Classify the sentiment of this text: "This product is absolutely terrible and I hate it."
Output only the label."""
    print("\n[Zero-shot Prompt]")
    print(zero_shot_prompt)
    print("\n[Zero-shot Output]")
    print(llm.generate(zero_shot_prompt, do_cot=False))

    # ---- 少样本 (few-shot) ----
    few_shot_prompt = """Here are examples of sentiment classification:
Text: "I love this movie, it's amazing!" -> positive
Text: "The service was poor and disappointing." -> negative
Text: "The weather is okay, nothing special." -> neutral

Now classify this text:
Text: "This product is absolutely terrible and I hate it."
Output only the label."""
    print("\n" + "-" * 60)
    print("[Few-shot Prompt]")
    print(few_shot_prompt)
    print("\n[Few-shot Output]")
    print(llm.generate(few_shot_prompt, do_cot=False))


# ============================================================================
#  三、Chain-of-Thought 实验
# ============================================================================

def experiment_cot() -> None:
    """实验2：Chain-of-Thought 逐步推理。"""
    print("\n" + "=" * 72)
    print("  实验2：Chain-of-Thought Prompting — 逐步推理")
    print("=" * 72)

    llm = SimulatedLLM()

    questions = [
        ("情感分析", """Analyze the sentiment of this text: "I had a wonderful day at the park, but then I lost my wallet."
Let's think step by step."""),
        ("算术题", """Calculate: 15 + 27 - 8 = ?
Let's think step by step."""),
        ("字符串反转", """Reverse the string "hello world".
Let's think step by step."""),
    ]

    for title, prompt in questions:
        print(f"\n--- {title} ---")
        print("[CoT Prompt]")
        print(prompt)
        print("\n[CoT Output]")
        print(llm.generate(prompt, do_cot=True))
        print()


# ============================================================================
#  四、Direct vs CoT 对比实验
# ============================================================================

def experiment_comparison() -> None:
    """实验3：Direct 与 CoT 在同一批问题上的准确率对比。"""
    print("=" * 72)
    print("  实验3：Direct vs CoT — 准确率对比")
    print("=" * 72)

    llm = SimulatedLLM()

    test_cases: list[dict[str, Any]] = [
        {"question": 'Sentiment: "This is a great and wonderful day!"', "answer": "positive", "type": "sentiment"},
        {"question": 'Sentiment: "I hate this terrible awful thing."', "answer": "negative", "type": "sentiment"},
        {"question": "Calculate: 12 + 34 = ?", "answer": "46", "type": "math"},
        {"question": "Calculate: 100 - 37 = ?", "answer": "63", "type": "math"},
        {"question": "Calculate: 8 * 6 = ?", "answer": "48", "type": "math"},
        {"question": 'Reverse "abcde".', "answer": "edcba", "type": "reverse"},
        {"question": 'Reverse "hello".', "answer": "olleh", "type": "reverse"},
    ]

    def extract_answer(response: str, qtype: str) -> str:
        """从模型输出中提取最终答案。"""
        if qtype == "sentiment":
            m = re.search(r"(positive|negative|neutral)", response.lower())
            return m.group(1) if m else response.strip().lower()
        if qtype == "math":
            nums = re.findall(r"\d+", response)
            return nums[-1] if nums else response.strip()
        if qtype == "reverse":
            # CoT 输出中有 Result: "..."
            m = re.search(r'Result:\s*"([^"]+)"', response)
            if m:
                return m.group(1)
            # 直接输出就是反转结果
            return response.strip()
        return response.strip()

    # ---- 收集结果 ----
    rows: list[dict[str, Any]] = []

    for case in test_cases:
        q = case["question"]
        qtype = case["type"]
        correct = case["answer"]

        # Direct
        direct_prompt = f"{q}\nOutput only the answer."
        direct_resp = llm.generate(direct_prompt, do_cot=False)
        direct_ans = extract_answer(direct_resp, qtype)
        direct_ok = direct_ans == correct.lower()

        # CoT
        cot_prompt = f"{q}\nLet's think step by step."
        cot_resp = llm.generate(cot_prompt, do_cot=True)
        cot_ans = extract_answer(cot_resp, qtype)
        cot_ok = cot_ans == correct.lower()

        rows.append({
            "question": q,
            "direct": direct_ans,
            "direct_ok": direct_ok,
            "cot": cot_ans,
            "cot_ok": cot_ok,
        })

    # ---- 打印表格 ----
    header = f"{'Question':<40} {'Direct':<18} {'CoT':<18} {'DirectOK':<8} {'CoTOK':<8}"
    print("\n" + header)
    print("-" * len(header))
    for r in rows:
        q_short = r["question"] if len(r["question"]) <= 38 else r["question"][:35] + "..."
        print(f"{q_short:<40} {r['direct']:<18} {r['cot']:<18} {str(r['direct_ok']):<8} {str(r['cot_ok']):<8}")

    # ---- 汇总 ----
    direct_acc = sum(1 for r in rows if r["direct_ok"]) / len(rows) * 100
    cot_acc = sum(1 for r in rows if r["cot_ok"]) / len(rows) * 100

    print()
    print(f"Direct Accuracy: {direct_acc:.1f}%")
    print(f"CoT    Accuracy: {cot_acc:.1f}%")
    print(f"Improvement:     {cot_acc - direct_acc:+.1f}%")
    print(f"Total simulated LLM calls: {llm.call_count}")


# ============================================================================
#  五、主入口
# ============================================================================

def main() -> None:
    print("=" * 72)
    print("  Few-shot & Chain-of-Thought Prompting 演示")
    print("  (模拟 LLM, 无需 API Key)")
    print("=" * 72)

    experiment_fewshot()
    experiment_cot()
    experiment_comparison()

    print("\n" + "=" * 72)
    print("  演示完毕")
    print("=" * 72)


if __name__ == "__main__":
    main()
