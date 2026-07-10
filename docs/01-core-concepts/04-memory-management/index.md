# 记忆管理

> **让 Agent 拥有"记忆"，从"一次性对话"进化为"持续进化的智能体"。**

---

## 为什么记忆管理是 Agent 的核心？

LLM 本身是**无状态**的——每次调用都是独立的，模型不会"记得"上一次对话的内容。虽然上下文管理（Context Management）解决了单次会话内的信息传递问题，但企业级 Agent 需要的远不止于此：

!!! quote "一个没有记忆的 Agent，每次交互都是一次"初次见面"——它记不住用户偏好、学不会历史经验、无法从错误中成长。"

| 维度 | 上下文管理 | 记忆管理 |
|:--|:--|:--|
| **范围** | 单次会话内 | 跨会话、跨时间 |
| **持久性** | 调用级（临时） | 持久化（长期存储） |
| **粒度** | Token 序列 | 结构化知识/经验 |
| **核心能力** | 信息传递 | 知识积累与推理 |
| **典型问题** | 上下文窗口溢出 | 记忆的编码、存储与检索 |

**记忆管理**让 Agent 具备四种关键能力：

- **记住** —— 将交互历史、用户偏好、领域知识持久化存储
- **回忆** —— 在需要时精准检索相关记忆
- **学习** —— 从历史经验中提取模式，优化未来行为
- **遗忘** —— 管理记忆容量，优先保留高价值信息

## 记忆层次体系

受人类记忆模型的启发，企业级 Agent 的记忆体系也采用分层架构：

```mermaid
flowchart TB
    subgraph "Agent 记忆层次体系"
        direction TB

        S[Sensory Memory<br/>感官记忆] -->|注意力筛选| W[Working Memory<br/>工作记忆]
        W -->|编码与巩固| L[Long-term Memory<br/>长时记忆]
        W -->|经验提取| E[Episodic Memory<br/>情景记忆]
        L -->|检索| W
        E -->|模式匹配| W

        subgraph "特征对比"
            S1["容量: 极大<br/>持久性: 秒级<br/>形式: 原始感知"]
            W1["容量: 有限 (Token 窗口)<br/>持久性: 会话级<br/>形式: 上下文 + 思维链"]
            L1["容量: 极大<br/>持久性: 天/月/年<br/>形式: 向量 + 结构化"]
            E1["容量: 大<br/>持久性: 持久化<br/>形式: 经验片段 + 反思"]
        end
    end

    style S fill:#e8f5e9
    style W fill:#fff3e0
    style L fill:#e3f2fd
    style E fill:#f3e5f5
    style S1 fill:#e8f5e9,stroke-dasharray: 3 3
    style W1 fill:#fff3e0,stroke-dasharray: 3 3
    style L1 fill:#e3f2fd,stroke-dasharray: 3 3
    style E1 fill:#f3e5f5,stroke-dasharray: 3 3
```

### 各层次详解

| 记忆层次 | 对应实现 | 存储介质 | 典型容量 | 核心操作 |
|:--|:--|:--:|:--:|:--|
| **感官记忆** | 感知缓冲区、输入预处理 | 内存（临时） | 原始输入流 | 过滤、分块、结构化 |
| **工作记忆** | LLM 上下文窗口、思维链 | Token 窗口 | 8K-200K Token | 推理、规划、决策 |
| **长时记忆** | 向量数据库、知识图谱 | 持久化存储 | 无限制 | 存储、检索、更新 |
| **情景记忆** | 经验回放、反思日志 | 持久化存储 | 大 | 模式提取、经验复用 |

## 信息流转过程

```mermaid
sequenceDiagram
    participant User as 用户
    participant SM as 感官记忆<br/>(Sensory)
    participant WM as 工作记忆<br/>(Working)
    participant LM as 长时记忆<br/>(Long-term)
    participant EM as 情景记忆<br/>(Episodic)

    User->>SM: 发送消息/指令
    SM->>SM: 预处理：过滤噪声、分块

    SM->>WM: 传递关键信息
    WM->>LM: 检索相关背景知识
    LM-->>WM: 返回相关知识片段
    WM->>EM: 检索相似历史经验
    EM-->>WM: 返回相似案例

    WM->>WM: 整合信息 + 推理决策
    WM-->>User: 生成响应

    WM->>LM: 更新：新知识写入
    WM->>EM: 记录：本次交互经验
```

## 章节内容

```mermaid
graph TD
    subgraph "记忆管理知识体系"
        A[问题: 为什么 Agent 需要记忆] --> B[记忆层次总览]
        B --> C[工作记忆管理]
        B --> D[长时记忆系统]
        B --> E[情景记忆与经验学习]
        C --> F[检索策略与优化]
        D --> F
        E --> F
        F --> G[总结与选型指南]
    end

    style A fill:#e8f5e9
    style B fill:#c8e6c9
    style C fill:#fff3e0
    style D fill:#e3f2fd
    style E fill:#f3e5f5
    style F fill:#ffcc02
    style G fill:#81c784,color:#fff
```

| 章节 | 内容 | 难度 | 前置知识 |
|:--|:--|:--:|:--|
| [问题：为什么 Agent 需要记忆](01-the-problem.md) | LLM 的无状态性与记忆的必要性 | ⭐ | 无 |
| [感官记忆（对话缓存）](02-sensory-memory.md) | 四层记忆体系的设计与对比 | ⭐⭐ | 问题篇 |
| [工作记忆管理](03-working-memory.md) | 上下文窗口内的信息组织与推理 | ⭐⭐⭐ | 上下文管理 |
| [长时记忆系统](04-long-term-memory.md) | 向量数据库、知识图谱与持久化 | ⭐⭐⭐⭐ | 工作记忆 |
| [情景记忆与经验学习](05-episodic-memory.md) | 经验记录、反思与模式提取 | ⭐⭐⭐⭐ | 长时记忆 |
| [记忆整合（企业级方案）](06-memory-consolidation.md) | 语义检索、混合检索、缓存策略 | ⭐⭐⭐⭐ | 长时记忆 |
| [总结与选型指南](07-summary.md) | 技术对比与架构决策建议 | ⭐⭐ | 全部 |

## 代码示例

```
code/01-core-concepts/04-memory-management/
├── 01-sensory-buffer.py          ← 感官记忆：输入预处理与过滤
├── 02-working-memory.py          ← 工作记忆：上下文内的推理循环
├── 03-long-term-memory.py        ← 长时记忆：向量存储与检索
├── 04-episodic-memory.py         ← 情景记忆：经验记录与反思
├── 05-retrieval-pipeline.py      ← 检索策略：混合检索与排序
└── 06-integrated-agent.py        ← 综合示例：带完整记忆体系的 Agent
```

运行方式：

```bash
cd agent-in-action
python code/01-core-concepts/04-memory-management/01-sensory-buffer.py
```

> **注意**：长时记忆和情景记忆的示例需要向量数据库支持（默认使用内存模拟，无需额外安装）。

## 核心概念速查

| 术语 | 说明 |
|:--|:--|
| **感官记忆 (Sensory Memory)** | 对原始输入进行预处理、过滤、分块的缓冲区 |
| **工作记忆 (Working Memory)** | LLM 上下文窗口内的信息，用于当前推理和决策 |
| **长时记忆 (Long-term Memory)** | 持久化的知识存储，通过向量检索获取 |
| **情景记忆 (Episodic Memory)** | 对历史交互经验的记录、反思和模式提取 |
| **记忆编码 (Memory Encoding)** | 将原始信息转换为可存储的格式（如 Embedding） |
| **记忆检索 (Memory Retrieval)** | 从存储中获取相关记忆的过程 |
| **记忆巩固 (Memory Consolidation)** | 将短期记忆转化为长期记忆的过程 |
| **遗忘机制 (Forgetting)** | 管理记忆容量，淘汰低价值信息 |

准备好了吗？从 [为什么 Agent 需要记忆](01-the-problem.md) 开始，理解无状态 LLM 的局限与记忆的必要性。
