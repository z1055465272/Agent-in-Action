# 多工具编排

> 让多个工具协同工作，完成复杂任务。

---

## 为什么需要多工具编排？

单个工具只能完成简单的原子操作。真实世界的任务往往需要多个工具配合：

```
用户: "帮我查一下订单 #12345 的物流信息，如果已经发货就发邮件通知客户"
        │
        ├── 工具1: search_order → 查询订单状态
        ├── 工具2: get_tracking → 获取物流详情
        └── 工具3: send_email  → 发送通知邮件
```

## 三种编排模式

### 1. 顺序执行 (Sequential)

一个工具的输出作为下一个工具的输入：

```mermaid
flowchart LR
    A[search_order] --> B[get_tracking]
    B --> C[send_email]
```

```python
# 顺序编排
result_1 = execute("search_order", {"order_id": "#12345"})
# → {status: "shipped", tracking_id: "SF123456"}

result_2 = execute("get_tracking", {"tracking_id": result_1["tracking_id"]})
# → {location: "北京分拣中心", eta: "2024-03-18"}

result_3 = execute("send_email", {
    "to": "customer@example.com",
    "content": f"您的订单已到达{result_2['location']}"
})
```

**适用场景**：数据处理管道、有明确依赖链的任务。

### 2. 并行执行 (Parallel)

多个工具同时执行，互不依赖：

```mermaid
flowchart LR
    A[用户请求] --> B[search_order]
    A --> C[get_weather]
    A --> D[get_stock_price]
    B & C & D --> E[汇总结果]
```

```python
# 并行编排
import asyncio

async def parallel_execute():
    tasks = [
        execute_async("search_order", {"order_id": "#12345"}),
        execute_async("get_weather", {"city": "北京"}),
        execute_async("get_stock_price", {"symbol": "AAPL"}),
    ]
    results = await asyncio.gather(*tasks)
    return results
```

**适用场景**：信息聚合、仪表盘、多维度查询。

### 3. 条件执行 (Conditional)

根据条件决定执行哪个工具：

```mermaid
flowchart TD
    A[search_order] --> B{status == shipped?}
    B -->|是| C[send_email]
    B -->|否| D[update_order]
    C --> E[生成回复]
    D --> E
```

```python
# 条件编排
order = execute("search_order", {"order_id": "#12345"})

if order["status"] == "shipped":
    execute("send_email", {"to": order["customer_email"], "content": "已发货"})
    response = "已发送通知邮件"
else:
    execute("update_order", {"order_id": "#12345", "action": "expedite"})
    response = "已为您催单"
```

**适用场景**：业务流程、状态机、决策树。

## LLM 驱动的编排

在 Agent 场景中，LLM 本身负责决定编排逻辑：

```python
def agent_loop(user_input: str, max_steps: int = 5):
    """LLM 自主决定调用哪些工具、按什么顺序"""
    messages = [{"role": "user", "content": user_input}]

    for step in range(max_steps):
        # LLM 决定下一步
        response = llm_call(messages, tools=get_all_tools())

        if response.content:  # LLM 生成最终回复
            return response.content

        if response.tool_calls:  # LLM 要求调用工具
            for call in response.tool_calls:
                result = execute_tool(call)
                messages.append({
                    "role": "tool",
                    "content": json.dumps(result)
                })

    return "任务未能在规定步骤内完成"
```

## 编排模式的组合

真实场景中，三种模式常常组合使用：

```mermaid
flowchart TD
    subgraph "并行阶段"
        A[search_order #12345] --> D{已发货?}
        B[get_user_info] --> D
        C[get_weather] --> E[建议出行方式]
    end

    subgraph "条件分支"
        D -->|是| F[send_email]
        D -->|否| G[escalate]
    end

    subgraph "顺序阶段"
        F --> H[记录日志]
        G --> H
    end
```

## 步骤限制和防循环

Agent 可能陷入无限循环。需要设置保护机制：

```python
class StepLimiter:
    def __init__(self, max_steps: int = 10):
        self.max_steps = max_steps
        self.steps = 0
        self.tool_history = []

    def can_continue(self) -> bool:
        self.steps += 1
        if self.steps > self.max_steps:
            return False
        return True

    def is_looping(self, tool_name: str, args: dict) -> bool:
        """检测是否在重复调用同一个工具"""
        recent = self.tool_history[-5:]
        same_calls = [c for c in recent if c[0] == tool_name and c[1] == args]
        return len(same_calls) >= 3
```

## 代码示例

运行以下代码观察多工具编排的完整流程：

```bash
python code/01-core-concepts/03-tool-calling/03-multi-tool-orch.py
```

代码演示了：
1. 顺序执行：一个工具的输出作为下一个的输入
2. 并行执行：多个工具同时执行
3. 条件执行：根据工具结果决定分支
4. LLM 驱动的编排：LLM 自主决定调用顺序
5. 步骤限制和循环检测

## 小结

- 三种基本编排模式：顺序、并行、条件
- 真实场景中通常组合使用多种模式
- LLM 驱动的编排让 Agent 自主决定调用逻辑
- 必须设置步骤限制和循环检测保护机制
- 编排逻辑需要良好的日志记录用于调试

**下一步**：学习 [错误处理](05-error-handling.md) —— 工具失败时怎么办。
