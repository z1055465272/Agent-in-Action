"""
工具调用 - 方案二：工具注册中心
================================
集中管理所有工具，统一注册、发现、调用。

核心功能:
  1. 注册工具（函数 + Schema）
  2. 按名称/分类查找工具
  3. 统一生成 LLM 可用的 Schema 列表
  4. 统一执行工具
  5. 统计工具使用情况

运行方式:
  python 02-tool-registry.py
"""

import json
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Callable, Optional


# ============================================================
# 工具分类
# ============================================================

class ToolCategory(Enum):
    RETRIEVAL = "retrieval"      # 信息检索
    COMPUTATION = "computation"  # 计算
    COMMUNICATION = "comm"       # 通信
    DATABASE = "database"        # 数据库操作
    SYSTEM = "system"            # 系统操作
    CUSTOM = "custom"            # 自定义


# ============================================================
# 工具定义
# ============================================================

@dataclass
class Tool:
    """工具的数据结构"""
    name: str
    description: str
    func: Callable
    parameters: dict
    category: ToolCategory = ToolCategory.CUSTOM
    keywords: list[str] = field(default_factory=list)
    call_count: int = 0
    error_count: int = 0
    total_duration: float = 0.0


# ============================================================
# 工具注册中心
# ============================================================

class ToolRegistry:
    """
    工具注册中心

    集中管理所有工具，提供注册、查找、执行、统计等功能。
    """

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    # ── 注册 ─────────────────────────────────────────────

    def register(
        self,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters: Optional[dict] = None,
        category: ToolCategory = ToolCategory.CUSTOM,
        keywords: Optional[list[str]] = None,
    ) -> str:
        """注册一个工具"""
        tool_name = name or func.__name__
        tool_desc = description or (func.__doc__ or "").strip()
        tool_params = parameters or self._auto_generate_params(func)

        if tool_name in self._tools:
            print(f"  ⚠️ 工具 '{tool_name}' 已存在，将被覆盖")

        self._tools[tool_name] = Tool(
            name=tool_name,
            description=tool_desc,
            func=func,
            parameters=tool_params,
            category=category,
            keywords=keywords or [tool_name],
        )
        return tool_name

    def register_many(self, tools: list[dict]) -> list[str]:
        """批量注册工具"""
        names = []
        for t in tools:
            name = self.register(
                func=t["func"],
                name=t.get("name"),
                description=t.get("description"),
                parameters=t.get("parameters"),
                category=t.get("category", ToolCategory.CUSTOM),
                keywords=t.get("keywords"),
            )
            names.append(name)
        return names

    # ── 查找 ─────────────────────────────────────────────

    def get(self, name: str) -> Optional[Tool]:
        """按名称获取工具"""
        return self._tools.get(name)

    def list_by_category(self, category: ToolCategory) -> list[Tool]:
        """按分类列出工具"""
        return [t for t in self._tools.values() if t.category == category]

    def search(self, keyword: str) -> list[Tool]:
        """按关键词搜索工具"""
        keyword = keyword.lower()
        results = []
        for tool in self._tools.values():
            if (keyword in tool.name.lower()
                    or keyword in tool.description.lower()
                    or any(keyword in kw.lower() for kw in tool.keywords)):
                results.append(tool)
        return results

    def get_all_schemas(self) -> list[dict]:
        """获取所有工具的 Schema（给 LLM 用）"""
        schemas = []
        for tool in self._tools.values():
            schemas.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            })
        return schemas

    def get_relevant_schemas(self, user_input: str, max_tools: int = 5) -> list[dict]:
        """根据用户输入，只返回最相关的工具 Schema"""
        scored = []
        for tool in self._tools.values():
            score = 0
            input_lower = user_input.lower()
            # 关键词匹配
            for kw in tool.keywords:
                if kw.lower() in input_lower:
                    score += 2
            # 描述匹配
            for word in input_lower.split():
                if word in tool.description.lower():
                    score += 1
            if score > 0:
                scored.append((score, tool))

        scored.sort(key=lambda x: x[0], reverse=True)
        selected = [t.schema for _, t in scored[:max_tools]]

        # 确保被选中的工具的 schema 是完整格式
        schemas = []
        for _, tool in scored[:max_tools]:
            schemas.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            })
        return schemas

    # ── 执行 ─────────────────────────────────────────────

    def execute(self, name: str, arguments: dict) -> dict:
        """执行指定工具"""
        tool = self.get(name)
        if not tool:
            return {"success": False, "error": f"未找到工具: {name}"}

        start = time.time()
        try:
            result = tool.func(**arguments)
            tool.call_count += 1
            tool.total_duration += time.time() - start
            return {"success": True, "result": result}
        except Exception as e:
            tool.error_count += 1
            tool.total_duration += time.time() - start
            return {"success": False, "error": str(e)}

    # ── 统计 ─────────────────────────────────────────────

    def stats(self) -> dict:
        """统计信息"""
        total_calls = sum(t.call_count for t in self._tools.values())
        total_errors = sum(t.error_count for t in self._tools.values())
        total_duration = sum(t.total_duration for t in self._tools.values())

        return {
            "total_tools": len(self._tools),
            "total_calls": total_calls,
            "total_errors": total_errors,
            "error_rate": round(total_errors / max(total_calls, 1) * 100, 2),
            "total_duration": round(total_duration, 3),
            "by_category": {
                cat.value: len(self.list_by_category(cat))
                for cat in ToolCategory
            },
            "tools": [
                {
                    "name": t.name,
                    "calls": t.call_count,
                    "errors": t.error_count,
                    "category": t.category.value,
                }
                for t in self._tools.values()
            ],
        }

    def _auto_generate_params(self, func: Callable) -> dict:
        """自动从函数签名生成参数 Schema（简化版）"""
        import inspect
        sig = inspect.signature(func)
        properties = {}
        required = []

        for name, param in sig.parameters.items():
            if name == "self":
                continue
            properties[name] = {
                "type": "string",
                "description": f"参数 {name}",
            }
            if param.default is inspect.Parameter.empty:
                required.append(name)

        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }


# ============================================================
# 工具函数定义
# ============================================================

def search_order(order_id: str) -> dict:
    """查询订单信息"""
    orders = {
        "#12345": {"status": "shipped", "tracking": "SF1234567890", "amount": 299.00},
        "#67890": {"status": "processing", "tracking": None, "amount": 599.00},
    }
    return orders.get(order_id, {"error": f"未找到订单 {order_id}"})


def get_weather(city: str, unit: str = "celsius") -> dict:
    """获取天气信息"""
    data = {"北京": {"temp": 22, "cond": "晴"}, "上海": {"temp": 26, "cond": "多云"}}
    result = data.get(city, {"error": f"未找到城市 {city}"})
    if "temp" in result and unit == "fahrenheit":
        result["temp"] = round(result["temp"] * 9 / 5 + 32)
    return result


def calculate(expression: str) -> dict:
    """执行数学计算"""
    import re
    if not re.match(r'^[\d\s+\-*/().]+$', expression):
        return {"error": "非法表达式"}
    try:
        return {"result": eval(expression)}
    except Exception as e:
        return {"error": str(e)}


def send_email(to: str, subject: str, body: str) -> dict:
    """发送邮件"""
    print(f"  📧 [模拟] 发送邮件到 {to}: {subject}")
    return {"sent": True, "message_id": f"msg_{hash(to + subject) % 10000:04d}"}


def query_database(sql: str) -> dict:
    """执行数据库查询"""
    print(f"  🗄️ [模拟] 执行 SQL: {sql}")
    return {"rows": [{"id": 1, "name": "示例数据"}], "row_count": 1}


# ============================================================
# 运行演示
# ============================================================

def main():
    print("=" * 70)
    print("  工具调用 —— 方案二：工具注册中心")
    print("=" * 70)

    # 创建注册中心
    registry = ToolRegistry()

    # 注册工具
    print("\n📝 注册工具...")
    registry.register(
        search_order,
        name="search_order",
        description="根据订单号查询订单的完整信息",
        parameters={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "订单号，如 #12345",
                }
            },
            "required": ["order_id"],
        },
        category=ToolCategory.RETRIEVAL,
        keywords=["订单", "order", "物流", "发货"],
    )

    registry.register(
        get_weather,
        name="get_weather",
        description="获取指定城市的当前天气信息",
        category=ToolCategory.RETRIEVAL,
        keywords=["天气", "温度", "下雨", "晴"],
    )

    registry.register(
        calculate,
        name="calculate",
        description="执行数学计算",
        category=ToolCategory.COMPUTATION,
        keywords=["计算", "算", "加", "减", "乘", "除"],
    )

    registry.register(
        send_email,
        name="send_email",
        description="发送邮件给指定收件人",
        category=ToolCategory.COMMUNICATION,
        keywords=["邮件", "email", "发送", "通知"],
    )

    registry.register(
        query_database,
        name="query_database",
        description="执行数据库查询",
        category=ToolCategory.DATABASE,
        keywords=["数据库", "sql", "查询", "数据"],
    )

    print(f"✅ 已注册 {len(registry._tools)} 个工具")

    # 展示所有工具
    print(f"\n{'─' * 70}")
    print("所有工具列表:")
    print(f"{'─' * 70}")
    for name, tool in registry._tools.items():
        print(f"  🔧 {name:<20} [{tool.category.value:<12}] {tool.description[:40]}")

    # 按分类查找
    print(f"\n{'─' * 70}")
    print("按分类查找 (信息检索):")
    print(f"{'─' * 70}")
    for tool in registry.list_by_category(ToolCategory.RETRIEVAL):
        print(f"  🔧 {tool.name}")

    # 搜索工具
    print(f"\n{'─' * 70}")
    print("搜索关键词 '邮件':")
    print(f"{'─' * 70}")
    for tool in registry.search("邮件"):
        print(f"  🔧 {tool.name}: {tool.description}")

    # 获取所有 Schema
    print(f"\n{'─' * 70}")
    print("所有工具的 Schema (给 LLM 用):")
    print(f"{'─' * 70}")
    schemas = registry.get_all_schemas()
    for schema in schemas:
        func = schema["function"]
        print(f"\n  {func['name']}:")
        print(f"    描述: {func['description']}")
        print(f"    参数: {list(func['parameters'].get('properties', {}).keys())}")

    # 动态工具选择
    print(f"\n{'─' * 70}")
    test_inputs = [
        "帮我查一下订单 #12345",
        "今天北京天气怎么样？",
        "计算 12345 * 67890",
        "发邮件通知客户",
    ]
    for user_input in test_inputs:
        relevant = registry.get_relevant_schemas(user_input, max_tools=3)
        names = [s["function"]["name"] for s in relevant]
        print(f"\n  用户输入: '{user_input}'")
        print(f"  选中的工具: {names}")

    # 执行工具
    print(f"\n{'─' * 70}")
    print("执行工具:")
    print(f"{'─' * 70}")

    test_calls = [
        ("search_order", {"order_id": "#12345"}),
        ("get_weather", {"city": "北京"}),
        ("calculate", {"expression": "12345 * 67890"}),
        ("send_email", {"to": "user@example.com", "subject": "测试", "body": "Hello"}),
        ("query_database", {"sql": "SELECT * FROM orders"}),
    ]

    for name, args in test_calls:
        print(f"\n  ▶️ 执行: {name}({args})")
        result = registry.execute(name, args)
        status = "✅" if result["success"] else "❌"
        print(f"  {status} 结果: {result}")

    # 统计信息
    print(f"\n{'─' * 70}")
    print("统计信息:")
    print(f"{'─' * 70}")
    stats = registry.stats()
    print(f"  工具总数: {stats['total_tools']}")
    print(f"  调用次数: {stats['total_calls']}")
    print(f"  错误次数: {stats['total_errors']}")
    print(f"  错误率: {stats['error_rate']}%")
    print(f"  总耗时: {stats['total_duration']}s")

    print(f"\n{'─' * 70}")
    print("  运行总结")
    print(f"{'─' * 70}")
    print("""
工具注册中心的核心功能:
  1. register()     → 注册工具
  2. get()          → 按名称获取
  3. search()       → 关键词搜索
  4. list_by_category() → 按分类查找
  5. get_all_schemas()  → 获取所有 Schema
  6. get_relevant_schemas() → 动态选择
  7. execute()      → 统一执行
  8. stats()        → 统计信息

✅ 集中管理，避免工具散落各处
✅ 动态选择，减少 Token 消耗
✅ 统一执行和监控
""")
    print(f"💡 下一步: 运行 03-multi-tool-orch.py 学习多工具编排")


if __name__ == "__main__":
    main()
