# 单智能体模式（Single Agent Pattern）

## 概述

**单智能体模式** 是最基础、最核心的 Agent 设计模式。它的核心思想是：**一个 Agent 独立完成"思考-行动-观察"的循环**，直到任务完成。

这种模式模仿人类解决复杂问题的过程：先思考需要做什么，然后采取行动，观察行动结果，根据结果调整下一步计划。

## ReAct 模式

单智能体模式最经典的实现是 **ReAct（Reasoning + Acting）模式**。它将推理（Reasoning）和行动（Acting）交织在一起，形成持续循环：

```mermaid
graph TD
    Start((开始)) --> Input[用户输入]
    Input --> Thought[Thought 思考<br/>分析当前状态<br/>决定下一步]
    Thought --> Action[Action 行动<br/>选择并执行工具]
    Action --> Observe[Observe 观察<br/>获取行动结果]
    Observe --> Check{任务完成?}
    Check -->|"未完成"| Thought
    Check -->|"已完成"| Final[Final Answer<br/>汇总结果返回用户]
    Final --> End((结束))

    style Thought fill:#4A90D9,color:#fff
    style Action fill:#7B68EE,color:#fff
    style Observe fill:#2E8B57,color:#fff
    style Final fill:#DAA520,color:#fff
    style Check fill:#CD5C5C,color:#fff
```

## 核心组件

### 1. 思维（Thought）

Agent 的内部推理过程。它基于当前状态和目标，决定下一步应该做什么。

```
思考示例：
"用户想知道明天的天气。我需要先获取当前城市信息，
然后查询天气预报。让我先调用 get_weather 工具。"
```

### 2. 行动（Action）

Agent 执行的具体操作，通常包括：
- **调用工具**：搜索、计算、查询 API 等
- **生成回复**：直接回答用户
- **请求澄清**：当信息不足时询问用户

### 3. 观察（Observation）

执行行动后获得的反馈信息，用于更新 Agent 对环境的认知。

## 工具集示例

单智能体模式通常配备一组工具：

| 工具名称 | 功能描述 | 输入 | 输出 |
|---------|---------|------|------|
| search | 搜索互联网信息 | 查询关键词 | 搜索结果列表 |
| calculator | 数学计算 | 数学表达式 | 计算结果 |
| get_weather | 查询天气 | 城市名、日期 | 天气信息 |
| get_time | 获取当前时间 | 时区 | 当前时间 |

## 代码示例

参考配套代码 `code/02-agent-patterns/01-single-agent.py`：

```python
# Agent 循环的核心逻辑
while not done:
    # 1. 思考：分析当前状态
    thought = think(current_state, tools)
    
    # 2. 行动：选择并执行工具
    action = select_action(thought)
    result = execute_tool(action)
    
    # 3. 观察：处理结果
    current_state = update_state(current_state, result)
    
    # 检查是否完成
    done = check_completion(current_state)
```

## 优缺点

### 优点
- **实现简单**：只有一个 Agent，没有协调问题
- **调试容易**：单一执行路径，问题定位方便
- **资源可控**：只需调用一个 LLM
- **状态管理简单**：单一上下文窗口

### 缺点
- **扩展性有限**：单个 Agent 处理复杂任务能力有限
- **上下文窗口限制**：长期对话可能超出 token 限制
- **单点故障**：Agent 出错无备份
- **无法并行**：一次只能做一件事

## 适用场景

- **简单问答系统**：知识问答、信息检索
- **个人助手**：日程管理、天气查询
- **数据提取**：从文档中提取结构化信息
- **代码生成**：单轮代码编写任务
- **内容总结**：文档摘要、关键点提取

## 最佳实践

1. **设定明确的停止条件**：避免无限循环
2. **限制最大迭代次数**：防止死循环
3. **工具描述要清晰**：帮助 Agent 正确选择工具
4. **记录完整轨迹**：便于调试和优化
5. **错误处理**：工具调用失败时的降级策略

## 延伸阅读

- 当单智能体不足以处理复杂任务时，考虑升级到 [多智能体模式](02-multi-agent.md)
- 需要更可靠的输出时，结合 [反射模式](04-reflection.md) 进行自我检查
- 工具使用细节参考 [工具使用模式](05-tool-patterns.md)
