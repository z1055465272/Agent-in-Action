# 方案二：Few-Shot 与思维链

## 1. Few-Shot Prompting：提供示例

Few-Shot Prompting 的核心思想是在 prompt 中提供若干个输入输出示例，让模型从示例中"领悟"任务模式，从而在新输入上给出符合预期的输出。它是从零样本（Zero-Shot）到有监督微调之间的"轻量级"桥梁。

### 工作原理

```
[系统指令]
请将中文句子翻译成英文。

[示例 1]
中文：今天天气很好。
英文：The weather is nice today.

[示例 2]
中文：我喜欢学习人工智能。
英文：I enjoy studying artificial intelligence.

[新输入]
中文：这个算法效率很高。
英文：
```

模型通过示例自动推断出任务格式与风格，无需显式规则。

### 示例数量与选择策略

| 维度 | 建议 |
|------|------|
| 示例数量 | 通常 2-5 个效果最佳；超过 10 个收益递减，且消耗 token |
| 示例多样性 | 覆盖不同边界情况，避免示例过于相似 |
| 示例顺序 | 将最典型的示例放在前面；若需强调某种模式，可放在末尾（近因效应） |
| 正反示例 | 包含 1-2 个错误示例有助于模型理解边界（相当于 Few-Shot + 负例） |

### 零样本 vs 少样本对比

```
零样本（Zero-Shot）：
Q: 请判断以下评论的情感是正面还是负面："这个产品太差了"
A: 负面

少样本（Few-Shot）：
Q: "画面非常精美" -> 正面
Q: "运行速度慢得令人崩溃" -> 负面
Q: "价格合理，功能齐全" -> 正面
Q: "这个产品太差了" ->
A: 负面  ← 模型通过模式匹配更稳定地输出
```

---

## 2. 思维链（Chain-of-Thought, CoT）

思维链提示是一种引导模型**展示中间推理步骤**的技术。它不是要求模型直接输出答案，而是鼓励模型先"思考"再回答。

### 基本形式

```
Q: 一个苹果 3 元，小明买了 5 个苹果，付了 20 元，应找回多少钱？

A: 让我们一步步思考。
1. 5 个苹果的总价 = 3 × 5 = 15 元
2. 应找回金额 = 20 - 15 = 5 元
所以答案是 5 元。
```

### Few-Shot CoT（经典方式）

在 prompt 中提供包含推理步骤的示例，模型将模仿这种推理风格。

```
示例 1:
Q: 一个长方形的长是 8 米，宽是 5 米，它的面积是多少？
A: 长方形的面积 = 长 × 宽 = 8 × 5 = 40 平方米。所以答案是 40。

示例 2:
Q: 一个水池每小时进水 10 吨，放水 3 吨，6 小时后水池有多少吨水？
A: 每小时净进水 = 10 - 3 = 7 吨。6 小时后 = 7 × 6 = 42 吨。所以答案是 42。

新问题:
Q: 一项工程，甲队单独做 10 天完成，乙队单独做 15 天完成，
   两队合作几天完成？
A:
```

### Zero-Shot CoT（零样本思维链）

只需在 prompt 末尾追加一句 **"让我们一步一步思考"**（Let's think step by step），即可触发模型生成推理链。

```
Q: 一个班级有 30 名学生，其中 60% 是女生，女生中有 1/3 戴眼镜，
   戴眼镜的女生有多少人？
A: 让我们一步一步思考。
```

这种方法在数学推理、常识推理等任务上效果显著，但**对事实性任务效果有限**。

---

## 3. Agent 场景中的 CoT 实现

在 Agent 系统中，CoT 不仅用于最终答案的推理，还用于**规划工具调用序列**。

### Agent 内部推理模板

```
用户请求: {{user_request}}

可用工具:
- search(query): 搜索互联网
- calculator(expression): 执行数学计算
- read_file(path): 读取文件内容

请一步一步分析，然后决定调用哪些工具以及调用顺序。

分析:
1. 用户需要什么信息？
2. 需要哪些工具来获取这些信息？
3. 工具调用之间是否存在依赖关系？
4. 最终答案应该是什么形式？

思考过程:
```

### 实际 Agent 执行示例

```
用户请求: 2024 年全球 GDP 排名前三的国家，它们的 GDP 总和是多少？

分析:
1. 需要获取 2024 年全球 GDP 排名数据
2. 提取前三名的 GDP 数值
3. 计算总和

思考过程:
首先搜索 2024 年全球 GDP 排名。

Action: search("2024 年全球 GDP 排名")
Observation: 1. 美国 - 28.78 万亿美元  2. 中国 - 18.53 万亿美元  3. 德国 - 4.59 万亿美元

前三名 GDP 数值已获取，接下来计算总和。

Action: calculator("28.78 + 18.53 + 4.59")
Observation: 51.9

最终答案: 2024 年全球 GDP 排名前三的国家（美国、中国、德国）的 GDP 总和约为 51.9 万亿美元。
```

### 结构化输出格式

在 Agent 中，通常使用结构化格式约束 CoT 输出，便于解析：

```
{
  "reasoning_steps": [
    "需要获取 2024 年 GDP 排名数据",
    "提取前三名国家的 GDP 数值",
    "计算三个数值的总和"
  ],
  "tool_calls": [
    {"tool": "search", "params": {"query": "2024 年全球 GDP 排名"}},
    {"tool": "calculator", "params": {"expression": "28.78 + 18.53 + 4.59"}}
  ],
  "final_answer": "51.9 万亿美元"
}
```

---

## 4. 代码参考

### Python 示例：Few-Shot Prompt 构建

```python
def build_fewshot_prompt(system_prompt: str,
                         examples: list[dict],
                         user_input: str) -> list[dict]:
    """
    构建包含 Few-Shot 示例的对话消息列表。

    Args:
        system_prompt: 系统指令
        examples: 示例列表，每个元素为 {"user": "...", "assistant": "..."}
        user_input: 当前用户输入

    Returns:
        适用于 LLM API 的消息列表
    """
    messages = [{"role": "system", "content": system_prompt}]

    for ex in examples:
        messages.append({"role": "user", "content": ex["user"]})
        messages.append({"role": "assistant", "content": ex["assistant"]})

    messages.append({"role": "user", "content": user_input})
    return messages


# 使用示例
examples = [
    {
        "user": "分类这条评论的情感：'画质很棒'",
        "assistant": "正面"
    },
    {
        "user": "分类这条评论的情感：'经常闪退'",
        "assistant": "负面"
    },
    {
        "user": "分类这条评论的情感：'功能还行'",
        "assistant": "中性"
    }
]

messages = build_fewshot_prompt(
    system_prompt="你是一个情感分析助手。",
    examples=examples,
    user_input="分类这条评论的情感：'电池续航太差了'"
)
```

### Python 示例：CoT Agent 推理循环

```python
import json
from typing import Any

class CoTAgent:
    """
    一个使用思维链进行推理的简单 Agent。
    """

    def __init__(self, llm_api: Any):
        self.llm = llm_api

    def reason_and_act(self, user_request: str, tools: list[dict]) -> str:
        """
        执行 CoT 推理 -> 工具调用 -> 最终回答的循环。

        Args:
            user_request: 用户请求
            tools: 可用工具描述列表

        Returns:
            Agent 的最终回答
        """
        cot_prompt = self._build_cot_prompt(user_request, tools)
        reasoning = self.llm.generate(cot_prompt)

        # 从推理中提取工具调用（简化逻辑）
        tool_calls = self._parse_tool_calls(reasoning)
        observations = {}

        for tc in tool_calls:
            result = self._execute_tool(tc["tool"], tc["params"])
            observations[tc["tool"]] = result

        # 基于观察结果生成最终答案
        final_prompt = self._build_final_prompt(
            user_request, reasoning, observations
        )
        final_answer = self.llm.generate(final_prompt)
        return final_answer

    def _build_cot_prompt(self, request: str, tools: list[dict]) -> str:
        """构建 CoT prompt。"""
        tools_desc = "\n".join(
            [f"- {t['name']}({', '.join(t['params'])}): {t['desc']}"
             for t in tools]
        )
        return (
            f"用户请求: {request}\n\n"
            f"可用工具:\n{tools_desc}\n\n"
            "请一步一步分析问题，并决定需要调用哪些工具。\n"
            "以 JSON 格式输出你的推理和工具调用计划。"
        )

    def _parse_tool_calls(self, reasoning: str) -> list[dict]:
        """从推理文本中解析工具调用。"""
        # 实际实现中可使用正则或 JSON 解析
        # 此处仅为示意
        return []

    def _execute_tool(self, tool_name: str, params: dict) -> Any:
        """执行工具调用。"""
        # 实际实现中映射到具体函数
        return None

    def _build_final_prompt(
        self,
        request: str,
        reasoning: str,
        observations: dict
    ) -> str:
        """基于推理和观察结果构建最终答案 prompt。"""
        obs_str = "\n".join(
            [f"{k}: {v}" for k, v in observations.items()]
        )
        return (
            f"用户请求: {request}\n\n"
            f"推理过程:\n{reasoning}\n\n"
            f"工具调用结果:\n{obs_str}\n\n"
            "基于以上信息，给出最终答案。"
        )
```

---

## 5. CoT 适用的场景

### 复杂推理任务

| 任务类型 | 示例 | CoT 效果 |
|----------|------|----------|
| 数学应用题 | "一个水池同时进水和放水..." | 显著提升准确率 |
| 逻辑推理 | "如果 A 大于 B，B 大于 C，那么..." | 大幅减少逻辑错误 |
| 多步规划 | "安排一次包含 5 个城市的商务旅行" | 步骤更清晰、遗漏更少 |
| 代码生成 | "实现一个支持撤销操作的文本编辑器" | 架构更合理 |

### 数学与逻辑题

```
Q: 三个连续奇数的和是 57，这三个数分别是多少？
A: 设最小的奇数为 x，则三个数为 x, x+2, x+4
   x + (x+2) + (x+4) = 57
   3x + 6 = 57
   3x = 51
   x = 17
   所以三个数分别是 17, 19, 21。
```

### 需要多步推理的 Agent 任务

- **信息检索链**：先搜索 A，用 A 的结果搜索 B，综合 A 和 B 得出结论
- **条件分支逻辑**：如果条件成立走路径一，否则走路径二
- **多工具编排**：先读取数据，再清洗，再分析，最后可视化

---

## 6. CoT 不适用或有害的场景

### 简单任务

对于模型已经能高精度直接回答的简单问题，CoT 可能引入**不必要的推理噪声**：

```
Q: 中国的首都是哪里？
A: 让我们一步一步思考：
   1. 中国是一个位于东亚的国家
   2. 首都通常是一个国家的政治中心
   3. 中国的政治中心是北京
   所以答案是北京。

✅ 直接回答 "北京" 更高效、更稳定
```

### 延迟敏感场景

CoT 生成的 token 数量通常是直接答案的 3-10 倍，意味着：

| 场景 | 直接回答延迟 | CoT 延迟 | 影响 |
|------|-------------|----------|------|
| 聊天机器人 | 200ms | 800ms | 用户体验下降 |
| API 调用链 | 500ms | 2s+ | 超时风险增加 |
| 实时翻译 | 300ms | 1.2s | 对话流畅度降低 |
| 高频交易信号 | 50ms | 不可接受 | 错过窗口 |

### 事实性问答

CoT 对需要**精确事实记忆**的问题帮助不大，甚至有害：

```
Q: 爱因斯坦在哪一年获得诺贝尔奖？
A: 让我们一步一步思考：
   1. 爱因斯坦以光电效应研究闻名
   2. 他提出了相对论
   3. 他获得了诺贝尔奖
   4. 那是在 1921 年... 不对，1922 年授予了 1921 年的奖
   所以答案是 1921 年。  ← 正确答案是 1921 年（1922 年授予）
```

在这种情况下，模型直接回答的准确率与 CoT 相当，但 CoT 消耗更多 token。

### 需要创造力的任务

对于诗歌创作、故事编写等任务，CoT 可能**约束模型的创造力**，使其陷入公式化的推理模式。

### 何时使用 CoT：决策矩阵

| 任务特征 | 使用 CoT | 不使用 CoT |
|----------|----------|------------|
| 需要多步推理 | 是 | - |
| 需要展示推理过程 | 是 | - |
| 低延迟要求 | - | 是 |
| 简单直接问答 | - | 是 |
| 高精度数学/逻辑 | 是 | - |
| 创造性写作 | - | 是 |
| 事实回忆 | 可选（收益有限） | 是（更经济） |

---

## 小结

| 技术 | 核心思想 | 适用场景 | 注意事项 |
|------|----------|----------|----------|
| Few-Shot | 提供示例引导模型 | 分类、格式转换、风格模仿 | 示例质量 > 数量 |
| CoT | 展示中间推理步骤 | 数学、逻辑、多步规划 | 简单任务不适用 |
| Few-Shot CoT | 示例中包含推理步骤 | 复杂推理 + 格式约束 | token 消耗大 |
| Zero-Shot CoT | 追加"一步步思考" | 快速触发推理 | 效果不稳定 |

**最佳实践总结：**
1. 简单任务用 Zero-Shot，复杂任务用 Few-Shot
2. 需要推理的任务添加 CoT
3. 对延迟敏感的任务避免 CoT
4. 在 Agent 系统中始终使用结构化 CoT 以支持工具调用解析
5. 示例数量控制在 2-5 个，优先保证多样性
