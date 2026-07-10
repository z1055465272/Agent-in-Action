#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
可观测性系统演示

本模块演示 AI Agent 的可观测性基础设施，包括：
1. 结构化日志记录 - 带级别和上下文的日志
2. Token 用量统计 - 记录每次 LLM 调用的 Token 消耗
3. 请求链路追踪 - Trace ID 和 Span 追踪
4. 性能指标聚合 - 延迟、错误率等指标
5. 延迟分布分析 - P50/P95/P99 统计

运行方式:
    PYTHONIOENCODING=utf-8 python 01-observability.py

无需 API Key，所有 LLM 调用均为模拟。
"""

import time
import random
import json
import threading
from collections import defaultdict
from datetime import datetime
from typing import Optional, Dict, List, Any


# ============================================================
# 结构化日志记录器
# ============================================================

class Logger:
    """结构化日志记录器，支持级别、上下文和追踪 ID。"""

    LEVELS = {"DEBUG": 10, "INFO": 20, "WARN": 30, "ERROR": 40}

    def __init__(self, service_name: str = "agent-service"):
        self.service_name = service_name
        self.logs: List[Dict] = []

    def log(self, level: str, message: str, **context) -> None:
        """记录一条结构化日志。"""
        if level not in self.LEVELS:
            level = "INFO"
        entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "service": self.service_name,
            "message": message,
            **context,
        }
        self.logs.append(entry)
        # 控制台输出简化版
        print(f"[{level}] {message}")

    def info(self, message: str, **context) -> None:
        self.log("INFO", message, **context)

    def warn(self, message: str, **context) -> None:
        self.log("WARN", message, **context)

    def error(self, message: str, **context) -> None:
        self.log("ERROR", message, **context)

    def debug(self, message: str, **context) -> None:
        self.log("DEBUG", message, **context)

    def get_logs(self, level: Optional[str] = None) -> List[Dict]:
        """按级别筛选获取日志。"""
        if level:
            return [log for log in self.logs if log["level"] == level]
        return self.logs


# ============================================================
# Token 用量统计
# ============================================================

class TokenCounter:
    """Token 用量计数器，记录每次 LLM 调用的 Token 消耗。"""

    def __init__(self):
        self.records: List[Dict] = []
        self._lock = threading.Lock()

    def record_call(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        trace_id: str,
    ) -> Dict:
        """记录一次 LLM 调用的 Token 用量。"""
        record = {
            "trace_id": trace_id,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "latency_ms": round(latency_ms, 2),
            "timestamp": datetime.now().isoformat(),
        }
        with self._lock:
            self.records.append(record)
        return record

    def total_tokens(self) -> int:
        """获取总 Token 消耗。"""
        return sum(r["total_tokens"] for r in self.records)

    def total_cost(self, price_per_1k_prompt: float = 0.01,
                   price_per_1k_completion: float = 0.03) -> float:
        """计算总成本。"""
        cost = 0.0
        for r in self.records:
            cost += r["prompt_tokens"] / 1000 * price_per_1k_prompt
            cost += r["completion_tokens"] / 1000 * price_per_1k_completion
        return round(cost, 4)

    def stats(self) -> Dict:
        """生成 Token 用量统计摘要。"""
        if not self.records:
            return {"total_calls": 0}
        prompt_tokens = [r["prompt_tokens"] for r in self.records]
        completion_tokens = [r["completion_tokens"] for r in self.records]
        return {
            "total_calls": len(self.records),
            "total_prompt_tokens": sum(prompt_tokens),
            "total_completion_tokens": sum(completion_tokens),
            "total_tokens": self.total_tokens(),
            "avg_prompt_tokens": round(sum(prompt_tokens) / len(prompt_tokens), 1),
            "avg_completion_tokens": round(sum(completion_tokens) / len(completion_tokens), 1),
            "total_cost": self.total_cost(),
        }


# ============================================================
# 链路追踪
# ============================================================

class Tracer:
    """链路追踪器，管理 Trace ID 和 Span。"""

    def __init__(self):
        self.traces: Dict[str, List[Dict]] = defaultdict(list)

    def start_trace(self) -> str:
        """创建一个新的追踪链路，返回 Trace ID。"""
        trace_id = f"trace-{int(time.time() * 1000)}-{random.randint(1000, 9999)}"
        return trace_id

    def add_span(self, trace_id: str, span_name: str,
                 parent_span_id: Optional[str] = None) -> str:
        """添加一个 Span 到追踪链路中。"""
        span_id = f"span-{len(self.traces[trace_id]) + 1}-{random.randint(100, 999)}"
        span = {
            "span_id": span_id,
            "span_name": span_name,
            "parent_span_id": parent_span_id,
            "trace_id": trace_id,
            "start_time": time.time(),
            "end_time": None,
            "duration_ms": None,
        }
        self.traces[trace_id].append(span)
        return span_id

    def end_span(self, trace_id: str, span_id: str) -> None:
        """结束一个 Span，记录耗时。"""
        for span in self.traces[trace_id]:
            if span["span_id"] == span_id:
                span["end_time"] = time.time()
                span["duration_ms"] = round(
                    (span["end_time"] - span["start_time"]) * 1000, 2
                )
                break

    def get_trace(self, trace_id: str) -> List[Dict]:
        """获取完整的追踪链路。"""
        return self.traces.get(trace_id, [])


# ============================================================
# 性能指标聚合
# ============================================================

class MetricsCollector:
    """性能指标采集器，聚合延迟、成功率等指标。"""

    def __init__(self):
        self.latencies: List[float] = []
        self.error_count = 0
        self.total_count = 0

    def record_request(self, latency_ms: float, is_error: bool = False) -> None:
        """记录一次请求的性能数据。"""
        self.latencies.append(latency_ms)
        self.total_count += 1
        if is_error:
            self.error_count += 1

    def success_rate(self) -> float:
        """计算成功率。"""
        if self.total_count == 0:
            return 1.0
        return round((self.total_count - self.error_count) / self.total_count * 100, 2)

    def percentile(self, p: float) -> float:
        """计算百分位延迟。"""
        if not self.latencies:
            return 0.0
        sorted_lat = sorted(self.latencies)
        idx = int(len(sorted_lat) * p / 100)
        return round(sorted_lat[min(idx, len(sorted_lat) - 1)], 2)

    def report(self) -> Dict:
        """生成性能报告。"""
        return {
            "total_requests": self.total_count,
            "success_rate": f"{self.success_rate()}%",
            "p50_latency_ms": self.percentile(50),
            "p95_latency_ms": self.percentile(95),
            "p99_latency_ms": self.percentile(99),
            "avg_latency_ms": round(
                sum(self.latencies) / len(self.latencies), 2
            ) if self.latencies else 0,
            "error_count": self.error_count,
        }


# ============================================================
# 模拟 LLM 调用
# ============================================================

def simulate_llm_call(logger: Logger, counter: TokenCounter,
                      tracer: Tracer, metrics: MetricsCollector,
                      prompt: str, trace_id: str) -> str:
    """模拟一次 LLM 调用，记录可观测性数据。"""
    # 创建 span
    span_id = tracer.add_span(trace_id, "llm_call")

    logger.info("开始 LLM 调用", trace_id=trace_id, span_id=span_id)

    # 模拟延迟
    latency = random.uniform(0.5, 3.0)
    time.sleep(latency * 0.01)  # 加速模拟

    # 模拟 Token 用量
    prompt_tokens = len(prompt) * 2 + random.randint(10, 50)
    completion_tokens = random.randint(50, 200)
    is_error = random.random() < 0.05  # 5% 错误率

    if is_error:
        logger.error("LLM 调用失败", trace_id=trace_id,
                     error="模拟超时错误")
        tracer.end_span(trace_id, span_id)
        metrics.record_request(latency * 1000, is_error=True)
        return ""

    # 记录 Token 用量
    counter.record_call("gpt-4", prompt_tokens, completion_tokens,
                        latency * 1000, trace_id)
    metrics.record_request(latency * 1000)

    logger.info("LLM 调用完成",
                trace_id=trace_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=round(latency * 1000, 2))

    tracer.end_span(trace_id, span_id)
    return f"模拟回复：已处理您的请求，消耗 {completion_tokens} 个输出 Token。"


# ============================================================
# 主演示函数
# ============================================================

def main():
    """运行可观测性系统演示。"""
    print("=" * 60)
    print("  可观测性系统演示")
    print("=" * 60)
    print()

    # 初始化组件
    logger = Logger("agent-service")
    counter = TokenCounter()
    tracer = Tracer()
    metrics = MetricsCollector()

    # 模拟多次请求
    test_prompts = [
        "请介绍一下人工智能的发展历史。",
        "帮我写一封商务邮件。",
        "Python 中如何实现多线程？",
        "今天的天气怎么样？",
        "解释一下量子计算的基本原理。",
        "帮我翻译这段英文。",
        "什么是区块链技术？",
        "给我推荐一本好书。",
    ]

    print(">>> 模拟 Agent 请求处理...")
    print()

    for i, prompt in enumerate(test_prompts):
        trace_id = tracer.start_trace()
        logger.info(f"收到请求 #{i + 1}", trace_id=trace_id,
                    prompt_length=len(prompt))

        response = simulate_llm_call(logger, counter, tracer, metrics,
                                     prompt, trace_id)

        if response:
            logger.info(f"请求 #{i + 1} 处理完成",
                        trace_id=trace_id,
                        response_length=len(response))

        print(f"  请求 #{i + 1}: {prompt[:20]}... -> {'成功' if response else '失败'}")
        time.sleep(0.05)

    # 输出统计报告
    print()
    print("-" * 60)
    print("  可观测性报告")
    print("-" * 60)
    print()

    print("[Token 用量统计]")
    token_stats = counter.stats()
    for key, value in token_stats.items():
        print(f"  {key}: {value}")
    print()

    print("[性能指标]")
    perf_report = metrics.report()
    for key, value in perf_report.items():
        print(f"  {key}: {value}")
    print()

    print("[日志记录]")
    logs = logger.get_logs("ERROR")
    print(f"  错误日志数: {len(logs)}")
    logs = logger.get_logs("WARN")
    print(f"  警告日志数: {len(logs)}")
    logs = logger.get_logs("INFO")
    print(f"  信息日志数: {len(logs)}")
    print()

    print("[链路追踪]")
    trace_keys = list(tracer.traces.keys())
    print(f"  追踪链路数: {len(trace_keys)}")
    if trace_keys:
        first_trace = tracer.get_trace(trace_keys[0])
        print(f"  首个追踪的 Span 数: {len(first_trace)}")
        for span in first_trace:
            print(f"    - {span['span_name']}: {span['duration_ms']}ms")
    print()

    print("=" * 60)
    print("  演示完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
