# 编排模式（Orchestration Pattern）

## 概述

**编排模式** 是对多智能体协作的系统化抽象。它通过一个中央编排器（Orchestrator）或路由机制，智能地将请求分发到不同的处理链（Pipeline）或模块，并协调整个执行流程。

编排模式比简单的多智能体协作更强调**流程控制**和**动态调度**。

## 三种编排方式

### 1. 路由器模式（Router Pattern）

一个智能路由器根据输入内容，将请求分发到不同的处理模块。这是最常见的编排模式。

```mermaid
graph TB
    subgraph 路由器模式[路由器模式 Router Pattern]
        User[用户请求] --> Router[意图识别器<br/>Intent Router]
        Router --> OrderPipe[订单处理 Pipeline]
        Router --> QAPipe[问答处理 Pipeline]
        Router --> ChatPipe[闲聊处理 Pipeline]
        OrderPipe --> OrderSteps[查询库存 / 生成订单 / 确认信息]
        QAPipe --> QASteps[搜索知识库 / 提取信息 / 生成答案]
        ChatPipe --> ChatSteps[情绪分析 / 生成回复]
        OrderSteps --> Result[返回结果]
        QASteps --> Result
        ChatSteps --> Result
    end

    style User fill:#4A90D9,color:#fff
    style Router fill:#7B68EE,color:#fff
    style OrderPipe fill:#2E8B57,color:#fff
    style QAPipe fill:#DAA520,color:#fff
    style ChatPipe fill:#CD5C5C,color:#fff
    style Result fill:#666,color:#fff
```

### 2. 动态编排模式（Dynamic Orchestration）

编排器不仅路由请求，还动态决定任务的分解方式、执行顺序和资源分配。

```mermaid
graph TB
    subgraph 动态编排[动态编排模式 Dynamic Orchestration]
        Orchestrator[Orchestrator 动态规划器]
        Orchestrator --> Step1[1. 分析任务]
        Step1 --> Step2[2. 动态分解]
        Step2 --> Step3[3. 调度]
        Step3 --> Step4[4. 监控执行]
        Step4 --> Step5[5. 动态调整]
        Step5 --> Step6[6. 结果汇总]

        Pool[工具与 Agent 资源池]
        Step3 --> Pool
        Step5 --> Pool
        Pool --> Tool1[搜索]
        Pool --> Tool2[计算]
        Pool --> Tool3[分析]
        Pool --> Tool4[生成]
        Pool --> Tool5[验证]
        Pool --> Tool6[翻译]
        Pool --> Tool7[总结]
    end

    style Orchestrator fill:#4A90D9,color:#fff
    style Pool fill:#7B68EE,color:#fff
    style Step1 fill:#2E8B57,color:#fff
    style Step2 fill:#2E8B57,color:#fff
    style Step3 fill:#2E8B57,color:#fff
    style Step4 fill:#2E8B57,color:#fff
    style Step5 fill:#2E8B57,color:#fff
    style Step6 fill:#DAA520,color:#fff
```

### 3. 发布-订阅模式（Pub-Sub Pattern）

事件驱动的编排方式。Agent 通过事件总线通信，发布事件并订阅感兴趣的事件。

```mermaid
graph TB
    subgraph 发布订阅[发布-订阅模式 Pub-Sub]
        EventBus[事件总线 Event Bus]
        EventBus --> EventA[Event A: 任务创建]
        EventBus --> EventB[Event B: 数据就绪]
        EventBus --> EventC[Event C: 分析完成]
        EventBus --> EventD[Event D: 错误]

        AgentA[Agent A<br/>发布者] --> EventBus
        EventBus --> AgentB[Agent B<br/>订阅者]
        EventBus --> AgentC[Agent C<br/>订阅者]
        EventBus --> AgentD[Agent D<br/>订阅者]
    end

    AgentB -->|"完成后发布"| EventB
    EventB --> AgentC

    style EventBus fill:#4A90D9,color:#fff
    style EventA fill:#7B68EE,color:#fff
    style EventB fill:#2E8B57,color:#fff
    style EventC fill:#DAA520,color:#fff
    style EventD fill:#CD5C5C,color:#fff
    style AgentA fill:#7B68EE,color:#fff
    style AgentB fill:#2E8B57,color:#fff
    style AgentC fill:#DAA520,color:#fff
    style AgentD fill:#CD5C5C,color:#fff
```

## 编排器核心职责

| 职责 | 描述 | 实现方式 |
|------|------|---------|
| 意图识别 | 理解用户请求的意图 | LLM 分类 / 规则匹配 |
| 任务分解 | 将复杂任务拆解为子任务 | LLM 规划 / 预定义模板 |
| 资源调度 | 选择合适的 Agent 或工具 | 路由表 / 动态选择 |
| 状态追踪 | 跟踪各子任务的执行状态 | 状态机 / 数据库 |
| 结果汇总 | 合并各模块的输出 | LLM 合成 / 模板拼接 |
| 错误处理 | 处理子任务失败的情况 | 重试 / 降级 / 超时 |

## 序列图示例

以路由器模式为例，展示一次完整的请求处理流程：

```mermaid
sequenceDiagram
    participant User as 用户
    participant Router as 意图识别器
    participant Order as 订单Pipeline
    participant KB as 知识库
    participant Reply as 回复生成器

    User->>Router: 发送请求
    Router->>Order: 识别意图为"订单"
    Router->>KB: 查询订单信息
    KB-->>Router: 返回订单数据
    Router->>Reply: 生成回复
    Reply-->>Router: 回复内容
    Router-->>User: 最终回复
```

## 代码示例

参考配套代码 `code/02-agent-patterns/03-orchestration.py`：

```python
# 路由器模式示例
class IntentRouter:
    def route(self, request):
        intent = self.classify_intent(request)
        
        if intent == "order":
            return OrderPipeline().process(request)
        elif intent == "qa":
            return QAPipeline().process(request)
        elif intent == "chat":
            return ChatPipeline().process(request)
        else:
            return FallbackPipeline().process(request)
```

## 适用场景

- **智能客服系统**：根据用户意图分流到不同处理流程
- **自动化工作流**：多步骤业务流程的编排
- **内容生成平台**：根据内容类型选择不同的生成策略
- **数据处理管道**：数据采集、清洗、分析、报告的全流程编排

## 最佳实践

1. **Pipeline 独立**：每个处理链保持独立，便于测试和扩展
2. **超时控制**：为每个子任务设置超时，避免整体阻塞
3. **可观测性**：记录完整的执行链路，便于问题排查
4. **优雅降级**：某个 Pipeline 失败时，不影响其他请求
5. **动态扩容**：支持在运行时添加新的处理链
