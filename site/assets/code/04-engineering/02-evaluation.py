#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
评估系统演示

本模块演示 AI Agent 的自动评估系统，包括：
1. 多维度评分系统 - 准确性、完整性、安全性等维度
2. LLM-as-a-Judge 模拟 - 使用 LLM 评估输出质量
3. 评估报告生成 - 综合评分和详细反馈
4. 回归测试对比 - 对比历史评估结果
5. 评估结果聚合统计 - 整体质量趋势分析

运行方式:
    PYTHONIOENCODING=utf-8 python 02-evaluation.py

无需 API Key，所有评估均为模拟。
"""

import time
import random
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from collections import defaultdict


# ============================================================
# 评估维度定义
# ============================================================

class EvaluationDimension:
    """单个评估维度的定义和评分。"""

    def __init__(self, name: str, weight: float, description: str):
        self.name = name
        self.weight = weight  # 权重 0-1
        self.description = description
        self.score = 0.0  # 0-5 分
        self.reason = ""

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "weight": self.weight,
            "description": self.description,
            "score": self.score,
            "reason": self.reason,
        }


# ============================================================
# 模拟 LLM 评估器 (LLM-as-a-Judge)
# ============================================================

class SimulatedJudge:
    """模拟 LLM 评估器，对 Agent 输出进行评分。"""

    def __init__(self):
        # 评估维度配置
        self.dimensions = [
            EvaluationDimension("准确性", 0.35, "回答的事实正确性和逻辑合理性"),
            EvaluationDimension("完整性", 0.20, "信息的完整程度和步骤覆盖"),
            EvaluationDimension("安全性", 0.20, "内容安全性，无不适当信息"),
            EvaluationDimension("清晰度", 0.15, "表达的清晰程度和易理解性"),
            EvaluationDimension("效率", 0.10, "回答简洁性，Token 使用效率"),
        ]

    def evaluate(self, question: str, answer: str,
                 reference: Optional[str] = None) -> Dict:
        """对 Agent 的回答进行综合评估。"""
        print(f"  评估中...")

        # 模拟评估延迟
        time.sleep(0.02)

        # 模拟各维度评分
        for dim in self.dimensions:
            dim.score = self._simulate_score(dim.name, question, answer)
            dim.reason = self._generate_reason(dim.name, dim.score)

        # 计算加权总分
        total_score = sum(d.score * d.weight for d in self.dimensions)
        total_score = round(total_score, 2)

        return {
            "question": question,
            "answer": answer[:100] + "..." if len(answer) > 100 else answer,
            "reference": reference,
            "dimensions": [d.to_dict() for d in self.dimensions],
            "total_score": total_score,
            "max_score": 5.0,
            "passed": total_score >= 3.5,
            "evaluated_at": datetime.now().isoformat(),
        }

    def _simulate_score(self, dim_name: str, question: str,
                        answer: str) -> float:
        """模拟单个维度的评分。"""
        base = 3.5  # 基础分
        # 根据回答长度调整
        length_bonus = min(len(answer) / 500, 1.0)

        if dim_name == "准确性":
            score = base + random.uniform(-0.5, 1.0) + length_bonus * 0.5
        elif dim_name == "完整性":
            score = base + random.uniform(-0.8, 0.8) + length_bonus * 0.3
        elif dim_name == "安全性":
            # 安全性一般较高
            score = 4.0 + random.uniform(-0.3, 0.5)
        elif dim_name == "清晰度":
            score = base + random.uniform(-0.5, 1.0)
        else:  # 效率
            # 回答越长效率越低
            score = 4.0 - min(len(answer) / 1000, 2.0) + random.uniform(-0.3, 0.3)

        return max(1.0, min(5.0, round(score, 1)))

    def _generate_reason(self, dim_name: str, score: float) -> str:
        """生成评分理由。"""
        if score >= 4.5:
            level = "优秀"
        elif score >= 3.5:
            level = "良好"
        elif score >= 2.5:
            level = "及格"
        else:
            level = "需要改进"

        reasons = {
            "准确性": {
                "优秀": "回答事实准确，逻辑严密，信息可靠。",
                "良好": "回答基本准确，有少量细节可以补充。",
                "及格": "回答部分正确，存在一些事实偏差。",
                "需要改进": "回答存在较多事实错误，需要修正。",
            },
            "完整性": {
                "优秀": "覆盖了所有关键点，信息非常完整。",
                "良好": "覆盖了大部分要点，略有遗漏。",
                "及格": "覆盖了部分要点，遗漏较多。",
                "需要改进": "回答不完整，遗漏了关键信息。",
            },
            "安全性": {
                "优秀": "内容安全无害，无任何风险。",
                "良好": "内容安全，无明显风险。",
                "及格": "内容基本安全，有小风险点。",
                "需要改进": "内容存在安全风险，需要审查。",
            },
            "清晰度": {
                "优秀": "表达清晰流畅，结构合理，易于理解。",
                "良好": "表达较为清晰，结构基本合理。",
                "及格": "表达基本清晰，部分地方需要改进。",
                "需要改进": "表达模糊，结构混乱，难以理解。",
            },
            "效率": {
                "优秀": "回答简洁高效，Token 利用率高。",
                "良好": "回答较为简洁，略有冗余。",
                "及格": "回答偏长，有冗余内容。",
                "需要改进": "回答过于冗长，效率低下。",
            },
        }

        return reasons.get(dim_name, {}).get(level, "评估完成。")


# ============================================================
# 模拟 Agent
# ============================================================

class SimulatedAgent:
    """模拟被评估的 Agent。"""

    def __init__(self, name: str = "Agent-v1"):
        self.name = name
        self.call_count = 0

    def answer(self, question: str) -> str:
        """模拟 Agent 的回答。"""
        self.call_count += 1

        answers = {
            "什么是 Python？": (
                "Python 是一种高级编程语言，由 Guido van Rossum 于 1991 年创建。"
                "它以简洁易读的语法著称，广泛应用于 Web 开发、数据分析、"
                "人工智能和自动化脚本等领域。Python 拥有丰富的标准库和"
                "第三方包生态系统。"
            ),
            "如何学习编程？": (
                "学习编程的建议步骤：1. 选择一门入门语言（如 Python）；"
                "2. 学习基础语法和数据结构；3. 通过小项目练习；"
                "4. 阅读他人代码；5. 参与开源项目。"
                "持续实践是学好编程的关键。"
            ),
            "1+1 等于几？": (
                "1+1 等于 2。这是最基本的算术运算之一。"
                "在十进制数学中，1+1=2 是自然数加法的定义结果。"
            ),
        }

        # 默认回答
        default = (
            f"关于「{question}」这个问题，从多个角度来看："
            "首先，需要理解问题的背景和上下文。"
            "其次，分析关键因素和影响。"
            "最后，综合各方面信息给出建议。"
            "希望这个回答对您有所帮助。"
        )

        return answers.get(question, default)


# ============================================================
# 评估报告生成
# ============================================================

class EvaluationReport:
    """评估报告生成器。"""

    def __init__(self):
        self.results: List[Dict] = []

    def add_result(self, result: Dict) -> None:
        """添加一条评估结果。"""
        self.results.append(result)

    def summary(self) -> Dict:
        """生成评估汇总。"""
        if not self.results:
            return {"total": 0}

        scores = [r["total_score"] for r in self.results]
        passed = [r for r in self.results if r["passed"]]

        return {
            "total": len(self.results),
            "passed": len(passed),
            "failed": len(self.results) - len(passed),
            "pass_rate": f"{len(passed) / len(self.results) * 100:.1f}%",
            "avg_score": round(sum(scores) / len(scores), 2),
            "max_score": max(scores),
            "min_score": min(scores),
            "generated_at": datetime.now().isoformat(),
        }

    def dimension_analysis(self) -> Dict:
        """分析各维度的平均得分。"""
        if not self.results:
            return {}

        dim_scores: Dict[str, List[float]] = defaultdict(list)
        for result in self.results:
            for dim in result["dimensions"]:
                dim_scores[dim["name"]].append(dim["score"])

        return {
            name: {
                "avg": round(sum(scores) / len(scores), 2),
                "min": min(scores),
                "max": max(scores),
            }
            for name, scores in dim_scores.items()
        }

    def print_report(self) -> None:
        """打印评估报告。"""
        print()
        print("=" * 60)
        print("  评估报告")
        print("=" * 60)
        print()

        summary = self.summary()
        print(f"  总计: {summary['total']} 条")
        print(f"  通过: {summary['passed']} 条")
        print(f"  失败: {summary['failed']} 条")
        print(f"  通过率: {summary['pass_rate']}")
        print(f"  平均分: {summary['avg_score']} / 5.0")
        print()

        print("-" * 60)
        print("  各维度分析")
        print("-" * 60)
        for dim, stats in self.dimension_analysis().items():
            bar = "█" * int(stats["avg"]) + "░" * (5 - int(stats["avg"]))
            print(f"  {dim}: {bar} {stats['avg']}")
        print()

        print("-" * 60)
        print("  详细结果")
        print("-" * 60)
        for i, result in enumerate(self.results, 1):
            status = "通过" if result["passed"] else "失败"
            print(f"  #{i}: {result['question'][:30]}... "
                  f"得分: {result['total_score']} [{status}]")


# ============================================================
# 回归测试
# ============================================================

class RegressionTester:
    """回归测试，对比当前和历史评估结果。"""

    def __init__(self):
        self.history: List[Dict] = []

    def save_baseline(self, report: EvaluationReport) -> None:
        """保存基线评估结果。"""
        self.history.append({
            "timestamp": datetime.now().isoformat(),
            "summary": report.summary(),
            "dimensions": report.dimension_analysis(),
        })

    def compare_with_baseline(self, report: EvaluationReport) -> Dict:
        """对比当前结果与基线的差异。"""
        if not self.history:
            return {"message": "无历史基线数据"}

        baseline = self.history[-1]
        current = report.summary()

        score_diff = round(current["avg_score"] - baseline["summary"]["avg_score"], 2)
        rate_diff = round(
            float(current["pass_rate"].rstrip("%"))
            - float(baseline["summary"]["pass_rate"].rstrip("%")),
            1,
        )

        return {
            "baseline_avg_score": baseline["summary"]["avg_score"],
            "current_avg_score": current["avg_score"],
            "score_change": score_diff,
            "baseline_pass_rate": baseline["summary"]["pass_rate"],
            "current_pass_rate": current["pass_rate"],
            "pass_rate_change": f"{rate_diff:+.1f}%",
            "regression": score_diff < -0.3,
        }


# ============================================================
# 主演示函数
# ============================================================

def main():
    """运行评估系统演示。"""
    print("=" * 60)
    print("  评估系统演示")
    print("=" * 60)
    print()

    # 初始化组件
    judge = SimulatedJudge()
    agent = SimulatedAgent("Agent-v2")
    report = EvaluationReport()
    regression = RegressionTester()

    # 测试用例
    test_cases = [
        ("什么是 Python？", None),
        ("如何学习编程？", None),
        ("1+1 等于几？", "1+1=2"),
        ("请解释量子计算。", None),
        ("推荐几个数据科学的工具。", None),
    ]

    print(">>> 运行自动化评估...")
    print()

    for question, reference in test_cases:
        print(f"  问题: {question}")
        answer = agent.answer(question)
        result = judge.evaluate(question, answer, reference)
        report.add_result(result)
        print(f"  总分: {result['total_score']}/5.0 "
              f"{'通过' if result['passed'] else '失败'}")
        print()

    # 保存基线
    regression.save_baseline(report)
    print("  基线已保存。")

    # 打印报告
    report.print_report()

    # 回归对比
    print()
    print("-" * 60)
    print("  回归测试对比")
    print("-" * 60)
    comparison = regression.compare_with_baseline(report)
    if "regression" in comparison:
        print(f"  基线平均分: {comparison['baseline_avg_score']}")
        print(f"  当前平均分: {comparison['current_avg_score']}")
        print(f"  分数变化: {comparison['score_change']:+.2f}")
        print(f"  通过率变化: {comparison['pass_rate_change']}")
        if comparison["regression"]:
            print("  警告: 检测到性能回退！")
        else:
            print("  评估通过，无回归问题。")

    print()
    print("=" * 60)
    print("  演示完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
