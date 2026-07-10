# 方案四: 动态分解 (LLM 驱动)

## 1. 什么是动态分解

动态分解（Dynamic Decomposition）是一种由 LLM 在运行时实时生成并调整任务分解方案的策略。与预先定义好分解逻辑的确定性方法不同，动态分解将"如何分解任务"这一决策过程交由大语言模型自主完成。

核心思想：

- **Plan on the fly**：LLM 在收到用户请求后，立即生成一份任务执行计划
- **Adapt as you go**：在执行过程中，LLM 根据中间结果、反馈信息和环境变化动态调整后续步骤
- **No hardcoded DAG**：不存在固定的任务依赖图，每一步的下一步由当前状态决定

动态分解是最接近人类解决问题方式的方法——我们不会在开始做一件事之前就把所有步骤精确规划到每一步细节，而是边做边看、边看边调整。

```
┌─────────────────────────────────────────────────┐
│                 动态分解流程                       │
│                                                   │
│  用户输入 ──► LLM 生成初始计划 ──► 执行步骤 1    │
│                                          │       │
│                                    执行结果       │
│                                          │       │
│                              ┌───────────┘       │
│                              ▼                    │
│                     LLM 评估结果                   │
│                              │                    │
│                     ┌────────┴────────┐          │
│                     ▼                 ▼          │
│              调整后续计划         任务完成        │
│                     │                            │
│                     ▼                            │
│              执行步骤 2 ...                      │
└─────────────────────────────────────────────────┘
```

## 2. ReAct 模式: 推理与行动循环

ReAct（Reasoning + Acting）是目前最主流的动态分解实现模式。它将"思考"和"行动"交替进行，每一步都包含三个环节：

### 2.1 循环结构

```
┌──────────────────────────────────────────────────┐
│                  ReAct 循环                        │
│                                                    │
│   ┌──────────┐                                    │
│   │  输入     │                                    │
│   └────┬─────┘                                    │
│        ▼                                          │
│   ┌──────────┐     ┌─────────────────┐           │
│   │  Thought  │────►│  "我需要先查询   │           │
│   │  (推理)   │     │   用户信息"      │           │
│   └────┬─────┘     └─────────────────┘           │
│        ▼                                          │
│   ┌──────────┐     ┌─────────────────┐           │
│   │  Action  │────►│  search_user()  │           │
│   │  (行动)  │     └─────────────────┘           │
│   └────┬─────┘                                    │
│        ▼                                          │
│   ┌──────────┐     ┌─────────────────┐           │
│   │  Observe │◄────│  {"name": "张三"│           │
│   │  (观察)  │     │   "role": "admin"}          │
│   └────┬─────┘     └─────────────────┘           │
│        ▼                                          │
│   ┌──────────┐                                    │
│   │  下一轮   │                                    │
│   │  Thought  │──► 循环继续或结束                  │
│   └──────────┘                                    │
└──────────────────────────────────────────────────┘
```

### 2.2 Mermaid 序列图: ReAct 循环

```mermaid
sequenceDiagram
    participant U as 用户
    participant LLM as LLM Agent
    participant T as 工具/环境

    U->>LLM: 请求: "帮我分析这份销售报告并生成摘要"

    loop ReAct 循环
        Note over LLM: Thought: 需要先读取文件
        LLM->>T: Action: read_file("sales_report.pdf")
        T-->>LLM: Observation: 文件内容...
        Note over LLM: Thought: 数据已获取，需要分析趋势
        LLM->>T: Action: analyze_trend(data)
        T-->>LLM: Observation: Q1增长15%, Q2下降3%...
        Note over LLM: Thought: 发现异常下降，需要深挖原因
        LLM->>T: Action: query_database("Q2_drop_reasons")
        T-->>LLM: Observation: 主要原因是B产品线停产
        Note over LLM: Thought: 信息充足，可以生成摘要
    end

    LLM->>U: 最终回答: 销售报告摘要...
```

### 2.3 ReAct 提示词模板

```
你是一个具有推理和行动能力的AI助手。
请遵循以下格式回复每一轮：

Thought: 分析当前状态，决定下一步做什么
Action: 调用具体工具或执行具体操作
Action Input: 工具所需的参数
Observation: (工具返回的结果)
... (重复 Thought/Action/Observation 循环)

当你认为任务完成时，回复：
Final Answer: [最终的答案]

用户问题: {user_query}
```

## 3. Plan-and-Solve 模式

Plan-and-Solve 是 ReAct 的一种变体，它在执行之前先进行一次全局规划，然后再进入执行阶段。

### 3.1 与 ReAct 的区别

| 维度 | ReAct | Plan-and-Solve |
|------|-------|----------------|
| 规划时机 | 边执行边规划 | 先规划后执行 |
| 计划粒度 | 单步 | 全局步骤列表 |
| 适应性 | 每步可调整 | 按计划推进，可重新规划 |
| 适用场景 | 探索性强、不确定性高 | 目标明确、步骤可预见 |

### 3.2 Plan-and-Solve 流程

```
Step 1: 全局规划
┌────────────────────────────────────────────┐
│ LLM 生成完整计划:                            │
│ 1. 读取用户输入                              │
│ 2. 搜索知识库获取背景信息                    │
│ 3. 分析数据                                  │
│ 4. 生成报告                                  │
│ 5. 输出最终结果                              │
└────────────────────────────────────────────┘

Step 2: 逐步执行 (可能在执行中调整)
┌────────────────────────────────────────────┐
│ 执行步骤 1 ──► 结果 OK ──► 执行步骤 2     │
│                                │           │
│                          结果异常           │
│                                │           │
│                          重新规划           │
│                          (跳回 Step 1)     │
└────────────────────────────────────────────┘
```

### 3.3 Plan-and-Solve 提示词模板

```
请按照以下步骤处理用户请求：

第一步：制定计划
在开始执行之前，先制定一个详细的执行计划。
列出你认为需要的所有步骤，并为每一步指定所需工具。

第二步：逐步执行
按照计划逐步执行，每一步完成后确认结果。

第三步：验证与调整
如果某一步的结果与预期不符，请重新评估并修改后续计划。

第四步：输出最终答案

用户请求: {user_query}
```

## 4. 实现: LLM 生成计划并根据结果调整

### 4.1 动态分解的核心组件

```
┌────────────────────────────────────────────────────────┐
│                    动态分解引擎                          │
├────────────────────────────────────────────────────────┤
│                                                        │
│  ┌─────────────┐    ┌─────────────┐                   │
│  │  计划生成器  │    │  执行引擎    │                   │
│  │  (Planner)  │    │ (Executor)  │                   │
│  └──────┬──────┘    └──────┬──────┘                   │
│         │                  │                           │
│         ▼                  ▼                           │
│  ┌─────────────┐    ┌─────────────┐                   │
│  │  评估器      │◄───│  工具集合    │                   │
│  │ (Evaluator) │    │  (Tools)    │                   │
│  └──────┬──────┘    └─────────────┘                   │
│         │                                              │
│         ▼                                              │
│  ┌─────────────┐                                       │
│  │  重规划器    │                                       │
│  │(Replanner)  │                                       │
│  └─────────────┘                                       │
└────────────────────────────────────────────────────────┘
```

### 4.2 实现思路

```
输入: 用户请求 R
输出: 最终答案 A

1. 计划生成:
   plan = LLM.generate_plan(R)
   // plan = [step1, step2, step3, ...]

2. 执行循环:
   for i, step in enumerate(plan):
       result = execute(step)

       // 评估结果
       status = LLM.evaluate(result, expected)

       if status == "success":
           context.append(result)
           continue

       else if status == "needs_adjustment":
           // 动态调整：修改后续计划
           remaining = plan[i+1:]
           adjustment = LLM.adjust_plan(result, remaining)
           plan = plan[:i+1] + adjustment

       else if status == "fatal":
           // 严重错误，需要完全重新规划
           plan = LLM.regenerate(R, context)
           restart from step 0

3. 输出:
   A = LLM.synthesize(context)
```

## 5. 代码参考

### 5.1 简单的动态分解实现 (Python 伪代码)

```python
import json
from typing import List, Dict, Any, Optional

class DynamicDecompositionAgent:
    """
    基于 LLM 的动态分解 Agent
    实时生成计划并根据执行结果动态调整
    """

    def __init__(self, llm_client, tools: Dict[str, callable]):
        self.llm = llm_client
        self.tools = tools
        self.max_iterations = 10

    def run(self, user_request: str) -> str:
        """主入口：执行动态分解流程"""
        context = []
        plan = self._generate_initial_plan(user_request)

        for iteration in range(self.max_iterations):
            if not plan:
                break

            current_step = plan.pop(0)
            print(f"[Step {iteration + 1}] {current_step['description']}")

            # 执行当前步骤
            result = self._execute_step(current_step, context)

            # 评估执行结果
            evaluation = self._evaluate_result(current_step, result, context)

            if evaluation["status"] == "success":
                context.append({"step": current_step, "result": result})
                continue

            elif evaluation["status"] == "adjust":
                # 动态调整后续计划
                adjustment = self._adjust_plan(
                    current_step, result, plan, context
                )
                plan = adjustment + plan
                context.append({"step": current_step, "result": result, "adjusted": True})

            elif evaluation["status"] == "replan":
                # 严重情况：完全重新规划
                print("[Replanning] 检测到严重偏差，重新制定计划...")
                plan = self._regenerate_plan(user_request, context)

        # 综合所有结果，生成最终答案
        final_answer = self._synthesize(context, user_request)
        return final_answer

    def _generate_initial_plan(self, request: str) -> List[Dict]:
        """LLM 生成初始执行计划"""
        prompt = f"""
        请为以下用户请求制定一个详细的执行计划。
        请以 JSON 数组格式返回，每个元素包含 description 和 tool 字段。

        用户请求: {request}

        可用工具: {list(self.tools.keys())}

        返回格式:
        [
            {{"description": "步骤描述", "tool": "工具名称", "params": {{}}}},
            ...
        ]
        """
        response = self.llm.chat(prompt)
        return json.loads(response)

    def _execute_step(self, step: Dict, context: List) -> Any:
        """执行单个步骤"""
        tool_name = step.get("tool")
        params = step.get("params", {})

        if tool_name in self.tools:
            # 将上下文注入参数
            params["context"] = context
            return self.tools[tool_name](**params)
        else:
            return {"error": f"未知工具: {tool_name}"}

    def _evaluate_result(
        self, step: Dict, result: Any, context: List
    ) -> Dict[str, str]:
        """LLM 评估执行结果"""
        prompt = f"""
        评估以下步骤的执行结果，判断下一步应该怎么做。

        当前步骤: {step['description']}
        执行结果: {result}
        已有上下文: {context}

        请返回以下之一:
        - {{"status": "success"}}  -> 继续下一步
        - {{"status": "adjust", "reason": "..."}} -> 需要调整后续计划
        - {{"status": "replan", "reason": "..."}} -> 需要完全重新规划
        """
        response = self.llm.chat(prompt)
        return json.loads(response)

    def _adjust_plan(
        self,
        current_step: Dict,
        result: Any,
        remaining_plan: List[Dict],
        context: List
    ) -> List[Dict]:
        """LLM 根据当前结果调整后续计划"""
        prompt = f"""
        根据最新的执行结果，调整后续的执行计划。

        刚刚执行的步骤: {current_step['description']}
        执行结果: {result}
        剩余计划: {remaining_plan}
        已有上下文: {context}

        请返回调整后的计划（JSON 数组格式）。
        """
        response = self.llm.chat(prompt)
        return json.loads(response)

    def _regenerate_plan(
        self, request: str, context: List
    ) -> List[Dict]:
        """LLM 完全重新生成计划"""
        prompt = f"""
        之前的执行遇到了严重问题，请根据已有的上下文重新制定计划。

        原始请求: {request}
        已有上下文: {context}

        请返回新的执行计划（JSON 数组格式）。
        """
        response = self.llm.chat(prompt)
        return json.loads(response)

    def _synthesize(self, context: List, request: str) -> str:
        """LLM 综合所有结果生成最终答案"""
        prompt = f"""
        请根据以下执行上下文，生成对用户请求的最终回答。

        用户请求: {request}
        执行上下文: {context}

        请给出完整、清晰的回答。
        """
        return self.llm.chat(prompt)
```

### 5.2 使用示例

```python
# 定义可用工具
def search_web(query: str, context=None):
    return f"搜索 '{query}' 的结果..."

def read_document(path: str, context=None):
    return f"文档 {path} 的内容..."

def analyze_data(data: str, context=None):
    return f"数据分析结果: {data}..."

# 创建 Agent
agent = DynamicDecompositionAgent(
    llm_client=my_llm_client,
    tools={
        "search_web": search_web,
        "read_document": read_document,
        "analyze_data": analyze_data
    }
)

# 执行任务
result = agent.run("请分析我们公司上个季度的销售数据，并与行业趋势对比")
print(result)
```

### 5.3 LangChain 中的 AgentExecutor (实际框架实现)

```python
from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import tool
from langchain_openai import ChatOpenAI

# 定义工具
@tool
def search(query: str) -> str:
    """搜索网络信息"""
    return f"搜索结果: {query}"

@tool
def calculate(expression: str) -> str:
    """执行数学计算"""
    return str(eval(expression))

# 创建 LLM
llm = ChatOpenAI(model="gpt-4", temperature=0)

# 创建 ReAct Agent
agent = create_react_agent(
    llm=llm,
    tools=[search, calculate],
    prompt=react_prompt_template
)

# 创建执行器 (自带动态分解能力)
agent_executor = AgentExecutor(
    agent=agent,
    tools=[search, calculate],
    max_iterations=10,       # 最大循环次数
    early_stopping_method="force",  # 强制停止策略
    handle_parsing_errors=True,     # 处理解析错误
)

# 执行
result = agent_executor.invoke({
    "input": "计算苹果(AAPL)过去5年的平均年化收益率"
})
```

## 6. 优点

| 优点 | 说明 |
|------|------|
| **高度灵活** | 不需要预先定义分解逻辑，可以处理任意类型的任务 |
| **自适应** | 能根据中间结果动态调整策略，应对意外情况 |
| **泛化能力强** | 同一个 Agent 可以处理完全不同领域的问题 |
| **充分利用 LLM 能力** | 发挥了 LLM 在推理、规划方面的优势 |
| **适合复杂任务** | 对于步骤不明确的开放性问题效果尤其好 |
| **容错性** | 某一步出错后可以通过重新规划来恢复 |

## 7. 缺点

| 缺点 | 说明 |
|------|------|
| **不可预测** | 同样的输入可能产生不同的分解路径和行为 |
| **需要护栏** | 必须有最大迭代次数、超时等安全机制防止失控 |
| **成本高** | 多次 LLM 调用导致 token 消耗大、响应时间长 |
| **调试困难** | 行为非确定，问题复现和排查较困难 |
| **幻觉风险** | LLM 可能规划出不合理或虚构的步骤 |
| **工具调用不稳定** | LLM 可能生成格式错误的工具调用参数 |

## 8. 总结与最佳实践

动态分解是最强大的任务分解策略，但也是最"不可控"的。在实际应用中，建议采取以下措施来控制风险：

1. **设置硬性边界**
   - 最大迭代次数 (如 10-20 步)
   - 超时时间 (如 30 秒)
   - Token 预算上限

2. **验证每个步骤**
   - 工具调用参数格式校验
   - 返回结果类型检查
   - 异常情况兜底处理

3. **日志与监控**
   - 记录每一轮的 Thought/Action/Observation
   - 设置告警规则 (如连续失败超过 N 次)
   - 支持人工干预接口

4. **混合策略**
   - 对于已知的确定性步骤，使用硬编码子任务
   - 仅对需要探索和判断的部分使用动态分解
   - 典型模式: 固定流程 + 动态节点

```
复杂任务处理策略选择:
┌─────────────────────────────────────────────────┐
│  任务类型             推荐策略                    │
├─────────────────────────────────────────────────┤
│  步骤明确、重复性高   ──► 方案一: 硬编码        │
│  流程固定但参数多变   ──► 方案二: 声明式配置    │
│  有明确规则可循       ──► 方案三: 函数调用      │
│  开放、探索性强       ──► 方案四: 动态分解      │
│  以上混合             ──► 混合策略              │
└─────────────────────────────────────────────────┘
```

## 相关文档

- [01-the-problem.md](./01-the-problem.md) - 任务分解概述
- [02-linear-decomp.md](./02-linear-decomp.md) - 方案一: 硬编码静态分解
- [03-tree-decomp.md](./03-tree-decomp.md) - 方案二: 声明式配置分解
- [04-dag-decomp.md](./04-dag-decomp.md) - 方案三: 函数调用分解
