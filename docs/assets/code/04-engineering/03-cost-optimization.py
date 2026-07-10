#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
成本优化系统演示

本模块演示 AI Agent 的成本优化策略，包括：
1. Token 用量统计与分析 - 追踪每次调用的 Token 消耗
2. 语义缓存实现 - 基于相似度缓存的语义匹配
3. 模型路由决策 - 根据任务复杂度选择合适的模型
4. Token 预算管理 - 设置和监控 Token 使用预算
5. 成本节省计算 - 对比优化前后的成本差异

运行方式:
    PYTHONIOENCODING=utf-8 python 03-cost-optimization.py

无需 API Key，所有 LLM 调用均为模拟。
"""

import time
import random
import hashlib
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict


# ============================================================
# 模型配置与定价
# ============================================================

# 模拟的模型定价（每 1K Token 的价格，单位：美元）
MODEL_PRICING = {
    "gpt-4o-mini": {"prompt": 0.00015, "completion": 0.00060, "level": "轻量"},
    "gpt-4o": {"prompt": 0.0025, "completion": 0.010, "level": "标准"},
    "gpt-4": {"prompt": 0.03, "completion": 0.06, "level": "高级"},
    "o1": {"prompt": 0.015, "completion": 0.060, "level": "旗舰"},
}


# ============================================================
# Token 用量跟踪器
# ============================================================

class TokenTracker:
    """Token 用量跟踪器。"""

    def __init__(self):
        self.records: List[Dict] = []
        self._total_prompt = 0
        self._total_completion = 0

    def record(self, model: str, prompt_tokens: int,
               completion_tokens: int, task: str = "") -> Dict:
        """记录一次 Token 消耗。"""
        pricing = MODEL_PRICING.get(model, MODEL_PRICING["gpt-4o-mini"])
        cost = (
            prompt_tokens / 1000 * pricing["prompt"]
            + completion_tokens / 1000 * pricing["completion"]
        )
        record = {
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "cost": round(cost, 6),
            "task": task,
            "timestamp": datetime.now().isoformat(),
        }
        self.records.append(record)
        self._total_prompt += prompt_tokens
        self._total_completion += completion_tokens
        return record

    def total_cost(self) -> float:
        """计算总成本。"""
        return round(sum(r["cost"] for r in self.records), 6)

    def total_tokens(self) -> int:
        """获取总 Token 数。"""
        return self._total_prompt + self._total_completion

    def stats(self) -> Dict:
        """生成统计信息。"""
        if not self.records:
            return {"calls": 0}
        return {
            "calls": len(self.records),
            "total_prompt_tokens": self._total_prompt,
            "total_completion_tokens": self._total_completion,
            "total_tokens": self.total_tokens(),
            "total_cost": self.total_cost(),
            "avg_cost_per_call": round(
                self.total_cost() / len(self.records), 6
            ),
        }


# ============================================================
# 语义缓存
# ============================================================

class SemanticCache:
    """基于简单相似度匹配的语义缓存。"""

    def __init__(self):
        self.cache: Dict[str, str] = {}
        self.hits = 0
        self.misses = 0

    def _normalize(self, text: str) -> str:
        """标准化文本（去除空格和标点）。"""
        import re
        text = re.sub(r'[^\w\s]', '', text)
        text = re.sub(r'\s+', ' ', text).strip().lower()
        return text

    def _simple_similarity(self, a: str, b: str) -> float:
        """计算两个字符串的简单相似度（基于共同词比例）。"""
        a_words = set(self._normalize(a).split())
        b_words = set(self._normalize(b).split())
        if not a_words or not b_words:
            return 0.0
        intersection = a_words & b_words
        union = a_words | b_words
        return len(intersection) / len(union)

    def get(self, query: str, threshold: float = 0.7) -> Optional[str]:
        """从缓存中获取匹配的结果。"""
        query_norm = self._normalize(query)
        # 精确匹配
        if query_norm in self.cache:
            self.hits += 1
            return self.cache[query_norm]

        # 语义匹配
        for cached_query, result in self.cache.items():
            sim = self._simple_similarity(query_norm, cached_query)
            if sim >= threshold:
                self.hits += 1
                return result

        self.misses += 1
        return None

    def set(self, query: str, result: str) -> None:
        """将结果存入缓存。"""
        query_norm = self._normalize(query)
        self.cache[query_norm] = result

    def hit_rate(self) -> float:
        """计算缓存命中率。"""
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return round(self.hits / total * 100, 1)

    def clear(self) -> None:
        """清空缓存。"""
        self.cache.clear()
        self.hits = 0
        self.misses = 0


# ============================================================
# 模型路由
# ============================================================

class ModelRouter:
    """根据任务复杂度路由到合适的模型。"""

    def __init__(self):
        # 任务复杂度判断规则
        self.complexity_rules = {
            "简单": ["分类", "提取", "格式化", "翻译短文本"],
            "中等": ["问答", "总结", "改写"],
            "复杂": ["推理", "分析", "代码生成"],
            "旗舰": ["安全审查", "合同分析", "复杂推理"],
        }

    def classify_task(self, task: str) -> str:
        """根据任务描述判断复杂度级别。"""
        task_lower = task.lower()
        for level, keywords in self.complexity_rules.items():
            for keyword in keywords:
                if keyword in task_lower:
                    return level
        return "中等"  # 默认

    def select_model(self, task: str) -> str:
        """根据任务选择最优模型。"""
        level = self.classify_task(task)
        model_map = {
            "简单": "gpt-4o-mini",
            "中等": "gpt-4o",
            "复杂": "gpt-4",
            "旗舰": "o1",
        }
        return model_map.get(level, "gpt-4o")

    def estimate_tokens(self, task: str, input_length: int) -> Tuple[int, int]:
        """估算输入和输出 Token 数。"""
        level = self.classify_task(task)
        # 输入 Token 大致为字符数的 2 倍
        prompt_tokens = input_length * 2
        # 输出 Token 根据复杂度不同
        output_multipliers = {
            "简单": 0.3,
            "中等": 0.5,
            "复杂": 0.8,
            "旗舰": 1.0,
        }
        mult = output_multipliers.get(level, 0.5)
        completion_tokens = int(prompt_tokens * mult)
        return prompt_tokens, max(completion_tokens, 20)


# ============================================================
# Token 预算管理
# ============================================================

class TokenBudgetManager:
    """Token 预算管理器。"""

    def __init__(self, daily_budget: float = 10.0):
        self.daily_budget = daily_budget  # 每日预算（美元）
        self.daily_spent = 0.0
        self.reset_date = datetime.now().date()
        self.alerts: List[str] = []

    def check_budget(self, estimated_cost: float) -> bool:
        """检查是否有足够的预算。"""
        today = datetime.now().date()
        if today != self.reset_date:
            self.daily_spent = 0.0
            self.reset_date = today
            self.alerts.clear()

        if self.daily_spent + estimated_cost > self.daily_budget:
            self.alerts.append(
                f"预算超限: 已用 ${self.daily_spent:.4f}, "
                f"预估 ${estimated_cost:.4f}, "
                f"限额 ${self.daily_budget:.4f}"
            )
            return False
        return True

    def spend(self, cost: float) -> None:
        """记录花费。"""
        self.daily_spent += cost

    def remaining(self) -> float:
        """获取剩余预算。"""
        return round(self.daily_budget - self.daily_spent, 4)

    def usage_percent(self) -> float:
        """获取预算使用百分比。"""
        if self.daily_budget == 0:
            return 100.0
        return round(self.daily_spent / self.daily_budget * 100, 1)

    def get_alerts(self) -> List[str]:
        """获取所有告警。"""
        return self.alerts


# ============================================================
# 模拟 LLM 调用
# ============================================================

def simulate_llm_call(model: str, prompt: str) -> str:
    """模拟 LLM 调用。"""
    time.sleep(0.01)
    responses = {
        "gpt-4o-mini": f"【轻量回复】已处理: {prompt[:20]}...",
        "gpt-4o": f"【标准回复】针对「{prompt[:20]}」，分析如下: ...",
        "gpt-4": f"【详细分析】对「{prompt[:30]}」进行深入分析...",
        "o1": f"【深度推理】经过多步推理，关于「{prompt[:30]}」的结论: ...",
    }
    return responses.get(model, f"回复: {prompt[:20]}")


# ============================================================
# 主演示函数
# ============================================================

def main():
    """运行成本优化系统演示。"""
    print("=" * 60)
    print("  成本优化系统演示")
    print("=" * 60)
    print()

    # 初始化组件
    tracker = TokenTracker()
    cache = SemanticCache()
    router = ModelRouter()
    budget = TokenBudgetManager(daily_budget=5.0)

    # 测试任务
    tasks = [
        ("提取邮件中的日期信息", "简单"),
        ("总结这篇文章的主要内容", "中等"),
        ("分析这份财报的财务健康状况", "复杂"),
        ("审核这份合同是否存在法律风险", "旗舰"),
        ('将"Hello World"翻译成中文', "简单"),
        ("解释什么是机器学习", "中等"),
        ("写一个 Python 快速排序算法", "复杂"),
        ("提取邮件中的日期信息", "简单"),  # 重复，用于测试缓存
    ]

    # 无优化场景（全部使用最贵模型）
    print(">>> 场景一：无优化（全部使用旗舰模型 o1）")
    print("-" * 40)
    no_opt_tracker = TokenTracker()
    for task, _ in tasks[:6]:
        prompt = f"请处理: {task}"
        prompt_tokens = len(prompt) * 2
        completion_tokens = random.randint(50, 150)
        no_opt_tracker.record("o1", prompt_tokens, completion_tokens, task)
    print(f"  总成本: ${no_opt_tracker.total_cost():.4f}")
    print(f"  总 Token: {no_opt_tracker.total_tokens()}")
    print()

    # 优化场景（缓存 + 模型路由 + 预算管理）
    print(">>> 场景二：优化后（缓存 + 模型路由 + 预算管理）")
    print("-" * 40)
    opt_tracker = TokenTracker()

    for task_desc, expected_level in tasks:
        prompt = f"请处理: {task_desc}"

        # 1. 检查缓存
        cached = cache.get(prompt)
        if cached:
            print(f"  [缓存命中] {task_desc[:20]}... (省去 LLM 调用)")
            continue

        # 2. 模型路由
        model = router.select_model(task_desc)
        prompt_tokens, completion_tokens = router.estimate_tokens(
            task_desc, len(prompt)
        )

        # 3. 预算检查
        pricing = MODEL_PRICING[model]
        estimated_cost = (
            prompt_tokens / 1000 * pricing["prompt"]
            + completion_tokens / 1000 * pricing["completion"]
        )

        if not budget.check_budget(estimated_cost):
            # 预算不足，降级到最便宜模型
            model = "gpt-4o-mini"
            pricing = MODEL_PRICING[model]
            estimated_cost = (
                prompt_tokens / 1000 * pricing["prompt"]
                + completion_tokens / 1000 * pricing["completion"]
            )
            print(f"  [预算降级] {task_desc[:20]}... -> 使用 {model}")

        # 4. 模拟调用
        result = simulate_llm_call(model, prompt)

        # 5. 记录并存入缓存
        record = opt_tracker.record(model, prompt_tokens, completion_tokens, task_desc)
        budget.spend(record["cost"])
        cache.set(prompt, result)

        level = router.classify_task(task_desc)
        print(f"  [{level}] {task_desc[:20]}... -> {model} "
              f"(成本: ${record['cost']:.6f})")

    print()
    print(f"  优化后总成本: ${opt_tracker.total_cost():.4f}")
    print(f"  优化后总 Token: {opt_tracker.total_tokens()}")
    print(f"  缓存命中率: {cache.hit_rate()}%")
    print()

    # 对比总结
    print("-" * 60)
    print("  成本优化对比")
    print("-" * 60)
    savings = no_opt_tracker.total_cost() - opt_tracker.total_cost()
    savings_pct = (
        savings / no_opt_tracker.total_cost() * 100
        if no_opt_tracker.total_cost() > 0
        else 0
    )
    print(f"  优化前: ${no_opt_tracker.total_cost():.4f}")
    print(f"  优化后: ${opt_tracker.total_cost():.4f}")
    print(f"  节省: ${savings:.4f} ({savings_pct:.1f}%)")
    print(f"  预算使用: {budget.usage_percent()}% (限额: ${budget.daily_budget})")
    print()

    print("=" * 60)
    print("  演示完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
