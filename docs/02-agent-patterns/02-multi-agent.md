# 多智能体模式（Multi-Agent Pattern）

## 概述

**多智能体模式** 将复杂任务分解为多个子任务，由多个专门的 Agent 协作完成。每个 Agent 负责一个特定领域或功能，通过协调机制共同完成任务目标。

核心思想：**分而治之（Divide and Conquer）**—— 将大问题拆解为小问题，每个小问题由最擅长它的 Agent 处理。

## 三种协作模式

### 1. 主从模式（Master-Slave）

一个主 Agent（Orchestrator）负责任务分解和结果汇总，多个从 Agent（Worker）负责执行具体子任务。

```mermaid
graph TB
    subgraph 主从协作[主从协作模式 Master-Slave]
        Orchestrator[Orchestrator<br/>主调度器] --> Worker1[Worker 1<br/>搜索]
        Orchestrator --> Worker2[Worker 2<br/>分析]
        Orchestrator --> Worker3[Worker 3<br/>生成]
        Worker1 --> Synthesis[结果汇总]
        Worker2 --> Synthesis
        Worker3 --> Synthesis
    end

    style Orchestrator fill:#4A90D9,color:#fff
    style Worker1 fill:#7B68EE,color:#fff
    style Worker2 fill:#7B68EE,color:#fff
    style Worker3 fill:#7B68EE,color:#fff
    style Synthesis fill:#DAA520,color:#fff
```

### 2. 对等模式（Peer-to-Peer）

多个 Agent 地位平等，通过对话协商完成任务。每个 Agent 可以随时向其他 Agent 提问、提供信息或请求帮助。

```mermaid
graph LR
    subgraph 对等协作[对等协作模式 Peer-to-Peer]
        A[Agent A<br/>数据分析] <--> B[Agent B<br/>业务逻辑]
        A <--> C[Agent C<br/>UI 生成]
        B <--> D[Agent D<br/>测试验证]
        C <--> D
        B <--> C
        A <--> D
    end

    style A fill:#4A90D9,color:#fff
    style B fill:#7B68EE,color:#fff
    style C fill:#2E8B57,color:#fff
    style D fill:#DAA520,color:#fff
```

### 3. 辩论模式（Debate）

多个 Agent 对同一问题进行辩论，各自提出观点和论据，通过多轮讨论达成共识或生成更全面的答案。

```mermaid
graph TB
    subgraph 辩论协作[辩论协作模式 Debate]
        Question[问题] --> A[Agent A<br/>观点 1]
        Question --> B[Agent B<br/>观点 2]
        Question --> C[Agent C<br/>观点 3]
        A --> Round1[辩论轮次 第1轮]
        B --> Round1
        C --> Round1
        Round1 --> Round2[辩论轮次 第2轮]
        Round2 --> Consensus[最终共识]
    end

    style Question fill:#4A90D9,color:#fff
    style A fill:#7B68EE,color:#fff
    style B fill:#2E8B57,color:#fff
    style C fill:#DAA520,color:#fff
    style Round1 fill:#CD5C5C,color:#fff
    style Round2 fill:#CD5C5C,color:#fff
    style Consensus fill:#666,color:#fff
```

## 对比分析

| 特性 | 主从模式 | 对等模式 | 辩论模式 |
|------|---------|---------|---------|
| 控制权 | 集中（主控 Agent） | 分散（所有 Agent） | 分散（所有 Agent） |
| 通信方式 | 星型拓扑 | 网状拓扑 | 广播式 |
| 协调复杂度 | 低 | 高 | 中 |
| 扩展性 | 好（易添加 Worker） | 中（通信开销增加） | 中 |
| 容错性 | 低（主控单点故障） | 高（去中心化） | 高（多个观点） |
| 适用场景 | 明确的子任务分解 | 开放式协作探索 | 需要多角度分析 |

## 关键挑战

### 1. 通信协议
Agent 之间需要统一的通信格式和协议：
- 消息格式（JSON Schema）
- 通信渠道（直接调用 / 消息队列）
- 同步/异步模式

### 2. 共识机制
多 Agent 产生冲突时的解决策略：
- 投票机制
- 优先级裁决
- 外部知识验证

### 3. 状态管理
- 全局状态与局部状态的同步
- 上下文共享策略
- 记忆与遗忘机制

## 代码示例

参考配套代码 `code/02-agent-patterns/02-multi-agent.py`：

```python
# 主从模式示例
class Orchestrator:
    def process(self, task):
        # 1. 任务分解
        sub_tasks = self.decompose(task)
        
        # 2. 分发子任务
        results = []
        for sub_task in sub_tasks:
            worker = self.select_worker(sub_task)
            result = worker.execute(sub_task)
            results.append(result)
        
        # 3. 汇总结果
        return self.synthesize(results)
```

## 适用场景

- **复杂文档处理**：多 Agent 分别负责提取、分析、生成
- **客服系统**：分流 Agent、专业 Agent、升级 Agent
- **代码开发**：需求分析 Agent、编码 Agent、测试 Agent、Review Agent
- **研究报告**：文献搜索 Agent、数据分析 Agent、报告撰写 Agent
