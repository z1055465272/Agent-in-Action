# 任务拆分 (Task Decomposition)

## 为什么任务拆分对复杂 Agent 任务至关重要

构建一个能够自主完成复杂目标的 Agent，最直接的障碍不是模型能力，而是**任务本身的规模和模糊性**。当一个目标包含多个子步骤、依赖外部工具、或者需要多轮推理时，将完整目标作为一个提示一次性交给模型往往会导致：

- **上下文丢失**：模型在长推理链中忘记早期步骤的中间结果。
- **工具调用混乱**：一次请求中混杂多个工具调用，参数互相干扰。
- **失败无法定位**：整个任务失败后，无法判断是哪个环节出错。
- **重复劳动**：相同子问题（如查询数据库、读取文件）被反复触发。

任务拆分（Task Decomposition）正是解决这些问题的核心手段。它遵循"分而治之"（Divide and Conquer）的原则，将一个大目标递归地拆解为更小、更确定、更易执行的子任务，直到每个子任务都可以由单一的 LLM 调用或工具调用独立完成。

> **核心收益**：拆分后的任务流具备可观测性（每个步骤可单独 log）、可重试性（仅重试失败的子任务）、可组合性（子任务可被不同 Agent 复用）。

## 自上而下 vs. 自下而上：两种拆分范式

任务拆分的策略可以分为两种互补的范式：

### 自上而下 (Top-Down) 分解

从最终目标出发，逐层细化。每一层将当前任务拆解为若干子任务，直到子任务足够简单。

```
[撰写市场分析报告]
    ├── [收集数据]
    │   ├── 查询销售数据库
    │   └── 爬取竞品网站
    ├── [分析数据]
    │   ├── 计算同比增长率
    │   └── 识别趋势模式
    └── [生成报告]
        ├── 撰写执行摘要
        ├── 填充数据可视化
        └── 格式化为 PDF
```

**适用场景**：目标清晰、步骤可预见的任务（如报告生成、数据处理流水线）。
**优势**：结构清晰，执行路径可预测，便于调试。
**劣势**：对动态变化的任务不够灵活，拆分粒度需要人工预设。

### 自下而上 (Bottom-Up) 组合

不预先定义完整结构，而是从一组原子能力（工具、API、基础推理）出发，让 Agent 根据当前状态动态决定下一步调用哪个能力，逐步构建出完成目标所需的路径。

**适用场景**：探索性任务、需求不明确或路径未知的任务（如故障排查、开放式研究）。
**优势**：灵活适应变化，Agent 可自主发现新的解决路径。
**劣势**：可能陷入死循环或次优路径，需要额外的规划机制约束。

在实际系统中，最有效的方式往往是**混合模式**：顶层使用自上而下的规划确定骨架，底层使用自下而上的方式处理执行中的不确定性。

## 本章结构

本章共包含四个小节，循序渐进地讲解任务拆分的原理与实践：

| 章节 | 标题 | 内容概要 |
|------|------|----------|
| 5.1 | 拆分粒度与原子性 | 如何定义"足够小"的子任务；原子任务的判定标准；粒度太粗 vs. 太细的权衡 |
| 5.2 | 依赖编排与 DAG | 子任务之间的依赖关系建模；使用有向无环图（DAG）表示任务拓扑；拓扑排序与并行执行 |
| 5.3 | 动态任务调度 | 运行时根据中间结果动态调整任务队列；失败重试、分支选择、条件执行 |
| 5.4 | 实战：多步推理 Agent | 完整示例：构建一个支持任务拆分的多步推理 Agent，串联规划-执行-验证循环 |

## 代码示例概览

本章的代码示例围绕一个 **多步推理 Agent** 展开，覆盖以下关键实现：

- **`TaskNode`** — 表示单个原子任务的数据结构，包含任务 ID、描述、依赖列表、状态和结果。
- **`TaskGraph`** — 管理任务 DAG 的容器，支持添加节点、建立依赖、拓扑排序、获取就绪任务。
- **`TaskExecutor`** — 执行引擎，从就绪队列取出任务并发执行，处理成功/失败，驱动 DAG 状态流转。
- **`DecompositionAgent`** — 高层 Agent，接收自然语言目标，自动拆分为 TaskGraph，交由 Executor 执行并汇总结果。

每个代码模块都配有单元测试，你可以在 `examples/` 目录下找到完整的可运行代码。

## 任务拆分层级关系

以下 Mermaid 图展示了从用户意图到原子执行单元的整体层级关系：

```mermaid
graph TB
    subgraph "用户层"
        A[用户目标：<br/>"分析Q3销售数据<br/>并生成报告"]
    end

    subgraph "规划层"
        B[顶层任务]
        C[子任务 1<br/>查询数据]
        D[子任务 2<br/>分析数据]
        E[子任务 3<br/>生成报告]
        F[子子任务 1.1<br/>连接数据库]
        G[子子任务 1.2<br/>执行 SQL]
        H[子子任务 2.1<br/>计算指标]
        I[子子任务 2.2<br/>绘制图表]
        J[子子任务 3.1<br/>撰写摘要]
        K[子子任务 3.2<br/>生成 PDF]
    end

    subgraph "执行层"
        L[Tool Call<br/>db_connect]
        M[Tool Call<br/>query]
        N[LLM Call<br/>calculate]
        O[Tool Call<br/>chart]
        P[LLM Call<br/>write]
        Q[Tool Call<br/>export_pdf]
    end

    A --> B
    B --> C & D & E
    C --> F & G
    D --> H & I
    E --> J & K
    F --> L
    G --> M
    H --> N
    I --> O
    J --> P
    K --> Q

    style A fill:#1a1a2e,stroke:#e94560,stroke-width:2px
    style B fill:#16213e,stroke:#0f3460,stroke-width:1px
    style C fill:#16213e,stroke:#0f3460,stroke-width:1px
    style D fill:#16213e,stroke:#0f3460,stroke-width:1px
    style E fill:#16213e,stroke:#0f3460,stroke-width:1px
    style F fill:#0f3460,stroke:#533483,stroke-width:1px
    style G fill:#0f3460,stroke:#533483,stroke-width:1px
    style H fill:#0f3460,stroke:#533483,stroke-width:1px
    style I fill:#0f3460,stroke:#533483,stroke-width:1px
    style J fill:#0f3460,stroke:#533483,stroke-width:1px
    style K fill:#0f3460,stroke:#533483,stroke-width:1px
    style L fill:#2d4059,stroke:#ea5455,stroke-width:1px
    style M fill:#2d4059,stroke:#ea5455,stroke-width:1px
    style N fill:#2d4059,stroke:#ea5455,stroke-width:1px
    style O fill:#2d4059,stroke:#ea5455,stroke-width:1px
    style P fill:#2d4059,stroke:#ea5455,stroke-width:1px
    style Q fill:#2d4059,stroke:#ea5455,stroke-width:1px
```

图中将整个流程划分为三个层次：

1. **用户层** — 最顶层的自然语言目标，模糊且不可直接执行。
2. **规划层** — 通过任务拆分得到的树形/DAG 结构，将模糊目标分解为具体的子任务，子任务之间可能存在依赖关系（图中以实线箭头表示）。
3. **执行层** — 原子级的工具调用或 LLM 调用，每个原子任务对应一个具体的 API 调用或推理步骤，具备独立可观测性和可重试性。

这种三层架构是构建可靠 Agent 系统的核心模式，本章后续内容将逐一深入每一层的实现细节。
