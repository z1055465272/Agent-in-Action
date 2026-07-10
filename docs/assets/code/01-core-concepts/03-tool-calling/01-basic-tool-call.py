"""
工具调用 - 方案一：基本工具定义和调用
======================================
演示如何定义工具、描述工具、让 LLM 决定调用工具、执行工具并返回结果。

核心流程:
  1. 定义工具函数
  2. 构建工具描述 (JSON Schema)
  3. 模拟 LLM 决定是否调用工具
  4. 执行工具
  5. 返回结果

运行方式:
  python 01-basic-tool-call.py
"""

import json
import re


# ============================================================
# 1. 定义工具函数（实际执行逻辑）
# ============================================================

def search_order(order_id: str) -> dict:
    """查询订单信息"""
    # 模拟数据库
    orders = {
        "#12345": {
            "order_id": "#12345",
            "status": "shipped",
            "product": "无线蓝牙耳机",
            "amount": 299.00,
            "tracking": "SF1234567890",
            "address": "北京市朝阳区建国路88号",
        },
        "#67890": {
            "order_id": "#67890",
            "status": "processing",
            "product": "机械键盘",
            "amount": 599.00,
            "tracking": None,
            "address": "上海市浦东新区陆家嘴环路1000号",
        },
    }
    return orders.get(order_id, {"error": f"未找到订单 {order_id}"})


def get_weather(city: str, unit: str = "celsius") -> dict:
    """获取天气信息"""
    weather_data = {
        "北京": {"temperature": 22, "condition": "晴", "humidity": 45},
        "上海": {"temperature": 26, "condition": "多云", "humidity": 65},
        "广州": {"temperature": 30, "condition": "阵雨", "humidity": 80},
        "深圳": {"temperature": 28, "condition": "晴", "humidity": 70},
    }
    data = weather_data.get(city, {"error": f"未找到城市 {city}"})
    if "temperature" in data and unit == "fahrenheit":
        data["temperature"] = round(data["temperature"] * 9 / 5 + 32)
    return data


def calculate(expression: str) -> dict:
    """执行数学计算"""
    try:
        # 安全计算：只允许数字和运算符
        safe_pattern = r'^[\d\s\+\-\*\/\(\)\.]+$'
        if not re.match(safe_pattern, expression):
            return {"error": "表达式包含非法字符", "expression": expression}
        result = eval(expression)
        return {"expression": expression, "result": result}
    except Exception as e:
        return {"error": f"计算错误: {str(e)}", "expression": expression}


# ============================================================
# 2. 工具描述（给 LLM 的 Schema）
# ============================================================

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_order",
            "description": "根据订单号查询订单的完整信息，包括状态、物流、金额等。当用户询问订单状态时使用此工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单号，格式如 #12345",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的当前天气信息。当用户询问天气时使用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如 北京、上海、广州",
                    },
                    "unit": {
                        "type": "string",
                        "enum": ["celsius", "fahrenheit"],
                        "description": "温度单位（可选，默认摄氏度）",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "执行数学计算。当用户要求计算时使用此工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，如 12345 * 67890",
                    }
                },
                "required": ["expression"],
            },
        },
    },
]


# ============================================================
# 3. 模拟 LLM 调用（模拟 LLM 决定是否调用工具）
# ============================================================

# 工具名称到函数的映射
TOOL_FUNCTIONS = {
    "search_order": search_order,
    "get_weather": get_weather,
    "calculate": calculate,
}


def simulate_llm_decision(user_input: str) -> list[dict]:
    """
    模拟 LLM 的 tool_calls 决策。

    在真实的 LLM 调用中，这是模型返回的 tool_calls。
    这里我们用规则模拟：
    - 包含"订单"/"order" → 调用 search_order
    - 包含"天气" → 调用 get_weather
    - 包含"计算"/"算" → 调用 calculate
    """
    tool_calls = []

    if "订单" in user_input or "order" in user_input.lower():
        # 提取订单号
        order_match = re.search(r'#?(\d{5,})', user_input)
        order_id = f"#{order_match.group(1)}" if order_match else "#12345"
        tool_calls.append({
            "id": "call_sim_001",
            "type": "function",
            "function": {
                "name": "search_order",
                "arguments": json.dumps({"order_id": order_id}),
            },
        })

    if "天气" in user_input:
        # 提取城市
        cities = ["北京", "上海", "广州", "深圳"]
        city = next((c for c in cities if c in user_input), "北京")
        unit = "fahrenheit" if "华氏" in user_input else "celsius"
        tool_calls.append({
            "id": "call_sim_002",
            "type": "function",
            "function": {
                "name": "get_weather",
                "arguments": json.dumps({"city": city, "unit": unit}),
            },
        })

    if "计算" in user_input or "算" in user_input or any(op in user_input for op in ["+", "-", "*", "/", "×", "÷"]):
        # 提取表达式
        expr = user_input.replace("×", "*").replace("÷", "/").replace(" ", "")
        # 提取数字和运算符
        expr_match = re.search(r'[\d\+\-\*\/\(\)\.]+', expr)
        if expr_match:
            tool_calls.append({
                "id": "call_sim_003",
                "type": "function",
                "function": {
                    "name": "calculate",
                    "arguments": json.dumps({"expression": expr_match.group()}),
                },
            })

    return tool_calls


def simulate_llm_final_response(user_input: str, tool_results: list[dict]) -> str:
    """模拟 LLM 根据工具结果生成最终回复"""
    lines = [f"用户问题: {user_input}\n"]

    for result in tool_results:
        data = result["result"]
        if "order_id" in data:
            status_text = {
                "shipped": "已发货",
                "processing": "处理中",
                "delivered": "已送达",
            }.get(data.get("status"), data.get("status"))
            lines.append(f"📦 订单 {data['order_id']}: {status_text}")
            if data.get("tracking"):
                lines.append(f"   物流单号: {data['tracking']}")
            lines.append(f"   商品: {data.get('product', 'N/A')}")
            lines.append(f"   金额: ¥{data.get('amount', 0):.2f}")

        elif "temperature" in data:
            unit = "°F" if result["tool_name"] == "get_weather" and "fahrenheit" in str(result) else "°C"
            lines.append(f"🌤️  {result.get('city', '')}天气: {data['temperature']}{unit}, {data['condition']}")

        elif "result" in data:
            lines.append(f"🧮 计算结果: {data['expression']} = {data['result']}")

        elif "error" in data:
            lines.append(f"❌ 错误: {data['error']}")

    return "\n".join(lines)


# ============================================================
# 4. 运行演示
# ============================================================

def main():
    print("=" * 70)
    print("  工具调用 —— 方案一：基本工具定义和调用")
    print("=" * 70)

    print("\n可用工具:")
    for tool in TOOL_DEFINITIONS:
        func = tool["function"]
        params = func["parameters"]["properties"]
        param_desc = ", ".join(f"{k}: {v['description']}" for k, v in params.items())
        print(f"  🔧 {func['name']}: {func['description']}")
        print(f"     参数: {param_desc}")
    print()

    # 测试用例
    test_cases = [
        "帮我查一下订单 #12345 的状态",
        "北京今天天气怎么样？",
        "计算 12345 × 67890 等于多少",
        "帮我查一下订单 #67890，然后告诉我上海的天气",
        "计算 3.14159 × 100 的结果",
    ]

    for i, user_input in enumerate(test_cases, 1):
        print(f"\n{'─' * 70}")
        print(f"案例 {i}: {user_input}")
        print(f"{'─' * 70}")

        # Step 1: LLM 决定是否调用工具
        tool_calls = simulate_llm_decision(user_input)

        if not tool_calls:
            print("❌ LLM 决定不调用工具，直接回复")
            continue

        # Step 2: 执行每个工具
        tool_results = []
        for call in tool_calls:
            func_name = call["function"]["name"]
            arguments = json.loads(call["function"]["arguments"])

            print(f"\n  📞 LLM 要求调用: {func_name}({arguments})")

            if func_name in TOOL_FUNCTIONS:
                result = TOOL_FUNCTIONS[func_name](**arguments)
                print(f"  ✅ 工具返回: {json.dumps(result, ensure_ascii=False)}")
                tool_results.append({
                    "tool_name": func_name,
                    "result": result,
                    **arguments,
                })
            else:
                print(f"  ❌ 未知工具: {func_name}")

        # Step 3: LLM 根据工具结果生成回复
        print(f"\n  📝 LLM 生成的回复:")
        response = simulate_llm_final_response(user_input, tool_results)
        print(f"     {response}")

    # 总结
    print(f"\n{'=' * 70}")
    print("  运行总结")
    print(f"{'=' * 70}")
    print("""
工具调用的完整流程:
  1. 定义工具函数 (Python 函数)
  2. 构建工具描述 (JSON Schema 格式)
  3. 传给 LLM (LLM 分析用户输入，决定是否调用)
  4. LLM 返回 tool_calls (指定工具名和参数)
  5. Agent 执行工具 (调用对应的 Python 函数)
  6. 结果返回给 LLM (LLM 根据结果生成回复)

✅ 工具让 LLM 能获取实时数据、精确计算
✅ 工具让 LLM 从"只能说的鹦鹉"变成"能做的助手"
""")
    print(f"💡 下一步: 运行 02-tool-registry.py 学习工具注册中心")


if __name__ == "__main__":
    main()
