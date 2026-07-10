# 反射模式（Reflection Pattern）

## 概述

**反射模式** 让 Agent 具备**自我检查和自我修正**的能力。Agent 在执行任务后，会对自己生成的结果进行质量评估，如果发现问题则自动修正，直到达到质量要求。

核心思想：**"先做，再检查，再改进"** —— 模仿人类写完文章后自我审阅和修改的过程。

## 工作流程

```mermaid
graph TB
    Start((开始)) --> Request[用户请求]
    Request --> Execute[Agent 执行<br/>生成初始结果]
    Execute --> SelfCheck[自我检查<br/>质量评估]
    SelfCheck --> CheckResult{检查结果}

    CheckResult -->|"通过"| Return[返回结果]
    CheckResult -->|"部分问题"| MinorFix[局部修正]
    CheckResult -->|"严重问题"| Regenerate[重新生成]

    MinorFix --> RetryCheck[重试次数检查]
    Regenerate --> RetryCheck
    RetryCheck -->|"未超限"| SelfCheck
    RetryCheck -->|"超限"| Return

    Return --> End((结束))

    style Request fill:#4A90D9,color:#fff
    style Execute fill:#7B68EE,color:#fff
    style SelfCheck fill:#2E8B57,color:#fff
    style CheckResult fill:#CD5C5C,color:#fff
    style MinorFix fill:#DAA520,color:#fff
    style Regenerate fill:#CD5C5C,color:#fff
    style RetryCheck fill:#7B68EE,color:#fff
    style Return fill:#666,color:#fff
```

## 三种检查策略

### 1. 正确性检查（Correctness Check）

验证输出是否准确、是否符合事实。

```
检查维度:
├── 事实准确性: 数据、日期、名称是否正确
├── 逻辑一致性: 前后是否矛盾
├── 完整性: 是否遗漏了重要信息
└── 合规性: 是否符合规则约束
```

### 2. 质量检查（Quality Check）

评估输出的质量水平。

```
检查维度:
├── 清晰度: 表达是否清晰易懂
├── 结构性: 结构是否合理、层次是否分明
├── 简洁性: 是否冗长或重复
└── 可读性: 格式、语法、用词是否得当
```

### 3. 功能检查（Functional Check）

验证输出是否满足功能需求。

```
检查维度:
├── 需求覆盖: 是否满足了所有用户需求
├── 可用性: 输出是否便于使用
├── 安全性: 是否包含敏感信息或安全隐患
└── 可执行性: 如果是代码/指令，是否能正确执行
```

## 重试机制

```mermaid
graph LR
    subgraph 重试策略[重试策略]
        MaxRetry[最大重试次数: 3次] --> R1[第1次重试<br/>局部修正]
        R1 --> R2[第2次重试<br/>整体优化]
        R2 --> R3[第3次重试<br/>降级输出]
        R3 --> Fallback[超过最大次数<br/>返回当前最佳结果 + 质量警告]
    end

    style MaxRetry fill:#4A90D9,color:#fff
    style R1 fill:#2E8B57,color:#fff
    style R2 fill:#DAA520,color:#fff
    style R3 fill:#CD5C5C,color:#fff
    style Fallback fill:#666,color:#fff
```

## 代码示例

参考配套代码 `code/02-agent-patterns/04-reflection.py`：

```python
# 反射模式核心逻辑
class ReflectiveAgent:
    def execute_with_reflection(self, task):
        max_retries = 3
        
        for attempt in range(max_retries):
            # 1. 执行任务
            result = self.generate(task)
            
            # 2. 自我检查
            issues = self.self_check(result)
            
            if not issues:
                return result  # 检查通过
            
            # 3. 修正
            task = self.build_correction_prompt(result, issues)
        
        # 超限返回
        return result + "\n[注意：质量检查未完全通过]"
```

## 优缺点

### 优点
- **质量更高**：输出经过多轮检查和修正
- **自我改进**：无需外部监督即可提升质量
- **错误恢复**：能够发现并修正自己的错误
- **可解释性**：检查过程可以输出详细的评估报告

### 缺点
- **成本增加**：多次调用 LLM，token 消耗增加
- **延迟增加**：多轮迭代增加响应时间
- **过度修正**：可能将正确的结果改为错误
- **检查器质量**：如果检查器本身不可靠，会引入新问题

## 适用场景

- **内容生成**：文章、报告的自动撰写和质量控制
- **代码生成**：自动生成代码并检查正确性
- **翻译服务**：翻译后检查准确性并修正
- **数据分析**：分析结果的验证和优化
- **正式文档**：合同、报告等需要高准确性的文档

## 最佳实践

1. **设置合理的重试上限**：通常 2-3 次即可
2. **区分错误类型**：严重错误重新生成，小问题局部修正
3. **检查器与生成器分离**：避免思维定势
4. **记录修正历史**：便于分析常见的错误模式
5. **渐进式检查**：先检查核心内容，再检查细节
