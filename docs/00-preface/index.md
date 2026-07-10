# 什么是 AI Agent？

> 一个能**感知环境、自主决策、执行行动**的智能体。

---

## 从 LLM 到 Agent

大多数人第一次接触 AI Agent 是通过 ChatGPT 这样的对话产品。但 **LLM（大语言模型）** 和 **Agent** 之间有一个关键的区别：

```mermaid
flowchart LR
    subgraph LLM
        A[用户输入] --> B[LLM 生成回复]
        B --> C[返回文本]
    end

    subgraph Agent
        D[用户输入] --> E[LLM 推理]
        E --> F{需要工具?}
        F -->|是| G[调用工具]
        G --> H[获取结果]
        H --> E
        F -->|否| I[生成最终回复]
    end
```

| | LLM | Agent |
|:--|:--|:--|
| **能力** | 文本生成 | 感知 + 推理 + 行动 |
| **状态** | 无状态（每次独立） | 有状态（记忆/上下文） |
| **工具** | 无 | 可以调用 API、数据库、代码 |
| **自主性** | 被动响应 | 主动规划、执行 |
| **记忆** | 对话窗口 | 短期 + 长期记忆 |

## Agent 的核心能力

一个生产级 Agent 通常需要具备以下能力：

```mermaid
graph TB
    subgraph "Agent 核心能力"
        A[感知能力] --> B[推理/规划]
        B --> C[工具使用]
        B --> D[记忆管理]
        B --> E[自我反思]
        C --> F[执行行动]
        D --> F
        E --> B
    end

    style A fill:#e1f5fe
    style B fill:#fff3e0
    style C fill:#e8f5e9
    style D fill:#fce4ec
    style E fill:#f3e5f5
    style F fill:#fff9c4
```

### 1. 感知能力 (Perception)
理解用户输入、环境状态、工具返回结果。这通常由 LLM 提供。

### 2. 推理与规划 (Reasoning & Planning)
将复杂任务分解为可执行的步骤。例如：ReAct、Plan-and-Solve、Tree-of-Thought 等模式。

### 3. 工具使用 (Tool Use)
调用外部工具扩展能力边界：搜索引擎、数据库、API、代码执行器等。

### 4. 记忆管理 (Memory)
短期记忆（对话上下文）和长期记忆（向量数据库、知识图谱）的结合。

### 5. 自我反思 (Self-Reflection)
对自己的输出进行评估和修正，提高准确性和可靠性。

## Agent 的层次

根据自主性和复杂度，Agent 可以分为几个层次：

```
L5: 自主 Agent          ── 长期目标, 自我进化
L4: 多 Agent 系统       ── 协作/竞争多个 Agent
L3: 工具增强 Agent      ── 调用外部工具和 API
L2: 规划 Agent          ── 任务分解, 多步推理
L1: 对话 Agent          ── 简单的问答/对话
```

这个站点将从 **L2/L3** 开始，逐步深入到 **L4/L5** 的企业级实践。

## 这个站点覆盖什么？

```
核心概念 ── Agent 的每个关键技术点
    ↓
Agent 模式 ── 常见的设计模式和架构
    ↓
企业实践 ── 真实产品的落地案例
    ↓
工程化   ── 生产环境的可观测性/评估/优化
    ↓
进阶     ── 自定义框架和前沿探索
```

准备好了吗？从 [上下文管理](../01-core-concepts/02-context-management/index.md) 开始学习第一个核心技术点。
