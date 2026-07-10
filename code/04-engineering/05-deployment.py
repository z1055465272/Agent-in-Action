#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
部署运维系统演示

本模块演示 AI Agent 的生产化部署运维，包括：
1. HTTP API 服务模拟 - 模拟 REST API 服务
2. 负载均衡器 - 请求分发和健康检查
3. 服务实例管理 - 实例注册、注销和状态管理
4. 弹性伸缩策略 - 根据负载自动扩缩容
5. 健康检查与监控 - 服务健康状态检测

运行方式:
    PYTHONIOENCODING=utf-8 python 05-deployment.py

无需 API Key，所有服务调用均为模拟。
"""

import time
import random
import json
import threading
from typing import Dict, List, Optional, Callable
from datetime import datetime
from collections import defaultdict


# ============================================================
# 服务实例
# ============================================================

class ServiceInstance:
    """模拟的服务实例。"""

    def __init__(self, instance_id: str, host: str = "localhost",
                 port: int = 8080):
        self.instance_id = instance_id
        self.host = host
        self.port = port
        self.healthy = True
        self.load = 0.0  # 0.0 - 1.0
        self.request_count = 0
        self.error_count = 0
        self.total_latency = 0.0
        self.started_at = time.time()

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"

    @property
    def uptime(self) -> float:
        return time.time() - self.started_at

    @property
    def avg_latency(self) -> float:
        if self.request_count == 0:
            return 0.0
        return self.total_latency / self.request_count

    @property
    def success_rate(self) -> float:
        if self.request_count == 0:
            return 1.0
        return (self.request_count - self.error_count) / self.request_count

    def handle_request(self, request: Dict) -> Dict:
        """处理一个请求。"""
        self.request_count += 1
        start = time.time()

        # 模拟处理延迟 (10-50ms)
        latency = random.uniform(0.01, 0.05)
        time.sleep(latency)

        # 模拟随机错误 (2%)
        is_error = random.random() < 0.02
        if is_error:
            self.error_count += 1
            self.total_latency += (time.time() - start) * 1000
            return {
                "status": 500,
                "error": "内部服务器错误",
                "instance_id": self.instance_id,
            }

        # 更新负载
        self.load = min(1.0, self.request_count / 100)
        self.total_latency += (time.time() - start) * 1000

        return {
            "status": 200,
            "data": {
                "message": f"请求已处理（实例: {self.instance_id}）",
                "latency_ms": round(latency * 1000, 2),
            },
            "instance_id": self.instance_id,
        }

    def health_check(self) -> Dict:
        """健康检查。"""
        return {
            "instance_id": self.instance_id,
            "healthy": self.healthy,
            "load": round(self.load, 2),
            "request_count": self.request_count,
            "error_count": self.error_count,
            "success_rate": round(self.success_rate * 100, 1),
            "avg_latency_ms": round(self.avg_latency, 2),
            "uptime_seconds": round(self.uptime),
        }

    def simulate_failure(self) -> None:
        """模拟实例故障。"""
        self.healthy = False

    def recover(self) -> None:
        """恢复实例。"""
        self.healthy = True


# ============================================================
# 负载均衡器
# ============================================================

class LoadBalancer:
    """负载均衡器，支持多种策略。"""

    def __init__(self, strategy: str = "round_robin"):
        self.instances: List[ServiceInstance] = []
        self.strategy = strategy  # round_robin, least_connections, random
        self._rr_index = 0
        self._lock = threading.Lock()

    def register(self, instance: ServiceInstance) -> None:
        """注册服务实例。"""
        with self._lock:
            self.instances.append(instance)
            print(f"  [注册] 实例 {instance.instance_id} "
                  f"({instance.address})")

    def unregister(self, instance_id: str) -> bool:
        """注销服务实例。"""
        with self._lock:
            for i, inst in enumerate(self.instances):
                if inst.instance_id == instance_id:
                    self.instances.pop(i)
                    print(f"  [注销] 实例 {instance_id}")
                    return True
            return False

    def get_healthy_instances(self) -> List[ServiceInstance]:
        """获取健康的实例列表。"""
        return [i for i in self.instances if i.healthy]

    def select_instance(self) -> Optional[ServiceInstance]:
        """根据策略选择一个实例。"""
        healthy = self.get_healthy_instances()
        if not healthy:
            return None

        if self.strategy == "round_robin":
            with self._lock:
                idx = self._rr_index % len(healthy)
                self._rr_index += 1
                return healthy[idx]

        elif self.strategy == "least_connections":
            return min(healthy, key=lambda i: i.request_count)

        elif self.strategy == "random":
            return random.choice(healthy)

        return healthy[0]

    def dispatch(self, request: Dict) -> Dict:
        """分发请求到选中的实例。"""
        instance = self.select_instance()
        if instance is None:
            return {
                "status": 503,
                "error": "无可用服务实例",
            }
        return instance.handle_request(request)

    def health_check_all(self) -> List[Dict]:
        """对所有实例执行健康检查。"""
        return [inst.health_check() for inst in self.instances]

    def stats(self) -> Dict:
        """获取负载均衡器统计信息。"""
        healthy = self.get_healthy_instances()
        total_requests = sum(i.request_count for i in self.instances)
        total_errors = sum(i.error_count for i in self.instances)
        return {
            "total_instances": len(self.instances),
            "healthy_instances": len(healthy),
            "total_requests": total_requests,
            "total_errors": total_errors,
            "success_rate": round(
                (total_requests - total_errors) / total_requests * 100, 1
            ) if total_requests > 0 else 100.0,
            "avg_load": round(
                sum(i.load for i in self.instances) / len(self.instances), 2
            ) if self.instances else 0,
        }


# ============================================================
# 弹性伸缩管理器
# ============================================================

class AutoScaler:
    """自动弹性伸缩管理器。"""

    def __init__(self, load_balancer: LoadBalancer,
                 min_instances: int = 2, max_instances: int = 10):
        self.lb = load_balancer
        self.min_instances = min_instances
        self.max_instances = max_instances
        self._next_id = 1
        self.scale_up_threshold = 0.7  # 平均负载超过此值则扩容
        self.scale_down_threshold = 0.3  # 平均负载低于此值则缩容
        self.cooldown_seconds = 5  # 扩缩容冷却时间
        self._last_scale_time = 0.0
        self.scale_events: List[Dict] = []

    def _new_instance(self) -> ServiceInstance:
        """创建新的服务实例。"""
        instance_id = f"inst-{self._next_id:03d}"
        self._next_id += 1
        port = 8080 + self._next_id
        return ServiceInstance(instance_id, port=port)

    def evaluate(self) -> List[str]:
        """评估是否需要扩缩容。"""
        actions = []
        now = time.time()

        # 冷却期检查
        if now - self._last_scale_time < self.cooldown_seconds:
            return ["冷却中，暂不操作"]

        instances = self.lb.instances
        if not instances:
            return ["无实例"]

        avg_load = sum(i.load for i in instances) / len(instances)
        healthy_count = len(self.lb.get_healthy_instances())

        # 扩容判断
        if avg_load > self.scale_up_threshold and len(instances) < self.max_instances:
            new_inst = self._new_instance()
            self.lb.register(new_inst)
            self._last_scale_time = now
            event = {
                "action": "scale_up",
                "instance_id": new_inst.instance_id,
                "avg_load": round(avg_load, 2),
                "instance_count": len(instances),
                "timestamp": datetime.now().isoformat(),
            }
            self.scale_events.append(event)
            actions.append(f"扩容: 新增 {new_inst.instance_id} "
                           f"(平均负载 {avg_load:.0%})")

        # 缩容判断
        elif (avg_load < self.scale_down_threshold
              and len(instances) > self.min_instances
              and healthy_count > self.min_instances):
            # 选择负载最低的实例移除
            to_remove = min(instances, key=lambda i: i.load)
            self.lb.unregister(to_remove.instance_id)
            self._last_scale_time = now
            event = {
                "action": "scale_down",
                "instance_id": to_remove.instance_id,
                "avg_load": round(avg_load, 2),
                "instance_count": len(instances),
                "timestamp": datetime.now().isoformat(),
            }
            self.scale_events.append(event)
            actions.append(f"缩容: 移除 {to_remove.instance_id} "
                           f"(平均负载 {avg_load:.0%})")

        else:
            actions.append(f"负载正常 (平均负载 {avg_load:.0%}, "
                           f"实例数 {len(instances)})")

        return actions

    def get_history(self) -> List[Dict]:
        """获取扩缩容历史。"""
        return self.scale_events


# ============================================================
# 主演示函数
# ============================================================

def main():
    """运行部署运维系统演示。"""
    print("=" * 60)
    print("  部署运维系统演示")
    print("=" * 60)
    print()

    # 初始化
    lb = LoadBalancer(strategy="round_robin")
    scaler = AutoScaler(lb, min_instances=2, max_instances=5)

    # 初始部署实例
    print(">>> 初始部署服务实例...")
    for i in range(2):
        inst = ServiceInstance(f"inst-{i+1:03d}", port=8080 + i)
        lb.register(inst)
    print()

    # 模拟请求负载
    print(">>> 模拟请求处理...")
    print("-" * 60)

    for round_num in range(8):
        print(f"\n  轮次 {round_num + 1}:")

        # 模拟不同数量的请求
        if round_num < 3:
            num_requests = random.randint(3, 6)  # 低负载
        elif round_num < 6:
            num_requests = random.randint(15, 25)  # 高负载
        else:
            num_requests = random.randint(2, 4)  # 恢复低负载

        # 发送请求
        for i in range(num_requests):
            request = {
                "id": f"req-{round_num}-{i}",
                "content": f"测试请求 #{round_num}.{i}",
                "timestamp": time.time(),
            }
            response = lb.dispatch(request)
            if response["status"] == 200:
                inst_id = response["instance_id"]
                latency = response["data"]["latency_ms"]
                print(f"    [{inst_id}] 处理成功 ({latency}ms)")
            elif response["status"] == 503:
                print(f"    [!!] 无可用实例，请求失败")
            else:
                print(f"    [!!] 处理失败: {response.get('error', '未知错误')}")

        # 评估扩缩容
        actions = scaler.evaluate()
        for action in actions:
            print(f"  -> {action}")

        time.sleep(0.1)

    print()
    print("-" * 60)

    # 健康检查报告
    print("\n>>> 健康检查报告:")
    health_results = lb.health_check_all()
    for result in health_results:
        status = "正常" if result["healthy"] else "故障"
        print(f"  [{status}] {result['instance_id']}: "
              f"请求数={result['request_count']}, "
              f"成功率={result['success_rate']}%, "
              f"负载={result['load']}")

    # 负载均衡器统计
    print("\n>>> 负载均衡器统计:")
    stats = lb.stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

    # 扩缩容历史
    print("\n>>> 扩缩容历史:")
    history = scaler.get_history()
    for event in history:
        print(f"  [{event['action']}] {event['instance_id']} "
              f"(负载: {event['avg_load']}, "
              f"实例数: {event['instance_count']})")

    print()
    print("=" * 60)
    print("  演示完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
