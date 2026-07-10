# 工具调用

> **让 Agent 拥有"双手"，能操作外部世界。**

---

## 为什么工具调用是 Agent 的核心？

LLM 本身只是一个"大脑"——它能思考、推理、生成文本，但无法直接操作外部世界。它不能查询数据库、不能调用 API、不能发送邮件、不能执行代码。

**工具调用（Tool Calling）** 就是给 LLM 装上"双手"，让它能：

- 🔍 **检索信息** —— 搜索网络、查询数据库、读取文件
- ✏️ **执行操作** —— 发送邮件、创建工单、更新记录
- 🧮 **精确计算** —— 执行代码、数学运算
- 🌐 **访问外部系统** —— 调用 REST API、操作云服务

```mermaid
flowchart LR
    subgraph "没有工具的 LLM"
        A[用户提问] --> B[LLM]
        B --> C[文本回复]
        C --> D{信息准确?}
        D -->|不知道| E[胡编乱造]
    end

    subgraph "有工具的 Agent"
        F[用户提问] --> G[LLM 推理]
        G --> H{需要外部信息?}
        H -->|是| I[调用工具]
        I --> J[获取真实数据]
        J --> G
        H -->|否| K[生成回复]
    end
```

## 核心流程

```mermaid
sequenceDiagram
    participant User as 用户
    participant Agent as Agent
    participant LLM as LLM
    participant Tools as 工具系统
    participant External as 外部系统

    User->>Agent: 查询订单 #12345
    Agent->>LLM: 用户问题 + 工具定义
    LLM->>Agent: 调用: search_order(id="12345")
    Agent->>Tools: 执行 search_order
    Tools->>External: 查询数据库
    External-->>Tools: 订单数据
    Tools-->>Agent: 返回结果
    Agent->>LLM: 原始问题 + 工具结果
    LLM-->>Agent: 生成回复
    Agent-->>User: 您的订单已发货...
```

## 章节内容

```mermaid
graph TD
    subgraph "工具调用知识体系"
        A[问题: 为什么需要工具] --> B[工具定义与函数调用]
        B --> C[工具注册中心]
        C --> D[多工具编排]
        D --> E[错误处理]
        E --> F[安全与权限]
        F --> G[动态工具选择]
    end

    style A fill:#e1f5fe
    style B fill:#b3e5fc
    style C fill:#81d4fa
    style D fill:#4fc3f7
    style E fill:#29b6f6
    style F fill:#039be5
    style G fill:#0277bd,color:#fff
```

| 章节 | 内容 | 难度 |
|:--|:--|:--:|
| [问题：为什么需要工具](01-the-problem.md) | LLM 的固有限制 | ⭐ |
| [工具定义与函数调用](02-basic-definition.md) | 定义工具和基本调用 | ⭐⭐ |
| [工具注册中心](03-tool-registry.md) | 集中管理所有工具 | ⭐⭐⭐ |
| [多工具编排](04-multi-tool.md) | 多个工具的协同工作 | ⭐⭐⭐⭐ |
| [错误处理](05-error-handling.md) | 工具失败的应对策略 | ⭐⭐⭐ |
| [安全与权限](06-security.md) | 工具调用的安全防护 | ⭐⭐⭐⭐ |
| [动态工具选择](07-dynamic-selection.md) | 让 Agent 自主选择工具 | ⭐⭐⭐⭐ |
| [总结与对比](08-summary.md) | 回顾与选择指南 | ⭐ |

## 代码示例

```
code/01-core-concepts/03-tool-calling/
├── 01-basic-tool-call.py      ← 基本工具定义和调用
├── 02-tool-registry.py         ← 工具注册中心
├── 03-multi-tool-orch.py       ← 多工具编排
├── 04-error-handling.py        ← 错误处理
└── 05-enterprise-tool-system.py ← 企业级工具系统
```

准备好了吗？从 [为什么需要工具](01-the-problem.md) 开始。
