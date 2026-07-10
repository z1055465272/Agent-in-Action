#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
反射模式 (Reflection Pattern) - 自我检查与修正实现

本示例演示了 Agent 如何通过自我检查和修正来提高输出质量。

核心流程：
  1. Agent 生成初始输出
  2. 自我检查（质量评估）：分析输出中存在的问题
  3. 如果发现问题，根据严重程度进行修正：
     - 小问题：局部修正
     - 大问题：重新生成
  4. 重复检查-修正循环，直到达到质量要求或最大重试次数
  5. 返回最终结果（附质量说明）

运行方式：
  PYTHONIOENCODING=utf-8 python 04-reflection.py
"""

import time
import json
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 数据模型
# ============================================================

@dataclass
class Issue:
    """发现的问题"""
    severity: str  # "critical" / "major" / "minor"
    category: str  # "factual" / "clarity" / "completeness" / "style"
    description: str
    suggestion: str


@dataclass
class CheckResult:
    """检查结果"""
    passed: bool
    issues: list = field(default_factory=list)
    score: float = 1.0  # 0.0 ~ 1.0


# ============================================================
# 模拟 Agent（生成器）
# ============================================================

class ContentGenerator:
    """模拟内容生成器 - 根据任务生成内容"""

    def __init__(self):
        self.generation_count = 0

    def generate(self, task: str, previous_attempt: Optional[str] = None, issues: Optional[list] = None) -> str:
        """模拟生成内容，首次带瑕疵，修正后提升质量"""
        self.generation_count += 1
        attempt = self.generation_count
        time.sleep(0.3)
        print(f"\n    [生成器] 第 {attempt} 次生成 (任务: {task[:30]}...)")
        if previous_attempt and issues:
            return self._generate_with_correction(task, previous_attempt, issues)
        return self._generate_initial(task)

    def _generate_initial(self, task: str) -> str:
        """首次生成 - 模拟带瑕疵的输出"""
        if "报告" in task or "总结" in task:
            return ("关于人工智能发展现状的报告\n==========================\n\n"
                    "一、发展概况\n人工智能技术在2026年发展迅速。大语言模型、计算机视觉和自然语言处理等领域取得了显著进展。\n\n"
                    "二、关键数据\n- 2026年全球AI市场规模预计达到5000亿美元\n- 中国AI企业数量超过3000家\n- 全球AI相关专利数量每年增长约20%\n\n"
                    "三、发展趋势\nAI技术正在向更智能、更高效的方向发展。多模态模型、具身智能等新兴方向受到广泛关注。\n\n"
                    "四、结论\n人工智能将继续改变我们的世界。")
        elif "翻译" in task:
            return ("原文翻译结果：\nArtificial Intelligence is transforming the world.\n\n"
                    "翻译：人工智能正在改变世界。\n\n说明：这是一个简单的翻译示例。")
        else:
            return (f"关于「{task}」的分析：\n\n这是一个值得深入探讨的话题。从多个角度来看，"
                    f"这个问题涉及技术、经济、社会等多个层面。\n\n首先，从技术角度看...（内容待完善）\n"
                    f"其次，从经济角度看...（内容待完善）\n最后，从社会角度看...（内容待完善）\n\n综上所述，这是一个复杂的问题。")

    def _generate_with_correction(self, task: str, previous: str, issues: list) -> str:
        """基于问题列表进行修正生成"""
        if "报告" in task or "总结" in task:
            return ("关于人工智能发展现状的报告（修正版）\n==========================\n\n"
                    "一、发展概况\n人工智能技术在2026年继续保持快速发展态势。大语言模型、计算机视觉和自然语言处理等领域取得了多项突破性进展。\n\n"
                    "二、关键数据\n- 2026年全球AI市场规模预计突破8000亿美元（同比增长约35%）\n"
                    "- 中国AI核心产业规模超过5000亿元人民币\n- 全球AI相关专利申请量年均增长率保持在25%以上\n\n"
                    "三、发展趋势与挑战\nAI技术正在向多模态融合、具身智能等前沿方向演进。同时AI安全性、伦理治理等议题也成为业界关注的焦点。\n\n"
                    "四、结论\n人工智能正处于从技术突破向产业深度融合的关键转型期。把握AI发展机遇，应对相关挑战，将决定未来十年的竞争格局。")
        else:
            return (f"关于「{task}」的分析（修正版）：\n\n这是一个值得深入探讨的话题。从多个维度来看，"
                    f"该问题涉及技术可行性、经济效益和社会影响三个核心层面。\n\n1. 技术维度\n"
                    f"当前技术水平已能够支撑该领域的基本应用需求。\n\n2. 经济维度\n"
                    f"初步估算，该领域的市场规模在2026年达到数百亿元级别。\n\n3. 社会维度\n"
                    f"该技术的发展将带来显著的社会效益，包括提升效率、降低成本等。\n\n"
                    f"综上所述，这是一个具有重要研究价值和实践意义的话题。")


# ============================================================
# 检查器（质量评估）
# ============================================================

class QualityChecker:
    """质量检查器 - 模拟对生成内容进行质量评估"""

    def check(self, content: str, task: str) -> CheckResult:
        """检查内容质量，模拟发现各种问题"""
        print(f"\n    [检查器] 正在评估内容质量...")
        time.sleep(0.3)
        issues = []
        if "...（内容待完善）" in content or "待完善" in content:
            issues.append(Issue(severity="critical", category="completeness", description="内容不完整，存在待完善标记", suggestion="补充完整各个维度的详细分析"))
        if "改变我们的世界" in content and len(content) < 500:
            issues.append(Issue(severity="minor", category="clarity", description="结论较为笼统，缺乏深度", suggestion="补充具体的趋势展望和关键结论"))
        if "5000亿美元" in content and "8000亿美元" not in content:
            issues.append(Issue(severity="major", category="factual", description="市场规模数据可能不准确", suggestion="更新为最新的市场研究数据"))
        if len(content) < 200:
            issues.append(Issue(severity="critical", category="completeness", description="内容过短，未充分展开论述", suggestion="增加详细的分析和论述内容"))
        if "这是一个简单的翻译示例" in content:
            issues.append(Issue(severity="minor", category="style", description="包含不必要的说明性文字", suggestion="移除冗余说明，保持翻译结果简洁"))
        score = max(0.0, 1.0 - sum(0.3 if i.severity == "critical" else 0.2 if i.severity == "major" else 0.1 for i in issues))
        result = CheckResult(passed=len(issues) == 0, issues=issues, score=score)
        if result.passed:
            print(f"    [检查器] 检查通过！质量评分: {score:.2f}")
        else:
            print(f"    [检查器] 发现 {len(issues)} 个问题 (评分: {score:.2f}):")
            for issue in issues:
                print(f"      [{issue.severity.upper()}] {issue.category}: {issue.description}")
        return result


# ============================================================
# 反射型 Agent
# ============================================================

class ReflectiveAgent:
    """反射型 Agent - 具备自我检查和修正能力：生成 -> 检查 -> 修正 -> 循环"""

    def __init__(self, max_retries: int = 3):
        self.generator = ContentGenerator()
        self.checker = QualityChecker()
        self.max_retries = max_retries

    def execute(self, task: str) -> dict:
        """执行带自我反思的任务，生成 -> 检查 -> 修正 -> 直到通过或达到上限"""
        print(f"\n{'='*60}\n任务: {task}\n{'='*60}")
        history = []
        current_content = None
        current_issues = []
        for attempt in range(1, self.max_retries + 1):
            print(f"\n--- 第 {attempt} 次尝试 ---")
            current_content = self.generator.generate(task=task, previous_attempt=current_content, issues=current_issues if attempt > 1 else None)
            check_result = self.checker.check(current_content, task)
            history.append({"attempt": attempt, "content": current_content, "check_result": {"passed": check_result.passed, "score": check_result.score, "issues_count": len(check_result.issues)}})
            if check_result.passed:
                print(f"\n  [Agent] 检查通过，无需进一步修正")
                break
            current_issues = check_result.issues
            print(f"\n  [Agent] 需要修正，准备第 {attempt + 1} 次生成...")
        else:
            print(f"\n  [Agent] 已达到最大重试次数 ({self.max_retries})，返回当前最佳结果")
        print(f"\n{'='*60}\n最终结果:\n{current_content}\n{'='*60}")
        print(f"\n--- 反思总结 ---")
        print(f"总尝试次数: {len(history)}")
        final_check = history[-1]["check_result"]
        print(f"最终质量评分: {final_check['score']:.2f}")
        print(f"最终检查结果: {'通过' if final_check['passed'] else '未完全通过'}")
        for h in history:
            status = "通过" if h["check_result"]["passed"] else f"发现{h['check_result']['issues_count']}个问题"
            print(f"  第{h['attempt']}次: 评分={h['check_result']['score']:.2f}, {status}")
        return {"task": task, "final_content": current_content, "history": history, "attempts": len(history)}


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：运行示例，展示反射模式"""
    print("=" * 60)
    print("  反射模式 - 自我检查与修正演示")
    print("=" * 60)
    agent = ReflectiveAgent(max_retries=3)
    print("\n\n>>> 示例 1: 报告生成")
    agent.execute("写一份关于2026年人工智能发展现状的总结报告")
    print("\n\n>>> 示例 2: 通用分析")
    agent.execute("分析人工智能技术对就业市场的影响")
    print("\n\n所有示例运行完成。")


if __name__ == "__main__":
    main()
