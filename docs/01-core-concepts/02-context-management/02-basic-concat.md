# 方案一：简单拼接

> 最朴素的方案 —— 把所有历史对话拼在一起。

---

## 核心思想

简单拼接（Basic Concatenation）是最直观的上下文管理方式：把所有的对话历史按顺序拼接成一个列表，每次调用 LLM 时都包含完整的历史。

```
messages = [system] + [history_1] + [history_2] + ... + [history_n] + [current_question]
```

## 代码实现

```python
--8<-- "code/01-core-concepts/02-context-management/01-basic-concat.py"
```

运行这段代码：

```bash
python code/01-core-concepts/02-context-management/01-basic-concat.py
```

**运行输出**：

```
=== 简单拼接上下文管理 ===

用户: 我的订单 #12345 什么时候发货？
助手: 您的订单 #12345 已于 3月15日发货，预计3月18日送达。

用户: 收货地址是哪里？
助手: 您的收货地址是：北京市朝阳区建国路88号。

... (共10轮对话) ...

第10轮对话后，消息列表长度: 11 (1 system + 10 history)
Token 估算: 系统提示(50) + 历史(约300) = 约350 Token
```

## 优点

✅ **实现简单** —— 不到 30 行代码就能实现

✅ **信息完整** —— 没有任何信息丢失

✅ **适合原型** —— 快速验证概念时非常方便

## 缺点

❌ **无限制增长** —— 对话越长，消息列表越大

❌ **Token 超限** —— 超出模型上下文窗口时直接报错

❌ **成本线性增长** —— 每次调用的成本随历史长度线性增加

❌ **性能下降** —— 长上下文中模型容易"迷失"

## 什么时候会超限？

```python
# 模拟 Token 消耗
def estimate_tokens(messages):
    total = 0
    for msg in messages:
        total += len(msg["content"]) * 2  # 中文: 约2 token/字
    return total

# 对话轮数与 Token 消耗
conversation_length = 50     # 50轮对话
tokens_per_turn = 150       # 每轮约150 Token
system_prompt_tokens = 500  # 系统提示

total_tokens = system_prompt_tokens + conversation_length * tokens_per_turn
# = 500 + 50 * 150 = 8,000 Token  ← 刚好到 GPT-4 的极限
```

## 适用场景

| 场景 | 是否适合 | 原因 |
|:--|:--:|:--|
| 概念验证 (PoC) | ✅ | 快速实现，展示效果 |
| 短对话 (<= 10轮) | ✅ | Token 消耗可控 |
| 长对话 (>= 50轮) | ❌ | Token 超限风险高 |
| 企业生产环境 | ❌ | 不可控，不可扩展 |

## 从简单拼接我们能学到什么？

虽然简单拼接不适合生产环境，但它揭示了一个核心洞察：

!!! tip "上下文管理的本质 = 在"信息完整性"和"资源限制"之间做取舍"

简单拼接选择了**完整保留所有信息**，代价是**资源不受控**。接下来的方案都在这个天平上寻找更好的平衡点。

## 思考题

1. 如果简单拼接遇到 Token 超限，最简单的降级策略是什么？
2. 在什么场景下，简单拼接反而是最佳选择？

**下一步**：学习更实用的 [滑动窗口策略](03-sliding-window.md)。
