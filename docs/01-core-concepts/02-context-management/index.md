# 上下文管理

> **让 Agent 记住该记住的，忘掉该忘掉的。**

---

## 为什么上下文管理是 Agent 的核心？

如果说 LLM 是 Agent 的"大脑"，那么上下文（Context）就是大脑的"工作记忆"。每次 Agent 调用 LLM 时，都需要把当前相关的信息塞进一个有限的上下文窗口里。

但这里有一个根本性的矛盾：

!!! quote "LLM 的上下文窗口是有限的，而 Agent 可能需要处理无限长的交互历史。"

一个企业级 Agent 可能运行数小时、数天甚至数月，产生成千上万轮对话。把全部历史都塞进上下文既不现实也不经济。

## 从简单到企业级

本章将沿着一条"从简单到复杂"的路径，逐步深入上下文管理：

```mermaid
flowchart LR
    subgraph "方案演进"
        A[简单拼接] --> B[滑动窗口]
        B --> C[摘要压缩]
        C --> D[Token 预算]
        D --> E[混合策略]
    end

    style A fill:#e1f5fe
    style B fill:#b3e5fc
    style C fill:#81d4fa
    style D fill:#4fc3f7
    style E fill:#0288d1,color:#fff
```

| 方案 | 核心思想 | 复杂度 | 适用场景 |
|:--|:--|:--:|:--|
| [简单拼接](02-basic-concat.md) | 把所有历史拼接在一起 | ⭐ | 玩具/原型 |
| [滑动窗口](03-sliding-window.md) | 只保留最近的 N 轮对话 | ⭐⭐ | 简单对话 |
| [摘要压缩](04-summary-compression.md) | 对旧历史做摘要压缩 | ⭐⭐⭐ | 长对话 |
| [Token 预算](05-token-budget.md) | 结构化分配 Token 资源 | ⭐⭐⭐⭐ | 复杂 Agent |
| [混合策略](06-hybrid-strategy.md) | 组合多种策略动态管理 | ⭐⭐⭐⭐⭐ | **企业级** |

## 关键概念

在开始之前，先理解几个关键概念：

### Token
LLM 的输入输出基本单位。1 个汉字 ≈ 2-3 个 Token，1 个英文单词 ≈ 1-2 个 Token。

### 上下文窗口 (Context Window)
LLM 一次能处理的最大 Token 数。GPT-4 是 8K/32K/128K，Claude 3.5 是 200K。

### Token 预算 (Token Budget)
给上下文中不同部分分配的 Token 额度，如 System Prompt 占 20%，对话历史占 40% 等。

## 代码示例

本章每个方案都配有可运行的 Python 代码，位于：

```
code/01-core-concepts/02-context-management/
├── 01-basic-concat.py
├── 02-sliding-window.py
├── 03-summary-compression.py
├── 04-token-budget.py
└── 05-hybrid-strategy.py
```

运行方式：

```bash
cd agent-in-action
python code/01-core-concepts/02-context-management/01-basic-concat.py
```

准备好了吗？从 [LLM 的上下文限制](01-the-problem.md) 开始，理解为什么需要上下文管理。
