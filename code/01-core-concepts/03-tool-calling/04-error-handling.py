"""
工具调用 - 方案四：错误处理
==========================
工具总会失败，优雅地处理失败才是专业系统。

演示多种错误处理策略:
  1. 重试 (指数退避)
  2. 降级 (备选工具)
  3. 参数错误处理
  4. 优雅告知
  5. 错误统计和监控

运行方式:
  python 04-error-handling.py
"""

import json
import time
import random
from collections import defaultdict


# ============================================================
# 模拟各种失败的工具
# ============================================================

class ToolError(Exception):
    """工具错误基类"""
    pass


class TimeoutError(ToolError):
    """超时错误"""
    pass


class RateLimitError(ToolError):
    """限流错误"""
    pass


class BusinessError(ToolError):
    """业务错误"""
    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.hint = hint


class PermissionError(ToolError):
    """权限错误"""
    pass


class ParameterError(ToolError):
    """参数错误"""
    pass


# ============================================================
# 工具函数（带各种失败模式）
# ============================================================

class FlakyDatabase:
    """模拟不稳定数据库"""

    def __init__(self):
        self._call_count = 0
        self._data = {
            "#12345": {"status": "shipped", "tracking": "SF123456", "product": "耳机"},
            "#67890": {"status": "processing", "tracking": None, "product": "键盘"},
        }

    def search_order(self, order_id: str) -> dict:
        """查询订单 —— 有时会失败"""
        self._call_count += 1

        # 模拟参数错误
        if not order_id or not order_id.startswith("#"):
            raise ParameterError(f"订单号格式错误: {order_id}", "请使用 # 开头的订单号")

        # 模拟随机超时 (20% 概率)
        if random.random() < 0.2:
            raise TimeoutError("数据库连接超时")

        # 模拟限流 (10% 概率)
        if random.random() < 0.1:
            raise RateLimitError("查询过于频繁，请稍后重试")

        # 模拟业务错误
        if order_id not in self._data:
            raise BusinessError(f"未找到订单 {order_id}", "请确认订单号是否正确")

        return self._data[order_id]


class CacheService:
    """缓存服务 —— 降级用"""

    def search_order_cached(self, order_id: str) -> dict:
        """从缓存查询订单"""
        cache = {
            "#12345": {"status": "shipped", "tracking": "SF123456", "source": "cache"},
            "#67890": {"status": "processing", "tracking": None, "source": "cache"},
        }
        if order_id not in cache:
            raise BusinessError(f"缓存中未找到 {order_id}")
        return cache[order_id]


class BackupService:
    """备份服务 —— 二次降级用"""

    def search_order_backup(self, order_id: str) -> dict:
        """从备份查询订单"""
        backup = {
            "#12345": {"status": "shipped", "tracking": "SF123456", "source": "backup"},
        }
        if order_id not in backup:
            raise BusinessError(f"备份中也未找到 {order_id}")
        return backup[order_id]


# ============================================================
# 错误处理策略
# ============================================================

class RetryStrategy:
    """
    重试策略（指数退避）

    重试时机: 超时、临时性错误
    不重试: 参数错误、业务错误、权限错误
    """

    def __init__(self, max_retries: int = 3, base_delay: float = 0.5):
        self.max_retries = max_retries
        self.base_delay = base_delay

    def execute(self, func, *args, **kwargs) -> dict:
        """带重试的执行"""
        last_error = None

        for attempt in range(self.max_retries):
            try:
                result = func(*args, **kwargs)
                if attempt > 0:
                    print(f"        ✅ 第 {attempt + 1} 次重试成功!")
                return {"success": True, "result": result}
            except (TimeoutError, RateLimitError) as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    delay = self.base_delay * (2 ** attempt) + random.uniform(0, 0.1)
                    print(f"        ⚠️  第 {attempt + 1} 次失败 ({e}), {delay:.1f}s 后重试...")
                    time.sleep(delay)
                else:
                    print(f"        ❌ 重试 {self.max_retries} 次后仍然失败")
            except (ParameterError, BusinessError, PermissionError) as e:
                # 这些错误不需要重试
                return {"success": False, "error": str(e), "hint": getattr(e, "hint", "")}

        return {"success": False, "error": str(last_error)}


class FallbackStrategy:
    """
    降级策略

    主工具失败 → 备选工具1 → 备选工具2 → ...
    """

    def __init__(self):
        self.db = FlakyDatabase()
        self.cache = CacheService()
        self.backup = BackupService()

    def search_with_fallback(self, order_id: str) -> dict:
        """带降级的订单查询"""
        print(f"\n     🔍 尝试查询 {order_id}")

        # 主要工具
        print(f"     [1/3] 主数据库查询...")
        try:
            result = self.db.search_order(order_id)
            return {"success": True, "result": {**result, "source": "database"}, "fallback_used": False}
        except (TimeoutError, RateLimitError) as e:
            print(f"           ❌ {e}")

        # 第一次降级
        print(f"     [2/3] 缓存查询 (降级)...")
        try:
            result = self.cache.search_order_cached(order_id)
            print(f"           ✅ 从缓存获取成功")
            return {"success": True, "result": {**result, "source": "cache"}, "fallback_used": True}
        except BusinessError as e:
            print(f"           ❌ {e}")

        # 第二次降级
        print(f"     [3/3] 备份查询 (二次降级)...")
        try:
            result = self.backup.search_order_backup(order_id)
            print(f"           ✅ 从备份获取成功")
            return {"success": True, "result": {**result, "source": "backup"}, "fallback_used": True}
        except BusinessError as e:
            print(f"           ❌ {e}")

        # 全部失败
        return {
            "success": False,
            "error": "所有数据源都查询失败",
            "hint": "系统暂时不可用，请稍后再试",
        }


# ============================================================
# 完整的错误处理架构
# ============================================================

class ErrorHandler:
    """
    完整的工具错误处理器

    策略:
    1. 参数错误 → 通知 LLM 重新生成
    2. 临时错误 → 重试（指数退避）
    3. 业务错误 → 降级到备选
    4. 未知错误 → 记录日志，返回友好提示
    """

    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
        self.retry = RetryStrategy(max_retries=max_retries)
        self.fallback = FallbackStrategy()
        self.error_stats = defaultdict(int)

    def execute(self, tool_name: str, args: dict, context: dict = None) -> dict:
        """带完整错误处理的工具执行"""
        errors = []

        for attempt in range(self.max_retries):
            try:
                if tool_name == "search_order":
                    result = self.fallback.db.search_order(**args)
                    return {"success": True, "result": result, "attempt": attempt + 1}

            except ParameterError as e:
                self.error_stats["parameter_error"] += 1
                return {
                    "success": False,
                    "error_type": "parameter_error",
                    "message": str(e),
                    "hint": getattr(e, "hint", ""),
                }

            except TimeoutError as e:
                self.error_stats["timeout"] += 1
                errors.append(f"超时(第{attempt+1}次): {e}")
                if attempt < self.max_retries - 1:
                    delay = 0.5 * (2 ** attempt)
                    print(f"        ⏳ {delay:.1f}s 后重试...")
                    time.sleep(delay)
                    continue

            except RateLimitError as e:
                self.error_stats["rate_limit"] += 1
                return {
                    "success": False,
                    "error_type": "rate_limit",
                    "message": str(e),
                    "hint": "请稍后再试",
                }

            except BusinessError as e:
                self.error_stats["business_error"] += 1
                return {
                    "success": False,
                    "error_type": "business_error",
                    "message": str(e),
                    "hint": getattr(e, "hint", ""),
                }

            except Exception as e:
                self.error_stats["unknown_error"] += 1
                return {
                    "success": False,
                    "error_type": "unknown",
                    "message": f"未知错误: {e}",
                }

        # 所有重试失败
        return {
            "success": False,
            "error_type": "all_retries_failed",
            "message": f"已重试 {self.max_retries} 次均失败",
            "errors": errors,
            "hint": "系统暂时不可用，请稍后再试",
        }


# ============================================================
# 错误监控
# ============================================================

class ErrorMonitor:
    """错误监控"""

    def __init__(self):
        self.errors: list[dict] = []

    def record(self, error: dict):
        self.errors.append(error)
        self._check_alerts()

    def _check_alerts(self):
        """检查是否需要告警"""
        recent = self.errors[-10:]
        error_types = defaultdict(int)
        for e in recent:
            error_types[e.get("error_type", "unknown")] += 1

        alerts = []
        if error_types.get("timeout", 0) >= 3:
            alerts.append("⚠️  告警: 超时错误频繁发生 (最近10次中{error_types['timeout']}次)")
        if error_types.get("rate_limit", 0) >= 3:
            alerts.append("⚠️  告警: 限流频繁触发")

        for alert in alerts:
            print(f"        {alert}")

    def summary(self) -> dict:
        """错误统计摘要"""
        summary = defaultdict(int)
        for e in self.errors:
            summary[e.get("error_type", "unknown")] += 1
        return dict(summary)


# ============================================================
# 运行演示
# ============================================================

def main():
    random.seed(42)  # 固定随机种子，让结果可复现

    print("=" * 70)
    print("  工具调用 —— 方案四：错误处理")
    print("=" * 70)

    print("""
错误类型:
  1. ParameterError   → 参数格式错误
  2. TimeoutError     → 连接超时
  3. RateLimitError   → 调用过于频繁
  4. BusinessError    → 业务逻辑错误（如查无数据）

处理策略:
  • 重试 (指数退避)   → 超时、临时错误
  • 降级 (备选工具)   → 主工具失败
  • 友好提示         → 参数错误、业务错误
  • 错误监控         → 统计和告警
""")

    # 1. 重试策略
    print(f"\n{'━' * 70}")
    print("📋 场景一: 重试策略（指数退避）")
    print(f"{'━' * 70}")

    retry = RetryStrategy(max_retries=3, base_delay=0.3)
    db = FlakyDatabase()

    print("\n  执行 search_order('#12345')（可能遇到超时/限流）")
    result = retry.execute(db.search_order, "#12345")
    if result["success"]:
        print(f"  ✅ 成功: {result['result']}")
    else:
        print(f"  ❌ 失败: {result.get('error')}")
        if result.get("hint"):
            print(f"  💡 提示: {result['hint']}")

    # 2. 降级策略
    print(f"\n{'━' * 70}")
    print("📋 场景二: 降级策略（主 → 缓存 → 备份）")
    print(f"{'━' * 70}")

    fallback = FallbackStrategy()

    print("\n  查询 #12345 (主数据库失败时降级):")
    result = fallback.search_with_fallback("#12345")
    if result["success"]:
        print(f"  ✅ 结果: {result['result']}")
        if result.get("fallback_used"):
            print(f"  ⚠️  使用了降级数据")
    else:
        print(f"  ❌ 所有数据源都失败")
        print(f"  💡 提示: {result.get('hint', '无')}")

    print("\n  查询 #99999 (不存在的订单):")
    result = fallback.search_with_fallback("#99999")
    if result["success"]:
        print(f"  ✅ 结果: {result['result']}")
    else:
        print(f"  ❌ {result.get('error')}")
        print(f"  💡 提示: {result.get('hint', '无')}")

    # 3. 参数错误
    print(f"\n{'━' * 70}")
    print("📋 场景三: 参数错误处理")
    print(f"{'━' * 70}")

    print("\n  查询 order_id='' (空参数):")
    try:
        db.search_order("")
    except ParameterError as e:
        print(f"  ❌ {e}")
        print(f"  💡 提示: {e.hint}")

    print("\n  查询 order_id='abc' (格式错误):")
    try:
        db.search_order("abc")
    except ParameterError as e:
        print(f"  ❌ {e}")
        print(f"  💡 提示: {e.hint}")

    # 4. 完整的错误处理架构
    print(f"\n{'━' * 70}")
    print("📋 场景四: 完整错误处理架构")
    print(f"{'━' * 70}")

    handler = ErrorHandler(max_retries=3)
    monitor = ErrorMonitor()

    test_cases = [
        ("search_order", {"order_id": "#12345"}),
        ("search_order", {"order_id": ""}),
        ("search_order", {"order_id": "#67890"}),
    ]

    for name, args in test_cases:
        print(f"\n  执行: {name}({args})")
        result = handler.execute(name, args)

        if result["success"]:
            print(f"  ✅ 成功: 尝试 {result['attempt']} 次")
        else:
            print(f"  ❌ 错误类型: {result.get('error_type', 'unknown')}")
            print(f"     消息: {result.get('message', '')}")
            if result.get("hint"):
                print(f"     💡 {result['hint']}")
            monitor.record(result)

    # 错误统计
    print(f"\n{'━' * 70}")
    print("📋 场景五: 错误监控统计")
    print(f"{'━' * 70}")
    summary = monitor.summary()
    print(f"\n  错误统计:")
    for error_type, count in summary.items():
        print(f"    {error_type}: {count} 次")
    print(f"  总错误数: {sum(summary.values())}")

    # 总结
    print(f"\n{'━' * 70}")
    print("  运行总结")
    print(f"{'━' * 70}")
    print("""
错误处理的核心策略:

  1. 重试 (指数退避)
     适用: 超时、临时性错误
     策略: 每次等待时间翻倍 (0.5s → 1s → 2s)

  2. 降级 (备选工具)
     适用: 主工具失败
     策略: 主 → 缓存 → 备份 → 友好提示

  3. 参数错误 → 直接返回，让 LLM 修正
  4. 业务错误 → 返回结构化错误信息 + 提示
  5. 错误监控 → 统计 + 告警

关键原则:
  ✅ 临时错误 → 重试
  ✅ 业务错误 → 友好提示
  ✅ 所有错误 → 记录日志
  ❌ 不要把原始错误直接抛给用户
""")
    print(f"💡 下一步: 运行 05-enterprise-tool-system.py 学习企业级工具系统")


if __name__ == "__main__":
    main()
