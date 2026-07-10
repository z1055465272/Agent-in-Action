# 方案三：结构化输出控制

## 1. 为什么结构化输出对 Agent 至关重要

大型语言模型默认以自然语言文本输出，这在人类对话场景中很自然，但在 Agent 系统中，下游组件（函数调用路由器、状态机、解析器）需要**精确、可预测、机器可读**的响应格式。非结构化输出会带来以下问题：

| 问题 | 后果 |
|------|------|
| 输出格式漂移 | 同一条 prompt 每次返回不同结构，解析器无法稳定工作 |
| 信息提取模糊 | Agent 需要从散文中"猜测"意图，增加误判率 |
| 组合性差 | 多个 Agent 串联时，上游输出无法直接作为下游输入 |
| 调试困难 | 无法区分是"逻辑错误"还是"格式错误" |

**结构化输出**（JSON、XML、Markdown 表格/列表）将 LLM 从"聊天伙伴"转变为"可编程函数"——输入确定，输出 schema 确定，行为可组合。

### 常见结构化格式对比

| 格式 | 适用场景 | 优点 | 缺点 |
|------|----------|------|------|
| **JSON** | API 调用、数据管道、函数参数 | 生态最广，解析器成熟，类型原生支持 | 嵌套过深可读性差，无注释 |
| **XML** | 文档密集型、有 DTD/Schema 约束 | 注释友好，属性/文本可并存 | 冗余标签多，解析略重 |
| **Markdown** | 人类可读+机器可解析的混合场景 | 易读，GitHub 原生渲染 | 无标准解析器，边界模糊 |
| **YAML** | 配置文件、复杂嵌套数据 | 缩进简洁，可读性高 | 缩进敏感，LLM 容易出错 |

---

## 2. 核心技术手段

### 2.1 格式规格（Format Specification）

在 System Prompt 中明确声明输出格式，使用**标准化的结构描述语言**（如 JSON Schema）让 LLM 理解预期的数据结构。

```markdown
You MUST output valid JSON conforming to the following JSON Schema.
Do NOT include any explanatory text before or after the JSON object.
```

### 2.2 Schema 描述

**方案 A：JSON Schema 直接嵌入（推荐）**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "properties": {
    "action": {
      "type": "string",
      "enum": ["search", "compute", "respond", "delegate"]
    },
    "parameters": {
      "type": "object",
      "properties": {
        "query": { "type": "string" },
        "max_results": { "type": "integer", "minimum": 1, "maximum": 50 }
      },
      "required": ["query"]
    },
    "confidence": {
      "type": "number",
      "minimum": 0.0,
      "maximum": 1.0
    }
  },
  "required": ["action", "parameters", "confidence"]
}
```

**方案 B：类型化自然语言描述**

当不便嵌入完整 Schema 时，用精确的自然语言约束：

```
Output a JSON object with exactly these fields:
- "action": one of "search", "compute", "respond", "delegate" (string)
- "parameters": object containing:
    - "query": string (required)
    - "max_results": integer between 1 and 50 (optional, default 10)
- "confidence": float between 0.0 and 1.0
```

**方案 C：TypeScript 接口描述（对代码熟悉团队）**

```
interface AgentOutput {
  action: "search" | "compute" | "respond" | "delegate";
  parameters: {
    query: string;
    max_results?: number;  // 1-50, default 10
  };
  confidence: number;  // 0.0-1.0
}
```

### 2.3 约束枚举（Constraint Enumeration）

对枚举值、边界条件、可选字段进行显式列举：

```markdown
## Constraints

- `action` MUST be one of: "search", "compute", "respond", "delegate"
- `confidence` MUST be in range [0.0, 1.0], inclusive
- If `action` is "respond", `parameters.query` MUST be a non-empty string
- `max_results` MUST be omitted unless `action` is "search"
- The JSON MUST NOT contain additional properties beyond those listed
- The JSON MUST be a valid RFC 7159 JSON object, not a JSON array or primitive
```

---

## 3. 输出解析与校验

### 3.1 解析流程

```
原始 LLM 文本
    │
    ▼
[1. 预处理] ──→ 去除 markdown 围栏（```json ... ```）
    │              修复常见 JSON 错误（尾部逗号、单引号）
    ▼
[2. JSON 解析] ──→ json.loads() / JSON.parse()
    │
    ▼
[3. Schema 校验] ──→ jsonschema.validate() / zod.parse()
    │
    ▼
[4. 语义校验] ──→ 业务规则（如 enum 值、范围、互斥字段）
    │
    ▼
[5. 类型转换] ──→ 转换为内部类型（datetime, Decimal, UUID）
    │
    ▼
  有效输出 / 错误处理
```

### 3.2 Python 校验示例

```python
import json
import jsonschema
from jsonschema import validate

AGENT_OUTPUT_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": ["search", "compute", "respond", "delegate"]
        },
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_results": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50
                }
            },
            "required": ["query"],
            "additionalProperties": False
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0
        }
    },
    "required": ["action", "parameters", "confidence"],
    "additionalProperties": False
}


def parse_agent_output(raw_text: str) -> dict:
    """解析并校验 LLM 结构化输出。抛出异常时由调用方重试或降级。"""
    # Step 1: 预处理 — 去除 markdown 围栏
    text = raw_text.strip()
    if text.startswith("```"):
        # 移除 ```json ... ``` 围栏
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    # Step 2: JSON 解析
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}") from e

    # Step 3: Schema 校验
    try:
        validate(instance=data, schema=AGENT_OUTPUT_SCHEMA)
    except jsonschema.ValidationError as e:
        raise ValueError(f"Schema validation failed: {e.message}") from e

    # Step 4: 语义校验（业务规则）
    if data["action"] == "respond" and not data["parameters"].get("query"):
        raise ValueError("action=respond requires non-empty parameters.query")

    if data["action"] != "search" and "max_results" in data["parameters"]:
        raise ValueError("max_results is only allowed for action=search")

    return data
```

### 3.3 TypeScript 校验示例

```typescript
import { z } from "zod";

const AgentOutputSchema = z.object({
  action: z.enum(["search", "compute", "respond", "delegate"]),
  parameters: z.object({
    query: z.string().min(1),
    max_results: z.number().int().min(1).max(50).optional(),
  }),
  confidence: z.number().min(0).max(1),
}).strict();

type AgentOutput = z.infer<typeof AgentOutputSchema>;

function parseAgentOutput(rawText: string): AgentOutput {
  // Step 1: strip markdown fences
  let text = rawText.trim();
  text = text.replace(/^```(?:json)?\s*\n?/i, "").replace(/\n?```\s*$/i, "");

  // Step 2: parse JSON
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch (e) {
    throw new Error(`Invalid JSON: ${(e as Error).message}`);
  }

  // Step 3: Zod validation + type coercion
  const result = AgentOutputSchema.safeParse(parsed);
  if (!result.success) {
    const issues = result.error.issues
      .map(i => `${i.path.join(".")}: ${i.message}`)
      .join("; ");
    throw new Error(`Schema validation failed: ${issues}`);
  }

  return result.data;
}
```

---

## 4. 代码参考

### 4.1 完整 Prompt 模板

```markdown
You are a reasoning agent that outputs decisions in structured JSON.

## Task
{user_query}

## Output Format
You MUST respond with a single JSON object. Do NOT include any text before or
after the JSON.

Schema:
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "properties": {
    "thought": {
      "type": "string",
      "description": "Your internal reasoning chain (not shown to user)"
    },
    "action": {
      "type": "string",
      "enum": ["search", "compute", "respond", "delegate"]
    },
    "parameters": {
      "type": "object",
      "properties": {
        "query": { "type": "string" },
        "max_results": {
          "type": "integer",
          "minimum": 1,
          "maximum": 50,
          "default": 10
        }
      },
      "required": ["query"],
      "additionalProperties": false
    },
    "confidence": {
      "type": "number",
      "minimum": 0.0,
      "maximum": 1.0,
      "description": "How confident you are that this action will succeed"
    }
  },
  "required": ["thought", "action", "parameters", "confidence"],
  "additionalProperties": false
}

## Constraints
- "action" MUST be one of: "search", "compute", "respond", "delegate"
- "confidence" MUST be in [0.0, 1.0]
- If "action" is "respond", "parameters.query" MUST be the final answer text
- If "action" is "search", "parameters.max_results" MAY be set (default 10)
- "thought" MUST be in Chinese if the user query is in Chinese
```

### 4.2 重试与降级机制

```python
import time
from typing import Optional

MAX_RETRIES = 3


def llm_structured_call(prompt: str, schema: dict, llm_callable) -> dict:
    """调用 LLM 并保证返回符合 schema 的结构化输出。"""
    last_error: Optional[str] = None

    for attempt in range(MAX_RETRIES):
        raw = llm_callable(prompt)
        try:
            return parse_agent_output(raw)
        except ValueError as e:
            last_error = str(e)
            # 追加错误信息让 LLM 自我修正
            prompt += (
                f"\n\n## Previous attempt error\n{last_error}\n"
                f"Please fix the issue and output ONLY valid JSON."
            )
            time.sleep(0.5 * (attempt + 1))  # 退避

    # 降级：返回一个安全的默认输出
    return {
        "thought": f"Failed after {MAX_RETRIES} retries: {last_error}",
        "action": "respond",
        "parameters": {"query": "I encountered an error processing your request."},
        "confidence": 0.0,
    }
```

---

## 5. 常见陷阱与对策

### 5.1 JSON 格式错误

| 错误 | 示例 | 对策 |
|------|------|------|
| 尾部逗号 | `{"a": 1,}` | 使用 `json.loads` 前用正则 `,\s*[}\]]` 替换 |
| 单引号 | `{'a': 1}` | 预处理替换单引号为双引号（注意字符串内单引号） |
| 注释残留 | `{"a": 1 /* comment */}` | 正则去除 `//` 和 `/* */` 注释 |
| 缺少引号 | `{a: 1}` | 严格校验，由 LLM 重试 |
| Markdown 围栏 | `\`\`\`json ... \`\`\`` | 预处理时 strip 首尾围栏 |
| 额外文本 | `Here is the JSON: {"a":1}` | 正则提取第一个 `{` 到最后一个 `}` |

### 5.2 字段缺失

**问题**：LLM 省略了某些 `required` 字段，尤其是布尔值或空数组。

**对策**：
- Schema 中明确 `required` 数组
- 校验时使用 `jsonschema.ValidationError` 捕获
- 考虑默认值兜底（仅对非关键字段）

### 5.3 类型错误

**问题**：`"max_results": "10"`（字符串而非整数），`"confidence": 0.5`（整数而非浮点数）。

**对策**：
- 严格类型校验（Python 的 `jsonschema` / TypeScript 的 `zod`）
- 类型宽松解析（`int("10")` 强制转换）仅用于降级路径
- 在 prompt 中强调类型约束：`"max_results" MUST be an integer, not a string`

### 5.4 枚举值越界

**问题**：LLM 生成了 `"action": "think"`，但 schema 只允许 `["search", "compute", "respond", "delegate"]`。

**对策**：
- Schema 中 `enum` 精确列出
- 校验时抛出明确错误信息，包含允许值列表
- 考虑模糊匹配降级（如 "search_web" → "search"）

### 5.5 嵌套过深

**问题**：Schema 超过 3 层嵌套时，LLM 容易遗漏中间字段或产生不一致的嵌套结构。

**对策**：
- Schema 尽量扁平化，不超过 3 层
- 使用 `$ref` 引用可复用子 schema，降低单段描述复杂度
- 对复杂嵌套结构，拆分为多次 LLM 调用（链式调用）

### 5.6 编码问题

**问题**：中文字符被转义为 `\uXXXX` 或截断。

**对策**：
- 设置 `ensure_ascii=False`（Python `json.dumps`）
- 在 prompt 中声明 "Output in UTF-8 plain text"

---

## 6. 进阶：工具调用模式的统一输出层

对于支持工具/函数调用的 LLM（如 OpenAI Functions、Claude Tool Use），结构化输出可以进一步提升一层抽象：

```python
# 将 Schema 注册为工具定义
tools = [
    {
        "type": "function",
        "function": {
            "name": "agent_decision",
            "description": "Output the agent's next decision",
            "parameters": AGENT_OUTPUT_SCHEMA,  # 复用同一 schema
        }
    }
]

# LLM 调用时强制工具调用
response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": prompt}],
    tools=tools,
    tool_choice={"type": "function", "function": {"name": "agent_decision"}},
)

# 直接提取结构化参数
tool_call = response.choices[0].message.tool_calls[0]
structured_output = json.loads(tool_call.function.arguments)
```

这种方法将格式保证从"prompt 约束"转移到"API 约束"，大幅降低解析失败率。

---

## 总结

结构化输出控制是 Agent 工程中的基础设施层。核心原则：

1. **Schema 先行**：先定义严格的 JSON Schema，再写 prompt
2. **校验双保险**：解析层 + Schema 校验层，缺一不可
3. **优雅降级**：解析失败时重试 → 类型宽松 → 默认输出，不要直接崩溃
4. **语义分离**：Schema 定义"格式"，prompt 定义"语义"，互不干扰
5. **利用工具调用**：尽可能使用 LLM 平台的原生函数调用能力，而非纯 prompt 约束
