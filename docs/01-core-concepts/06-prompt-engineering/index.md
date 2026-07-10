# Prompt 工程

> **让 LLM 听懂你的话，按照你的意图行事。**

---

## 为什么 Prompt 工程是 Agent 的基石？

在 Agent 系统中，Prompt 是人与 LLM 之间的**唯一接口**。Agent 的每一个行为——思考、推理、决策、调用工具——最终都通过 Prompt 传达给 LLM。

```
┌──────────────────────────────────────────────────────────────┐
│                    Agent 系统的核心循环                        │
│                                                              │
│  用户输入 ──► 构建 Prompt ──► LLM 推理 ──► 解析响应 ──► 执行动作 │
│                    ▲                            │            │
│                    └────── 结果拼入下一轮 ──────┘            │
└──────────────────────────────────────────────────────────────┘
                        │
                   Prompt 质量决定一切
```

Prompt 工程在 Agent 中的核心地位体现在三个层面：

### 1. 行为控制 —— 定义 Agent 做什么

Agent 的角色、风格、行为边界都由 Prompt 定义：

```python
# 好的 Prompt 让 Agent 行为可控
system_prompt = """
你是一个专业客服 Agent，需要遵守以下规则：
1. 只能回答订单相关的问题
2. 对于不确定的信息，必须说"我需要查一下"
3. 严禁编造订单数据
"""
```

### 2. 推理引导 —— 告诉 Agent 怎么想

Prompt 可以引导 LLM 的推理过程，这是 Agent 智能的核心：

```python
# 引导推理的 Prompt
prompt = """
用户问：订单 #12345 为什么还没到？

请先分析：
1. 这个订单的发货状态是什么？
2. 如果已发货，物流信息是什么？
3. 如果未发货，预计什么时候发货？

然后给出回答。
"""
```

### 3. 工具使用 —— 教会 Agent 怎么调用

工具调用的格式、规则、错误处理都依赖 Prompt：

```python
# 工具调用的 Prompt
prompt = """
当需要查询信息时，使用以下格式调用工具：
<function_call>
{"name": "search_order", "arguments": {"order_id": "12345"}}
</function_call>

工具返回结果后，根据真实数据回答用户。
"""
```

### 为什么 Prompt 工程比其他技术更基础？

| 其他技术 | 依赖 Prompt |
|:--|:--:|
| 上下文管理 | 需要 Prompt 告诉 LLM 如何理解上下文 |
| 工具调用 | 需要 Prompt 定义工具格式和调用规则 |
| 记忆管理 | 需要 Prompt 指导 LLM 如何读写记忆 |
| 任务拆分 | 需要 Prompt 引导 LLM 的推理过程 |

> **Prompt 是 Agent 的"源代码"，其他所有技术都是建立在其之上的"架构模式"。**

## 从简单 Prompt 到复杂 Agent Prompt

```mermaid
flowchart LR
    subgraph "Prompt 演化路径"
        A[简单指令] --> B[结构化 Prompt]
        B --> C[带变量的模板]
        C --> D[动态组装 Prompt]
        D --> E[多轮交互 Prompt]
        E --> F[自适应 Agent Prompt]
    end

    style A fill:#e1f5fe
    style B fill:#b3e5fc
    style C fill:#81d4fa
    style D fill:#4fc3f7
    style E fill:#29b6f6
    style F fill:#0277bd,color:#fff
```

| 阶段 | 示例 | 特点 |
|:--|:--|:--:|
| **简单指令** | `"翻译成英文"` | 一句话指令，适合简单任务 |
| **结构化 Prompt** | 包含角色、规则、输出格式 | 多层结构，适合专业任务 |
| **带变量的模板** | `"你好，我是{agent_name}"` | 可复用，适合批量场景 |
| **动态组装 Prompt** | 根据上下文动态拼装 | 灵活，适合多变场景 |
| **多轮交互 Prompt** | 引导 LLM 分步思考 (CoT) | 复杂推理，适合分析任务 |
| **自适应 Agent Prompt** | 根据反馈自动调整 | **企业级**，适合生产环境 |

## 章节内容

```mermaid
graph TD
    subgraph "Prompt 工程知识体系"
        A[为什么 Prompt 是 Agent 的基石] --> B[Prompt 的基本结构]
        B --> C[角色设定与系统提示]
        C --> D[思维链与推理引导]
        D --> E[动态 Prompt 组装]
        E --> F[Prompt 的测试与迭代]
        F --> G[企业级 Prompt 管理]
    end

    style A fill:#e1f5fe
    style B fill:#b3e5fc
    style C fill:#81d4fa
    style D fill:#4fc3f7
    style E fill:#29b6f6
    style F fill:#039be5
    style G fill:#0277bd,color:#fff
```

### 章节列表

| 章节 | 内容 | 难度 |
|:--|:--|:--:|
| [问题：为什么 Prompt 是 Agent 的基石](01-the-problem.md) | 从失败案例看糟糕 Prompt 的代价 | ⭐ |
| [基础提示词结构](02-basic-prompt.md) | 角色、指令、上下文、输出的四要素 | ⭐⭐ |
| [Few-Shot 与思维链](03-fewshot.md) | 引导 LLM 分步推理的技术 | ⭐⭐⭐ |
| [结构化输出控制](04-structured-output.md) | 控制 LLM 输出格式 | ⭐⭐⭐ |
| [Agent 系统提示词设计](05-agent-prompt.md) | 定义 Agent 身份和行为边界 | ⭐⭐⭐ |
| [企业级提示词管理](06-prompt-management.md) | 版本控制、A/B 测试、监控 | ⭐⭐⭐⭐⭐ |

## 关键概念

### System Prompt vs User Prompt

```
System Prompt                    User Prompt
┌─────────────────────┐          ┌──────────────────────┐
│ 你是一个客服 Agent    │          │ 我的订单怎么还没到？  │
│ 用中文回复            │          │                      │
│ 只能回答订单相关问题   │          │                      │
└─────────────────────┘          └──────────────────────┘
    系统设定（不变）                  用户输入（变化）
```

- **System Prompt**: 定义 Agent 的角色、行为规则、输出格式，通常保持不变
- **User Prompt**: 用户的实时输入，Agent 需要理解并响应

### 温度 (Temperature)

控制 LLM 输出的随机性：

| 温度 | 特点 | 适用场景 |
|:--:|:--|:--|
| 0.0 - 0.2 | 确定性高，重复性好 | 工具调用、代码生成 |
| 0.3 - 0.7 | 平衡创意和准确 | 客服、问答 |
| 0.8 - 1.0 | 创意性强，多样性高 | 创意写作、头脑风暴 |

### Token 限制与 Prompt 长度

Prompt 越长，LLM 的推理质量可能下降。好的 Prompt 工程是在"足够的信息"和"简洁的表达"之间找到平衡。

## 代码示例

```
code/01-core-concepts/06-prompt-engineering/
├── 01-basic-prompt.py             ← 基础提示词结构
├── 02-fewshot-cot.py              ← Few-Shot 与思维链
├── 03-structured-output.py        ← 结构化输出控制
├── 04-agent-system-prompt.py      ← Agent 系统提示词设计
└── 05-prompt-management.py        ← 提示词管理与版本控制
```

运行方式：

```bash
cd agent-in-action
python code/01-core-concepts/06-prompt-engineering/01-basic-prompt.py
```

## 学习建议

1. **先理解概念** —— 每个章节都有核心概念和原理讲解
2. **然后看代码** —— 动手运行示例代码，观察不同 Prompt 的效果
3. **最后自己改** —— 修改示例中的 Prompt，看看输出有什么变化
4. **从简单开始** —— 先掌握基础的结构化 Prompt，再学习思维链等高级技术

准备好了吗？从 [问题：为什么 Prompt 是 Agent 的基石](01-the-problem.md) 开始。
