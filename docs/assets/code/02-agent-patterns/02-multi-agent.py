#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多智能体模式 (Multi-Agent Pattern) - 主从协作实现

本示例演示了主从（Master-Slave）多智能体协作模式。
一个 Orchestrator（主调度器）负责：
  1. 分析用户请求，分解为多个子任务
  2. 将子任务分发给不同的 Worker Agent
  3. 收集各 Worker 的结果
  4. 综合所有结果，生成最终回答

运行方式：
  PYTHONIOENCODING=utf-8 python 02-multi-agent.py
"""

import time
import json
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# Worker Agent 定义
# ============================================================

@dataclass
class WorkerResult:
    """Worker 的执行结果"""
    worker_name: str
    task: str
    result: str
    status: str = "success"  # success / failed


class BaseWorker:
    """Worker Agent 基类"""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def execute(self, task: str) -> WorkerResult:
        """执行子任务（由子类实现）"""
        raise NotImplementedError


class SearchWorker(BaseWorker):
    """搜索 Worker - 负责信息检索"""

    def __init__(self):
        super().__init__(
            name="搜索专员",
            description="负责搜索互联网信息，查找各种数据和资料"
        )

    def execute(self, task: str) -> WorkerResult:
        """模拟搜索信息"""
        time.sleep(0.5)
        print(f"    [{self.name}] 正在搜索: {task}")
        knowledge_base = {
            "北京": "北京是中国的首都，位于华北地区，总面积约16410平方公里。2025年常住人口约2188.6万人。",
            "上海": "上海是中国的直辖市，位于华东地区，总面积约6340平方公里。2025年常住人口约2475.8万人。",
            "深圳": "深圳是广东省的副省级城市，位于华南地区，总面积约1997平方公里。2025年常住人口约1768万人。",
            "人工智能": "人工智能（AI）是计算机科学的一个分支，致力于创建能够模拟人类智能的系统。2026年，AI技术已在医疗、金融、教育等领域广泛应用。",
            "机器学习": "机器学习是AI的一个子领域，使系统能够从数据中学习和改进。常见算法包括决策树、神经网络、支持向量机等。",
        }
        for key, value in knowledge_base.items():
            if key in task:
                print(f"    [{self.name}] 找到相关结果")
                return WorkerResult(worker_name=self.name, task=task, result=value)
        return WorkerResult(worker_name=self.name, task=task, result=f"未找到与「{task}」直接相关的信息。")


class AnalysisWorker(BaseWorker):
    """分析 Worker - 负责数据分析和推理"""

    def __init__(self):
        super().__init__(
            name="分析专员",
            description="负责数据分析、比较和推理，得出有洞察的结论"
        )

    def execute(self, task: str) -> WorkerResult:
        """模拟数据分析"""
        time.sleep(0.4)
        print(f"    [{self.name}] 正在分析: {task}")
        if "比较" in task or "对比" in task:
            parts = task.replace("比较", "").replace("对比", "").strip()
            result = f"分析结果：对「{parts}」进行比较分析。建议从人口、面积、经济、文化等多个维度进行综合评估。"
            return WorkerResult(worker_name=self.name, task=task, result=result)
        return WorkerResult(
            worker_name=self.name, task=task,
            result=f"分析完成：对「{task}」的分析结果显示，该问题涉及多个维度，需要综合考虑。"
        )


class ReportWorker(BaseWorker):
    """报告 Worker - 负责生成最终报告和格式化输出"""

    def __init__(self):
        super().__init__(
            name="报告专员",
            description="负责整理信息，生成格式化的报告和最终回答"
        )

    def execute(self, task: str) -> WorkerResult:
        """模拟生成报告"""
        time.sleep(0.3)
        print(f"    [{self.name}] 正在生成报告: {task}")
        report = f"# 报告\n\n## 概述\n{task}\n\n## 详细内容\n根据收集到的信息和数据，整理如下：\n1. 关键数据点已汇总\n2. 分析结论已得出\n3. 建议已整理\n\n## 结论\n以上是基于现有信息的综合分析报告。"
        return WorkerResult(worker_name=self.name, task=task, result=report)


# ============================================================
# Orchestrator（主调度器）
# ============================================================

class Orchestrator:
    """编排器（主调度器）：分析请求、分解任务、分发执行、汇总结果"""

    def __init__(self):
        self.workers = {
            "search": SearchWorker(),
            "analysis": AnalysisWorker(),
            "report": ReportWorker(),
        }
        print("  [Orchestrator] 初始化完成，可用 Worker:")
        for name, worker in self.workers.items():
            print(f"    - {worker.name}: {worker.description}")

    def analyze_request(self, user_input: str) -> list:
        """分析用户请求，分解为子任务列表"""
        print(f"\n  [Orchestrator] 分析请求: {user_input}")
        tasks = []
        if "北京" in user_input and "上海" in user_input:
            tasks.append(("search", "北京的城市基本信息"))
            tasks.append(("search", "上海的城市基本信息"))
            tasks.append(("analysis", f"比较北京和上海：{user_input}"))
            tasks.append(("report", "北京与上海的对比报告"))
        elif "人工智能" in user_input or "AI" in user_input or "机器学习" in user_input:
            tasks.append(("search", "人工智能基础知识"))
            tasks.append(("analysis", "总结AI和机器学习的关键信息"))
            tasks.append(("report", "人工智能知识报告"))
        elif "比较" in user_input or "对比" in user_input:
            tasks.append(("search", user_input))
            tasks.append(("analysis", f"对比分析：{user_input}"))
            tasks.append(("report", f"对比报告：{user_input}"))
        else:
            tasks.append(("search", user_input))
            tasks.append(("report", f"信息报告：{user_input}"))
        print(f"  [Orchestrator] 任务分解完成，共 {len(tasks)} 个子任务:")
        for worker_name, task_desc in tasks:
            print(f"    -> [{worker_name}] {task_desc}")
        return tasks

    def execute_tasks(self, tasks: list) -> list:
        """分发并执行所有子任务"""
        results = []
        print(f"\n  [Orchestrator] 开始分发任务...")
        for worker_name, task_desc in tasks:
            worker = self.workers.get(worker_name)
            if not worker:
                results.append(WorkerResult(worker_name=worker_name, task=task_desc, result="错误：没有可用的 Worker", status="failed"))
                continue
            print(f"\n  [Orchestrator] 分发任务给 {worker.name}: {task_desc}")
            result = worker.execute(task_desc)
            results.append(result)
            print(f"  [Orchestrator] 收到 {worker.name} 的结果")
        return results

    def synthesize_results(self, user_input: str, results: list) -> str:
        """综合所有 Worker 的结果，生成最终回答"""
        print(f"\n  [Orchestrator] 正在综合所有结果...")
        final_parts = [f"关于「{user_input}」的综合分析结果如下：\n"]
        for i, result in enumerate(results, 1):
            if result.status == "success":
                final_parts.append(f"【{result.worker_name} - 第{i}部分】")
                final_parts.append(result.result)
                final_parts.append("")
        if len(results) >= 2:
            final_parts.append("【综合结论】")
            final_parts.append("以上信息由多个专业 Agent 协作完成。")
        return "\n".join(final_parts)

    def process(self, user_input: str) -> str:
        """处理用户请求的主流程"""
        print(f"\n{'='*60}\n用户请求: {user_input}\n{'='*60}")
        tasks = self.analyze_request(user_input)
        results = self.execute_tasks(tasks)
        final_answer = self.synthesize_results(user_input, results)
        print(f"\n{'='*60}\n最终回答:\n{final_answer}\n{'='*60}")
        print(f"\n--- 运行摘要 ---")
        print(f"子任务数: {len(tasks)}")
        print(f"使用的 Worker: {set(r.worker_name for r in results)}")
        success_count = sum(1 for r in results if r.status == "success")
        print(f"成功: {success_count}/{len(results)}")
        return final_answer


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：运行示例，展示多智能体协作"""
    print("=" * 60)
    print("  多智能体主从协作模式演示")
    print("=" * 60)
    orchestrator = Orchestrator()
    print("\n\n>>> 示例 1: 城市比较")
    orchestrator.process("比较北京和上海这两个城市")
    print("\n\n>>> 示例 2: 知识查询")
    orchestrator.process("请总结人工智能和机器学习的核心概念")
    print("\n\n所有示例运行完成。")


if __name__ == "__main__":
    main()
