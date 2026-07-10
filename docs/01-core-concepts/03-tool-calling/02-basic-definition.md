# 工具定义与基本调用

> 如何定义工具、描述工具、让 LLM 调用工具。

---

## 核心概念

工具调用（Function Calling）的核心流程是：

```
1. 定义工具 → 2. 描述给 LLM → 3. LLM 决定调用 → 4. 执行工具 → 5. 返回结果
```

### 1. 工具定义

每个工具需要三个核心要素：

```python
# 工具的"身份证"
tool_definition = {
    "name": "search_order",           # 工具名称
    "description": "查询订单信息",     # 功能描述（LLM 根据这个决定是否调用）
    "parameters": {                   # 参数定义（JSON Schema 格式）
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "订单号"
            }
        },
        "required": ["order_id"]
    }
}
```

### 2. 把工具描述传给 LLM

在调用 LLM 时，把工具定义作为参数传入：

```python
response = client.chat.completions.create(
    model="gpt-4",
    messages=[...],
    tools=[tool_definition],  # 工具定义
)
```

### 3. LLM 决定是否调用

LLM 会分析用户输入，如果认为需要工具，返回一个**工具调用请求**：

```python
# LLM 返回的 tool_calls
tool_calls = [
    {
        "id": "call_abc123",
        "function": {
            "name": "search_order",
            "arguments": '{"order_id": "12345"}'
        }
    }
]
```

### 4. 执行工具

Agent 解析 LLM 的请求，执行对应的函数：

```python
def search_order(order_id: str) -> dict:
    # 实际查询数据库或 API
    return {"status": "shipped", "order_id": order_id}

# 执行
for call in tool_calls:
    func_name = call["function"]["name"]
    args = json.loads(call["function"]["arguments"])
    result = globals()[func_name](**args)
```

### 5. 返回结果给 LLM

把工具执行结果作为新消息传回给 LLM：

```python
messages.append({
    "role": "tool",
    "tool_call_id": call["id"],
    "content": json.dumps(result)
})

# LLM 根据工具结果生成最终回复
final_response = client.chat.completions.create(
    model="gpt-4",
    messages=messages,
)
```

## 完整交互流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as Agent
    participant L as LLM
    participant T as 工具

    U->>A: 查询订单 #12345
    A->>L: 系统提示 + 用户问题 + 工具定义
    L-->>A: tool_call: search_order(id="12345")
    A->>T: 执行 search_order
    T-->>A: {status: "shipped"}
    A->>L: tool_result + 原始对话
    L-->>A: 您的订单已发货...
    A-->>U: 您的订单已发货...
```

## 关键设计原则

### 1. 描述要清晰

工具描述是 LLM 决定是否调用的关键：

```python
# ❌ 不好的描述
{"description": "查询订单"}

# ✅ 好的描述
{"description": "根据订单号查询订单的完整信息，包括状态、物流、金额等。当用户询问订单状态时使用此工具。"}
```

### 2. 参数名要有意义

```python
# ❌ 不好的参数名
{"properties": {"a": {"type": "string"}}}

# ✅ 好的参数名
{"properties": {"order_id": {"type": "string", "description": "订单号，格式如 #12345"}}}
```

### 3. 返回结构要规范

```python
# ❌ 不规范的返回
"已发货"

# ✅ 规范的返回（结构化）
{
    "success": True,
    "data": {
        "order_id": "#12345",
        "status": "shipped",
        "tracking": "SF1234567890"
    },
    "error": None
}
```

## 工具描述的最佳实践

```python
# 好的工具描述示例
tools = [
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
                        "description": "城市名称，如 北京、上海、广州"
                    },
                    "unit": {
                        "type": "string",
                        "enum": ["celsius", "fahrenheit"],
                        "description": "温度单位（可选，默认摄氏度）"
                    }
                },
                "required": ["city"]
            }
        }
    }
]
```

## 代码示例

运行以下代码观察工具调用的完整流程：

```bash
python code/01-core-concepts/03-tool-calling/01-basic-tool-call.py
```

代码演示了：
1. 如何定义工具函数
2. 如何构建工具描述
3. 如何让 LLM 决定调用工具
4. 如何执行工具并返回结果

## 小结

- 工具定义包含名称、描述、参数三个要素
- LLM 根据用户输入和工具描述决定是否调用工具
- Agent 负责解析 LLM 的调用请求并执行实际函数
- 工具返回结果被传回 LLM 用于生成最终回复
- 清晰的工具描述和规范的返回结构至关重要

**下一步**：学习如何用 [工具注册中心](03-tool-registry.md) 集中管理所有工具。
