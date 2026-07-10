# 方案四：Token 预算分配

> 给上下文的不同部分分配固定的 Token 额度，精细化管理每个部分。

---

## 核心思想

前三个方案都是"一刀切"的管理方式。Token 预算（Token Budget）的思路是：**把上下文视为一种资源，像做预算一样分配给不同的组成部分**。

```
总预算: 6000 Token
═══════════════════════════════════════════════════════

┌─ 系统提示 (固定) ────────────────┐  500 Token   (8.3%)
├─ 工具定义 (动态) ────────────────┤  1000 Token  (16.7%)
├─ 对话历史 ───────────────────────┤  3000 Token  (50%)
│  ├─ 摘要 (压缩) ─────────────────┤  1000 Token
│  ├─ 最近对话 (完整) ─────────────┤  1500 Token
│  └─ 关键信息 (固定保留) ─────────┤  500 Token
├─ 用户输入 (当前轮) ──────────────┤  500 Token   (8.3%)
├─ Agent 内部状态 ─────────────────┤  500 Token   (8.3%)
└─ 预留 (Buffer) ─────────────────┤  500 Token   (8.3%)
```

## 为什么需要 Token 预算？

在没有预算管理的情况下，各部分会互相争抢 Token：

```mermaid
flowchart LR
    subgraph "没有预算 → 混乱"
        A[系统提示膨胀] --> B[挤占历史空间]
        B --> C[历史过长]
        C --> D[超出窗口]
        D --> E[截断 → 信息丢失]
    end

    subgraph "有预算 → 有序"
        F[各部分固定额度] --> G[超限时优雅降级]
        G --> H[关键信息优先保留]
    end
```

## 核心组件

### 1. 预算分配器 (Budget Allocator)

```python
class TokenBudget:
    def __init__(self, total_budget: int):
        self.total_budget = total_budget
        self.budgets = {}  # section_name -> max_tokens
        self.used = {}     # section_name -> current_used
    
    def allocate(self, section: str, max_tokens: int):
        """为某个部分分配 Token 额度"""
        self.budgets[section] = max_tokens
        self.used[section] = 0
    
    def can_fit(self, section: str, tokens: int) -> bool:
        """检查某个部分是否能容纳 tokens"""
        return self.used.get(section, 0) + tokens <= self.budgets.get(section, 0)
    
    def add(self, section: str, tokens: int) -> bool:
        """尝试添加，如果超限返回 False"""
        if self.can_fit(section, tokens):
            self.used[section] += tokens
            return True
        return False
```

### 2. 优先级管理器 (Priority Manager)

不同部分有不同的优先级，当预算不足时，低优先级的内容先被压缩或丢弃：

```
优先级层级
═══════════════════════════════════════════════════════

P0 (最高)  系统提示、安全指令、输出格式
P1         当前用户输入、工具调用结果
P2         关键上下文 (订单号、用户ID、任务目标)
P3         最近对话历史 (完整保留)
P4         早期对话摘要
P5 (最低)  非关键对话、日志、调试信息
```

### 3. 动态调整器 (Dynamic Adjuster)

预算不是死的，可以根据实际情况动态调整：

```python
class DynamicBudget:
    def adjust(self, context: dict):
        """根据当前上下文动态调整预算"""
        if context["has_tools"]:
            # 有工具调用时，给工具定义更多预算
            self.budgets["tools"] = 2000
            self.budgets["history"] -= 500
        if context["task_complexity"] == "high":
            # 复杂任务需要更多推理空间
            self.budgets["reasoning"] = 1000
```

## 代码实现

```python
--8<-- "code/01-core-concepts/02-context-management/04-token-budget.py"
```

运行这段代码：

```bash
python code/01-core-concepts/02-context-management/04-token-budget.py
```

**运行输出**：

```
=== Token 预算上下文管理 ===

预算配置:
  系统提示:    500 Token (8.3%)
  工具定义:   1000 Token (16.7%)
  对话历史:   3000 Token (50.0%)
  当前输入:    500 Token (8.3%)
  内部状态:    500 Token (8.3%)
  预留缓冲:    500 Token (8.3%)
  总计:       6000 Token (100%)

--- 第 3 轮对话 ---
预算使用: 系统提示(500/500) + 工具(800/1000) + 历史(600/3000) + 输入(120/500) + 状态(200/500) = 2220/6000

--- 第 8 轮对话 ---
预算使用: 系统提示(500/500) + 工具(1000/1000) + 历史(2800/3000) + 输入(150/500) + 状态(300/500) = 4750/6000

--- 第 10 轮对话 ---
预算使用: 系统提示(500/500) + 工具(1000/1000) + 历史(3000/3000)[已满] + 输入(200/500) + 状态(400/500) = 5100/6000

对话历史预算已满，触发压缩策略！
压缩前: 3000 Token
压缩后: 1500 Token
释放: 1500 Token
```

## 优点

✅ **精细化管理** —— 每个部分有明确的 Token 额度

✅ **可预测性** —— Token 消耗上限是确定的

✅ **优先级保障** —— 关键信息不会被次要信息挤占

✅ **优雅降级** —— 预算超限时按优先级降级

✅ **可观测性** —— 每部分的 Token 使用情况清晰可见

## 缺点

❌ **配置复杂** —— 需要为每个场景调整预算分配

❌ **静态分配不够灵活** —— 固定预算可能不适合所有场景

❌ **管理开销** —— 需要维护预算状态

## 预算分配的最佳实践

### 初始推荐配置

```
总预算 (占模型窗口的 70-80%，留 20-30% 给输出)

系统提示:        10-15%
工具定义:        10-20%   (如果没有工具则为 0)
对话历史:        40-50%
  ├─ 摘要:       15-20%
  ├─ 最近对话:   20-25%
  └─ 关键信息:   5-10%
当前输入:        5-10%
内部状态:        5-10%
预留缓冲:        5-10%
```

### 动态调整策略

```python
def calculate_budget(model: str, has_tools: bool, task_type: str) -> dict:
    """根据模型和任务计算预算分配"""
    if model == "gpt-4":
        total = 7000  # 保留 1K 给输出
    elif model == "gpt-4-32k":
        total = 28000
    else:
        total = 6000
    
    budget = {
        "system": min(500, int(total * 0.1)),
        "history": int(total * 0.5),
        "input": int(total * 0.1),
        "reserved": int(total * 0.1),
    }
    
    if has_tools:
        budget["tools"] = int(total * 0.15)
        budget["history"] = int(total * 0.35)  # 给工具腾出空间
    else:
        budget["tools"] = 0
        budget["history"] = int(total * 0.5)
    
    if task_type == "coding":
        budget["system"] += 200  # 代码任务需要更多系统提示
    
    return budget
```

## 适用场景

| 场景 | 是否适合 | 原因 |
|:--|:--:|:--|
| 复杂 Agent 系统 | ✅ | 需要精细管理各部分 Token |
| 多工具 Agent | ✅ | 工具定义和调用结果需要预算 |
| 高并发生产环境 | ✅ | Token 消耗可预测，便于容量规划 |
| 简单对话系统 | ❌ | 过度设计，滑动窗口就够了 |
| 资源受限场景 | ✅ | 预算能确保 Token 不超限 |

## 从 Token 预算我们能学到什么？

Token 预算的核心洞察是：**上下文是一种稀缺资源，需要像管理资金一样管理它**。给每个部分分配额度、设置优先级、动态调整 —— 这些思路不仅适用于 Token 管理，也适用于 Agent 系统的其他资源管理。

## 思考题

1. 如果用户输入特别长（如粘贴了一整篇文章），预算应该如何调整？
2. 不同 LLM 模型（GPT-4 vs Claude vs Llama）的预算策略应该有什么区别？

**下一步**：学习集大成的 [混合策略](06-hybrid-strategy.md) —— 企业级上下文管理的最终方案。
