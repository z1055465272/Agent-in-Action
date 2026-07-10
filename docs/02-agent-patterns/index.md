# 02 — 智能体模式（Agent Patterns）

## 概述

在 AI Agent 的开发实践中，**模式（Pattern）** 是经过验证的、可复用的架构方案。本章深入剖析五种核心 Agent 模式，帮助你理解每种模式的设计思想、适用场景以及实现要点。

```mermaid
graph TB
    subgraph 核心模式["Agent 模式全景图"]
        SA[单智能体<br/>Single Agent] -->|"基础能力"| MA[多智能体<br/>Multi-Agent]
        SA -->|"流程控制"| OR[编排模式<br/>Orchestration]
        SA -->|"质量提升"| RF[反射模式<br/>Reflection]
        OR <-->|"协同增强"| RF
        MA <-->|"协同增强"| RF
        OR -->|"工具集成"| TP[工具使用模式<br/>Tool Pattern]
        RF -->|"工具集成"| TP
        MA -->|"工具集成"| TP
    end

    style SA fill:#4A90D9,color:#fff
    style MA fill:#7B68EE,color:#fff
    style OR fill:#2E8B57,color:#fff
    style RF fill:#DAA520,color:#fff
    style TP fill:#CD5C5C,color:#fff
```

## 五种模式的关系

| 模式 | 核心思想 | 复杂度 | 适用规模 |
|------|---------|--------|---------|
| 单智能体 (Single Agent) | 一个 Agent 自主思考、行动、观察 | ⭐ | 简单任务 |
| 多智能体 (Multi-Agent) | 多个 Agent 分工协作 | ⭐⭐⭐ | 复杂任务 |
| 编排 (Orchestration) | 中央控制器调度子任务 | ⭐⭐⭐⭐ | 企业级系统 |
| 反射 (Reflection) | Agent 自我检查与修正 | ⭐⭐ | 质量敏感场景 |
| 工具使用 (Tool Pattern) | 工具的选择与组合策略 | ⭐⭐⭐ | 工具密集型场景 |

## 学习路径

### 推荐顺序

```mermaid
graph LR
    S1[01 单智能体] -->|"先学基础"| S2[02 多智能体]
    S1 -->|"先学基础"| S3[03 编排模式]
    S1 -->|"先学基础"| S4[04 反射模式]
    S1 -->|"先学基础"| S5[05 工具使用模式]
    S2 -->|"综合回顾"| S6[06 总结对比]
    S3 -->|"综合回顾"| S6
    S4 -->|"综合回顾"| S6
    S5 -->|"综合回顾"| S6

    style S1 fill:#4A90D9,color:#fff
    style S2 fill:#7B68EE,color:#fff
    style S3 fill:#2E8B57,color:#fff
    style S4 fill:#DAA520,color:#fff
    style S5 fill:#CD5C5C,color:#fff
    style S6 fill:#666,color:#fff
```

### 前置知识

- 了解 LLM 基础调用方式（Prompt Engineering）
- 理解函数调用（Function Calling / Tool Use）概念
- 基本的 Python 编程能力

### 配套代码

每个模式都有对应的 Python 示例代码，位于 `code/02-agent-patterns/` 目录下：

| 文档 | 对应代码 | 运行方式 |
|------|---------|---------|
| 单智能体模式 | `01-single-agent.py` | `python 01-single-agent.py` |
| 多智能体模式 | `02-multi-agent.py` | `python 02-multi-agent.py` |
| 编排模式 | `03-orchestration.py` | `python 03-orchestration.py` |
| 反射模式 | `04-reflection.py` | `python 04-reflection.py` |
| 工具使用模式 | `05-tool-patterns.py` | `python 05-tool-patterns.py` |

> **提示**：所有代码均为自包含实现，使用模拟 LLM 调用，无需 API 密钥即可运行。
