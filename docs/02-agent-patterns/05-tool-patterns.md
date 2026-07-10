# 工具使用模式（Tool Pattern）

## 概述

**工具使用模式** 研究 Agent 如何选择、组合和调用外部工具来完成复杂任务。工具可以是 API、数据库、计算器、搜索引擎等任何外部能力。

核心问题：**"Agent 如何知道用什么工具、何时用工具、以及如何组合工具？"**

## 工具的定义

一个工具通常包含以下元数据：

```json
{
  "name": "search_web",
  "description": "搜索互联网信息",
  "parameters": {
    "query": {
      "type": "string",
      "description": "搜索关键词"
    }
  },
  "returns": {
    "type": "array",
    "description": "搜索结果列表"
  }
}
```

## 四种工具使用策略

### 1. 工具选择（Tool Selection）

Agent 根据任务需求，从工具集中选择最合适的工具。

```mermaid
graph TB
    subgraph 工具选择流程[工具选择流程 Tool Selection]
        Request[用户请求] --> Analyze[Agent 分析<br/>"需要查天气"]
        Analyze --> Match[匹配工具描述]
        Match --> Tool1[get_weather<br/>"查询天气"]
        Match --> Tool2[search_web<br/>"搜索信息"]
        Match --> Tool3[calculator<br/>"数学计算"]

        Tool1 --> Score1[匹配度: 95%]
        Tool2 --> Score2[匹配度: 40%]
        Tool3 --> Score3[匹配度: 10%]

        Score1 --> Select[选择: get_weather]
    end

    style Request fill:#4A90D9,color:#fff
    style Analyze fill:#7B68EE,color:#fff
    style Match fill:#2E8B57,color:#fff
    style Tool1 fill:#DAA520,color:#fff
    style Tool2 fill:#CD5C5C,color:#fff
    style Tool3 fill:#CD5C5C,color:#fff
    style Select fill:#666,color:#fff
```

### 2. 工具链（Tool Chaining）

将多个工具串联使用，前一个工具的输出作为后一个工具的输入。

```mermaid
graph LR
    subgraph 工具链模式[工具链模式 Tool Chaining]
        Request[请求: 北京和上海哪个城市人口更多?]
        Request --> Step1[步骤1: search<br/>"北京人口"]
        Step1 --> Step1Result[返回: 北京人口 2188.6万]
        Step1Result --> Step2[步骤2: search<br/>"上海人口"]
        Step2 --> Step2Result[返回: 上海人口 2475.8万]
        Step2Result --> Step3[步骤3: compare<br/>2188.6 vs 2475.8]
        Step3 --> Step3Result[返回: 上海 > 北京]
        Step3Result --> Step4[步骤4: generate<br/>最终回复]
        Step4 --> Final[最终回复: 上海人口更多...]
    end

    style Request fill:#4A90D9,color:#fff
    style Step1 fill:#7B68EE,color:#fff
    style Step2 fill:#2E8B57,color:#fff
    style Step3 fill:#DAA520,color:#fff
    style Step4 fill:#CD5C5C,color:#fff
    style Final fill:#666,color:#fff
```

### 3. 并行调用（Parallel Tool Use）

同时调用多个工具，然后合并结果。适用于独立的子任务。

```mermaid
graph TB
    subgraph 并行调用模式[并行调用模式 Parallel Tool Use]
        Request[请求: 搜索AI最新资讯并查询日期]
        Request --> Branch1[search<br/>"AI 最新资讯 2026"]
        Request --> Branch2[get_current_time<br/>获取当前时间]
        Branch1 --> Merge[结果合并]
        Branch2 --> Merge
        Merge --> Result[综合结果]

        Note[优势: 总耗时 = max(工具1耗时, 工具2耗时)<br/>而非: 工具1耗时 + 工具2耗时]
    end

    style Request fill:#4A90D9,color:#fff
    style Branch1 fill:#7B68EE,color:#fff
    style Branch2 fill:#2E8B57,color:#fff
    style Merge fill:#DAA520,color:#fff
    style Result fill:#666,color:#fff
    style Note fill:#CD5C5C,color:#fff
```

### 4. 条件选择（Conditional Selection）

根据中间结果动态决定下一步使用什么工具。

```mermaid
graph TB
    subgraph 条件选择模式[条件选择模式 Conditional Selection]
        Request[请求: 查找最近的科技新闻]
        Request --> Search[search<br/>"科技新闻 最新"]
        Search --> Check[检查结果]

        Check -->|"有重大发布"| DetailSearch[search<br/>"重大发布 详情"]
        DetailSearch --> DetailGen[generate<br/>详细报道]

        Check -->|"无重大发布"| BriefGen[generate<br/>简要汇总]

        DetailGen --> Final[最终输出]
        BriefGen --> Final

        Decision[决策点: 根据搜索结果动态选择后续工具]
    end

    style Request fill:#4A90D9,color:#fff
    style Search fill:#7B68EE,color:#fff
    style Check fill:#CD5C5C,color:#fff
    style DetailSearch fill:#2E8B57,color:#fff
    style DetailGen fill:#DAA520,color:#fff
    style BriefGen fill:#DAA520,color:#fff
    style Final fill:#666,color:#fff
```

## 对比分析

| 策略 | 适用场景 | 复杂度 | 延迟 | 成功率 |
|------|---------|--------|------|--------|
| 工具选择 | 单步工具调用 | 低 | 低 | 高 |
| 工具链 | 流水线处理 | 中 | 中 | 中 |
| 并行调用 | 独立子任务 | 中 | 低 | 高 |
| 条件选择 | 动态决策 | 高 | 中 | 中 |

## 工具设计原则

1. **描述清晰**：工具描述应准确反映功能
2. **参数精简**：参数越少越容易使用
3. **错误友好**：工具出错时应返回有意义的信息
4. **幂等性**：同一输入应产生相同结果
5. **安全性**：防止注入攻击和滥用

## 代码示例

参考配套代码 `code/02-agent-patterns/05-tool-patterns.py`：

```python
# 工具链示例
def chain_tools(initial_input):
    # 步骤1: 搜索
    result1 = search_tool(initial_input)
    
    # 步骤2: 基于搜索结果计算
    result2 = calculator_tool(result1["data"])
    
    # 步骤3: 生成最终输出
    result3 = generate_tool(result2)
    
    return result3

# 并行调用示例
def parallel_tools(inputs):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(tool, inp) 
                   for tool, inp in inputs]
        results = [f.result() for f in futures]
    return merge_results(results)
```

## 适用场景

- **信息检索**：搜索 + 提取 + 总结
- **数据分析**：查询 + 计算 + 可视化
- **内容创作**：搜索素材 + 分析 + 生成
- **业务处理**：验证 + 处理 + 通知
- **多步推理**：逐步收集信息并得出结论
