# 方案一: 线性分解 (顺序步骤)

## 1. 什么是线性分解

线性分解是将复杂任务拆解为一系列 **顺序执行** 的子步骤。每个步骤依赖前一个步骤的输出，形成一条清晰的执行链。这是最直观、最基础的任务分解方式，类似于传统编程中的过程式编程模型。

**核心思想**：一个大任务 = 步骤1 -> 步骤2 -> 步骤3 -> ... -> 步骤N

## 2. 实现方式

### 2.1 步骤定义

每个步骤通常包含以下要素：

```python
from dataclasses import dataclass
from typing import Any, Callable

@dataclass
class Step:
    name: str                          # 步骤名称
    description: str                   # 步骤描述
    execute: Callable[[Any], Any]      # 执行函数 (输入 -> 输出)
    validate: Callable[[Any], bool]    # 输出校验 (可选)
```

### 2.2 线性执行器

```python
from typing import List, Any

class LinearExecutor:
    def __init__(self, steps: List[Step]):
        self.steps = steps

    def run(self, initial_input: Any) -> Any:
        """
        顺序执行所有步骤，前一步的输出作为后一步的输入。
        """
        current = initial_input
        for step in self.steps:
            print(f"正在执行: {step.name} - {step.description}")
            current = step.execute(current)

            if step.validate and not step.validate(current):
                raise RuntimeError(f"步骤 '{step.name}' 输出校验失败")
        return current
```

### 2.3 完整示例

```python
# 示例: 数据清洗流水线
def clean_raw_data(raw: str) -> str:
    return raw.strip().lower()

def tokenize(text: str) -> list:
    return text.split(",")

def remove_stopwords(tokens: list) -> list:
    stopwords = {"a", "an", "the", "is", "are"}
    return [t for t in tokens if t not in stopwords]

pipeline = LinearExecutor([
    Step("clean",     "清洗原始数据",       clean_raw_data,     lambda x: len(x) > 0),
    Step("tokenize",  "分词处理",            tokenize,           lambda x: len(x) > 0),
    Step("filter",    "移除停用词",          remove_stopwords,   lambda x: len(x) > 0),
])

result = pipeline.run("Hello, World, is, a, test")
print(result)  # 输出: ['hello', 'world', 'test']
```

## 3. 优势

| 优势 | 说明 |
|------|------|
| **简单直观** | 易于理解和实现，符合人类"按步骤做事"的思维习惯 |
| **可预测** | 执行顺序固定，输出可预期，便于调试 |
| **可测试** | 每个步骤可独立测试，定位问题方便 |
| **易于监控** | 可清楚知道当前执行到哪一步，方便打日志和进度条 |
| **低心智负担** | 不需要复杂的调度逻辑，线性流程易于维护 |

## 4. 局限

| 局限 | 说明 |
|------|------|
| **僵化死板** | 无法根据中间结果动态调整后续步骤 |
| **无法处理分支** | 不支持条件判断、循环、并行等控制流 |
| **错误传播** | 中间某一步失败会导致整个流程终止 |
| **扩展性差** | 新增步骤需要修改整个执行链 |
| **性能瓶颈** | 必须串行执行，无法利用并行计算加速 |

## 5. 适用场景

### 5.1 表单填写

```python
def fill_form(user_data: dict) -> dict:
    steps = [
        Step("validate_input",  "校验输入数据",      validate_input),
        Step("fill_basic_info", "填写基本信息",       fill_basic_info),
        Step("fill_address",    "填写地址信息",       fill_address),
        Step("fill_payment",    "填写支付信息",       fill_payment),
        Step("submit_form",     "提交表单",           submit_form),
    ]
    return LinearExecutor(steps).run(user_data)
```

### 5.2 数据处理流水线

```python
data_pipeline = LinearExecutor([
    Step("extract",   "从数据源抽取数据",   extract_data),
    Step("transform", "数据转换与清洗",     transform_data),
    Step("load",      "加载到目标存储",     load_data),
])
```

### 5.3 文档生成

```python
doc_pipeline = LinearExecutor([
    Step("collect",   "收集素材与数据",     collect_materials),
    Step("outline",   "生成文档大纲",       generate_outline),
    Step("draft",     "撰写初稿",           write_draft),
    Step("review",    "审阅与修订",         review_document),
    Step("publish",   "发布最终文档",       publish_document),
])
```

## 6. 总结

线性分解是任务分解中最基础、最可靠的方案。它适用于流程固定、步骤明确的场景，如 **表单填写、ETL 流水线、文档生成** 等。但当任务需要根据中间结果进行分支判断或动态调整时，应考虑其他分解方案（如层次分解或状态机分解）。

> **何时选择线性分解**：当你的任务可以回答 "第一步做什么，第二步做什么..." 且顺序固定不变时，线性分解就是最佳选择。
