"""
工具调用 - 方案五：企业级工具系统
================================
综合所有知识点的企业级工具系统。

包含:
  1. 工具注册中心（集中管理）
  2. 多工具编排（顺序/并行/条件）
  3. 错误处理（重试/降级）
  4. 安全与权限（角色控制）
  5. 动态工具选择（按需加载）
  6. 操作审计（日志记录）
  7. 工具使用监控

运行方式:
  python 05-enterprise-tool-system.py
"""

import json
import time
import re
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict


# ============================================================
# 1. 基础工具函数
# ============================================================

def search_order(order_id: str) -> dict:
    """查询订单"""
    orders = {
        "#12345": {"status": "shipped", "tracking": "SF123456", "product": "耳机", "amount": 299.00},
        "#67890": {"status": "processing", "tracking": None, "product": "键盘", "amount": 599.00},
    }
    return orders.get(order_id, {"error": f"未找到订单 {order_id}"})


def get_weather(city: str) -> dict:
    """获取天气"""
    data = {"北京": {"temp": 22, "cond": "晴"}, "上海": {"temp": 26, "cond": "多云"}}
    return data.get(city, {"error": f"未找到城市 {city}"})


def calculate(expr: str) -> dict:
    """计算"""
    if not re.match(r'^[\d\s+\-*/().]+$', expr):
        return {"error": "非法表达式"}
    try:
        return {"result": eval(expr)}
    except Exception as e:
        return {"error": str(e)}


def send_email(to: str, subject: str, body: str) -> dict:
    """发送邮件"""
    return {"sent": True, "message_id": f"msg_{hash(to + subject) % 10000:04d}"}


# ============================================================
# 2. 权限模型
# ============================================================

class Role(Enum):
    READONLY = "readonly"
    USER = "user"
    ADMIN = "admin"
    SUPERADMIN = "superadmin"


ROLE_LEVEL = {
    Role.READONLY: 0,
    Role.USER: 1,
    Role.ADMIN: 2,
    Role.SUPERADMIN: 3,
}


class PermissionManager:
    """权限管理器"""

    def __init__(self):
        self.tool_permissions = {
            "search_order": Role.READONLY,
            "get_weather": Role.READONLY,
            "calculate": Role.USER,
            "send_email": Role.ADMIN,
        }

    def check(self, user_role: Role, tool_name: str) -> bool:
        if tool_name not in self.tool_permissions:
            return False
        required = self.tool_permissions[tool_name]
        return ROLE_LEVEL[user_role] >= ROLE_LEVEL[required]


# ============================================================
# 3. 工具注册中心
# ============================================================

@dataclass
class ToolDef:
    name: str
    description: str
    func: callable
    parameters: dict
    keywords: list[str] = field(default_factory=list)
    call_count: int = 0
    error_count: int = 0


class ToolRegistry:
    """工具注册中心"""

    def __init__(self):
        self._tools: dict[str, ToolDef] = {}

    def register(self, func, name=None, description=None, parameters=None, keywords=None):
        tool_name = name or func.__name__
        self._tools[tool_name] = ToolDef(
            name=tool_name,
            description=description or func.__doc__ or "",
            func=func,
            parameters=parameters or self._auto_params(func),
            keywords=keywords or [],
        )

    def get(self, name: str) -> ToolDef | None:
        return self._tools.get(name)

    def get_schemas(self, names: list[str] | None = None) -> list[dict]:
        if names:
            tools = [self._tools[n] for n in names if n in self._tools]
        else:
            tools = list(self._tools.values())
        return [{
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        } for t in tools]

    def _auto_params(self, func) -> dict:
        import inspect
        sig = inspect.signature(func)
        props, required = {}, []
        for n, p in sig.parameters.items():
            if n == "self":
                continue
            props[n] = {"type": "string", "description": f"参数 {n}"}
            if p.default is inspect.Parameter.empty:
                required.append(n)
        return {"type": "object", "properties": props, "required": required}


# ============================================================
# 4. 动态工具选择
# ============================================================

class ToolSelector:
    """动态工具选择器"""

    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def select(self, user_input: str, max_tools: int = 5) -> list[str]:
        """根据用户输入选择最相关的工具"""
        scored = []
        for name, tool in self.registry._tools.items():
            score = 0
            inp = user_input.lower()
            for kw in tool.keywords:
                if kw.lower() in inp:
                    score += 2
            for word in inp.split():
                if word in tool.description.lower():
                    score += 1
            if score > 0:
                scored.append((score, name))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [n for _, n in scored[:max_tools]]


# ============================================================
# 5. 错误处理器
# ============================================================

class ErrorHandler:
    """错误处理（重试 + 降级）"""

    def __init__(self, max_retries: int = 2):
        self.max_retries = max_retries
        self.stats = defaultdict(int)

    def execute(self, func, *args, **kwargs) -> dict:
        last_err = None
        for attempt in range(self.max_retries):
            try:
                result = func(*args, **kwargs)
                if isinstance(result, dict) and "error" in result:
                    self.stats["business_error"] += 1
                    return {"success": False, "error": result["error"]}
                return {"success": True, "result": result}
            except Exception as e:
                last_err = str(e)
                self.stats["exception"] += 1
                if attempt < self.max_retries - 1:
                    time.sleep(0.2 * (2 ** attempt))
                    continue
        return {"success": False, "error": last_err, "hint": "系统暂时不可用"}


# ============================================================
# 6. 审计日志
# ============================================================

class AuditLogger:
    """审计日志"""

    def __init__(self):
        self.logs: list[dict] = []

    def log(self, user: str, role: str, tool: str, args: dict, result: dict):
        self.logs.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "user": user,
            "role": role,
            "tool": tool,
            "args": self._mask(args),
            "success": result.get("success", False),
        })

    def _mask(self, args: dict) -> dict:
        sensitive = {"password", "token", "secret", "api_key"}
        return {k: "****" if any(s in k.lower() for s in sensitive) else v for k, v in args.items()}

    def summary(self) -> list[dict]:
        return self.logs[-10:]  # 最近 10 条


# ============================================================
# 7. 企业级工具执行器
# ============================================================

class EnterpriseToolExecutor:
    """
    企业级工具执行器

    每次工具调用都经过:
    1. 动态工具选择
    2. 权限检查
    3. 错误处理 (重试)
    4. 执行
    5. 审计日志
    6. 统计更新
    """

    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.selector = ToolSelector(registry)
        self.permissions = PermissionManager()
        self.error_handler = ErrorHandler(max_retries=2)
        self.audit = AuditLogger()
        self.total_calls = 0
        self.total_errors = 0

    def select_tools(self, user_input: str) -> list[str]:
        """动态选择工具"""
        return self.selector.select(user_input)

    def execute(self, user: str, role: Role, tool_name: str, args: dict) -> dict:
        """执行工具（带安全/审计/错误处理）"""
        self.total_calls += 1

        # 1. 权限检查
        if not self.permissions.check(role, tool_name):
            result = {"success": False, "error": f"权限不足: {role.value} 无法调用 {tool_name}"}
            self.total_errors += 1
            self.audit.log(user, role.value, tool_name, args, result)
            return result

        # 2. 获取工具
        tool = self.registry.get(tool_name)
        if not tool:
            result = {"success": False, "error": f"未知工具: {tool_name}"}
            self.total_errors += 1
            self.audit.log(user, role.value, tool_name, args, result)
            return result

        # 3. 执行（带错误处理）
        result = self.error_handler.execute(tool.func, **args)

        # 4. 更新统计
        if result["success"]:
            tool.call_count += 1
        else:
            tool.error_count += 1
            self.total_errors += 1

        # 5. 审计日志
        self.audit.log(user, role.value, tool_name, args, result)

        return result

    def stats(self) -> dict:
        """统计信息"""
        return {
            "total_calls": self.total_calls,
            "total_errors": self.total_errors,
            "error_rate": f"{round(self.total_errors / max(self.total_calls, 1) * 100, 1)}%",
            "error_stats": dict(self.error_handler.stats),
            "tools": {n: {"calls": t.call_count, "errors": t.error_count}
                      for n, t in self.registry._tools.items()},
        }


# ============================================================
# 初始化系统
# ============================================================

def setup_system() -> EnterpriseToolExecutor:
    """初始化企业级工具系统"""
    registry = ToolRegistry()

    # 注册工具
    registry.register(
        search_order,
        name="search_order",
        description="根据订单号查询订单的完整信息",
        keywords=["订单", "order", "物流", "发货"],
    )
    registry.register(
        get_weather,
        name="get_weather",
        description="获取指定城市的当前天气信息",
        keywords=["天气", "温度", "下雨", "晴"],
    )
    registry.register(
        calculate,
        name="calculate",
        description="执行数学计算",
        keywords=["计算", "算", "加", "减", "乘", "除"],
    )
    registry.register(
        send_email,
        name="send_email",
        description="发送邮件给指定收件人",
        keywords=["邮件", "email", "发送", "通知"],
    )

    return EnterpriseToolExecutor(registry)


# ============================================================
# 演示
# ============================================================

def main():
    print("=" * 70)
    print("  工具调用 —— 方案五：企业级工具系统")
    print("=" * 70)

    # 初始化
    executor = setup_system()

    print("\n📋 注册的工具:")
    for name, tool in executor.registry._tools.items():
        print(f"  🔧 {name:<15} {tool.description}")

    print(f"\n{'━' * 70}")
    print("📋 场景一: 动态工具选择 + 权限控制 + 审计")
    print(f"{'━' * 70}")

    # 模拟多个用户请求
    requests = [
        ("alice", Role.READONLY, "帮我查一下订单 #12345"),
        ("alice", Role.READONLY, "北京今天天气怎么样？"),
        ("bob", Role.USER, "计算 12345 * 67890"),
        ("bob", Role.USER, "帮我发邮件通知客户"),
        ("charlie", Role.ADMIN, "发邮件给 user@example.com 说订单已发货"),
    ]

    for user, role, request in requests:
        print(f"\n  👤 {user} [{role.value}] 说: \"{request}\"")

        # 动态选择工具
        selected = executor.select_tools(request)
        print(f"     🎯 动态选择: {selected}")

        # 模拟执行（这里简化：只取第一个匹配的工具）
        if selected:
            tool_name = selected[0]
            # 模拟参数
            args = {}
            if "订单" in request:
                args = {"order_id": "#12345"}
            elif "天气" in request:
                args = {"city": "北京"}
            elif "计算" in request:
                args = {"expr": "12345 * 67890"}
            elif "邮件" in request or "发" in request:
                args = {"to": "user@example.com", "subject": "通知", "body": "订单已发货"}

            result = executor.execute(user, role, tool_name, args)
            status = "✅" if result["success"] else "❌"
            print(f"     {status} 结果: {result.get('result', result.get('error'))}")

    # 审计日志
    print(f"\n{'━' * 70}")
    print("📋 场景二: 审计日志")
    print(f"{'━' * 70}")
    for log in executor.audit.summary():
        print(f"  [{log['time']}] {log['user']}({log['role']}) → {log['tool']}({log['args']}) {'✅' if log['success'] else '❌'}")

    # 统计信息
    print(f"\n{'━' * 70}")
    print("📋 场景三: 统计信息")
    print(f"{'━' * 70}")
    stats = executor.stats()
    print(f"  总调用: {stats['total_calls']}")
    print(f"  总错误: {stats['total_errors']}")
    print(f"  错误率: {stats['error_rate']}")
    for name, s in stats["tools"].items():
        print(f"  🔧 {name}: 调用 {s['calls']} 次, 错误 {s['errors']} 次")

    # 总结
    print(f"\n{'━' * 70}")
    print("  运行总结")
    print(f"{'━' * 70}")
    print("""
企业级工具系统的完整流程:

  用户请求
    ↓
  1. 动态工具选择 (ToolSelector)
     → 根据用户输入选择最相关的 3-5 个工具
    ↓
  2. 权限检查 (PermissionManager)
     → readonly/user/admin 不同角色不同权限
    ↓
  3. 错误处理 (ErrorHandler)
     → 临时错误重试, 业务错误返回友好提示
    ↓
  4. 工具执行 (ToolRegistry)
     → 调用对应的 Python 函数
    ↓
  5. 审计日志 (AuditLogger)
     → 记录谁在什么时候调用了什么工具
    ↓
  6. 统计更新
     → 调用次数/错误次数/错误率

✅ 动态选择 → 节省 Token
✅ 权限控制 → 安全可靠
✅ 错误处理 → 稳定健壮
✅ 审计日志 → 可追溯
✅ 统计监控 → 可观测
""")
    print(f"💡 工具调用章节已全部完成！下一章: 记忆管理")


if __name__ == "__main__":
    main()
