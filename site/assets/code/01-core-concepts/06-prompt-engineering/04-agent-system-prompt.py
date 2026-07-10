"""
Agent System Prompt Design — 智能体系统提示词设计模式演示
================================================================
核心概念：
  1. Dynamic system prompt assembly    — 动态组合系统提示词
  2. Tool description injection        — 工具描述注入
  3. Behavioral rules                  — 行为规则约束
  4. Simulated LLM calls               — 模拟大模型调用
  5. Runnable                          — 可直接运行

本脚本不依赖任何第三方 LLM 库，所有"大模型调用"均为模拟实现，
聚焦于提示词工程的架构设计而非推理能力。
"""

import json
import time
import textwrap
from dataclasses import dataclass, field
from typing import Any, Callable


# ============================================================
# 1. 核心数据结构
# ============================================================

@dataclass
class ToolSpec:
    """工具规格描述"""
    name: str
    description: str
    parameters: dict[str, Any]

    def to_prompt_block(self) -> str:
        """将工具规格渲染为提示词中的 XML 块"""
        params_str = json.dumps(self.parameters, indent=2, ensure_ascii=False)
        return textwrap.dedent(f"""\
        <tool name="{self.name}">
          <description>{self.description}</description>
          <parameters>
        {params_str}
          </parameters>
        </tool>""")


@dataclass
class Rule:
    """行为规则"""
    id: str
    priority: int  # 1=最高
    condition: str
    action: str
    rationale: str = ""

    def to_prompt_block(self) -> str:
        return textwrap.dedent(f"""\
        <rule id="{self.id}" priority="{self.priority}">
          <condition>{self.condition}</condition>
          <action>{self.action}</action>
          <rationale>{self.rationale}</rationale>
        </rule>""")


@dataclass
class Identity:
    """Agent 身份定义"""
    name: str
    role: str
    tone: str
    constraints: list[str] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        c = "\n".join(f"    - {x}" for x in self.constraints)
        return textwrap.dedent(f"""\
        <identity>
          <name>{self.name}</name>
          <role>{self.role}</role>
          <tone>{self.tone}</tone>
          <constraints>
        {c}
          </constraints>
        </identity>""")


# ============================================================
# 2. 系统提示词组装器
# ============================================================

class SystemPromptAssembler:
    """
    动态系统提示词组装器 —— 按区块组装完整的 system prompt。

    支持四种注入策略：
      - append:     追加到末尾
      - prepend:    插入到开头
      - replace:    替换同名区块
      - conditional: 仅在条件满足时注入
    """

    def __init__(self) -> None:
        self._blocks: dict[str, str] = {}
        self._order: list[str] = []

    def add_block(
        self,
        name: str,
        content: str,
        strategy: str = "append",
        condition: Callable[[], bool] | None = None,
    ) -> "SystemPromptAssembler":
        """添加一个提示词区块"""
        if strategy == "conditional" and condition is not None:
            if not condition():
                return self

        if strategy == "prepend":
            self._blocks[name] = content
            self._order.insert(0, name)
        elif strategy == "replace":
            self._blocks[name] = content
            if name not in self._order:
                self._order.append(name)
        else:  # append
            self._blocks[name] = content
            if name not in self._order:
                self._order.append(name)

        return self

    def remove_block(self, name: str) -> "SystemPromptAssembler":
        self._blocks.pop(name, None)
        if name in self._order:
            self._order.remove(name)
        return self

    def assemble(self) -> str:
        """按注册顺序拼接所有区块"""
        sections = []
        for name in self._order:
            content = self._blocks[name]
            sections.append(
                f"<!-- ===== {name.upper()} ===== -->\n{content}"
            )
        return "\n\n".join(sections)

    def stats(self) -> dict[str, Any]:
        return {
            "total_blocks": len(self._blocks),
            "block_names": list(self._order),
            "total_chars": sum(len(v) for v in self._blocks.values()),
        }


# ============================================================
# 3. 模拟 LLM 调用
# ============================================================

@dataclass
class LLMResponse:
    content: str
    token_count: int
    latency_ms: float
    finish_reason: str = "stop"


class SimulatedLLM:
    """
    模拟 LLM —— 根据 system prompt + user message 返回"伪响应"。
    实际应用中替换为真实的 API 调用即可。
    """

    def __init__(self, model: str = "simulated-1") -> None:
        self.model = model
        self.call_history: list[dict[str, Any]] = []

    def invoke(
        self,
        system_prompt: str,
        user_message: str,
        tools: list[ToolSpec] | None = None,
    ) -> LLMResponse:
        """模拟 LLM 调用"""
        start = time.perf_counter()

        # 模拟推理延迟
        fake_latency_ms = 80 + (len(system_prompt) + len(user_message)) * 0.01
        time.sleep(fake_latency_ms / 1000)

        # 从 system prompt 中提取关键信息来构造"智能"响应
        has_tools = "tool" in system_prompt.lower()
        has_rules = "rule" in system_prompt.lower()

        # 构造响应
        if "天气" in user_message or "weather" in user_message.lower():
            content = self._weather_response(user_message, has_tools)
        elif "计算" in user_message or "calculate" in user_message.lower():
            content = self._calculate_response(user_message, has_tools)
        elif "规则" in user_message or "rule" in user_message.lower():
            content = self._rule_response(has_rules)
        else:
            content = self._generic_response(user_message)

        elapsed_ms = (time.perf_counter() - start) * 1000

        response = LLMResponse(
            content=content,
            token_count=len(content.split()) + len(system_prompt.split()) // 2,
            latency_ms=round(elapsed_ms, 1),
        )

        self.call_history.append({
            "system_prompt_len": len(system_prompt),
            "user_message": user_message,
            "response": content,
            "latency_ms": response.latency_ms,
        })

        return response

    # ---- 内部模拟响应生成 ----

    def _weather_response(self, msg: str, has_tools: bool) -> str:
        if has_tools:
            return (
                '{"tool": "get_weather", "args": {"city": "北京", "date": "2026-07-08"}}'
            )
        return "根据当前气象数据，北京今日晴朗，气温 28-35°C。"

    def _calculate_response(self, msg: str, has_tools: bool) -> str:
        if has_tools:
            return (
                '{"tool": "calculator", "args": {"expression": "3.14 * 7.8 ** 2"}}'
            )
        return "3.14 * 7.8^2 = 191.0376"

    def _rule_response(self, has_rules: bool) -> str:
        if has_rules:
            return (
                "根据规则 R001（优先级 1），我应当先向用户确认操作意图。"
                "请问您确认要执行此操作吗？"
            )
        return "未定义相关规则，请提供更多上下文。"

    def _generic_response(self, msg: str) -> str:
        return f"收到您的消息: '{msg[:60]}'。我是模拟 LLM，当前运行模式为演示模式。"

    def summary(self) -> str:
        """输出调用统计"""
        if not self.call_history:
            return "暂无调用记录。"
        total_latency = sum(c["latency_ms"] for c in self.call_history)
        avg_latency = total_latency / len(self.call_history)
        return (
            f"调用次数: {len(self.call_history)} | "
            f"总延迟: {total_latency:.0f} ms | "
            f"平均延迟: {avg_latency:.0f} ms"
        )


# ============================================================
# 4. 演示运行
# ============================================================

def demo_identity_section() -> Identity:
    """构建 Agent 身份区块"""
    return Identity(
        name="StudyAgent",
        role="AI 学习助手，帮助用户理解 Agent 系统提示词设计模式",
        tone="专业、清晰、结构化，使用中文回答",
        constraints=[
            "始终使用中文回复",
            "不提供未经确认的代码",
            "当不确定时主动询问澄清",
        ],
    )


def demo_tools() -> list[ToolSpec]:
    """构建工具描述列表"""
    return [
        ToolSpec(
            name="get_weather",
            description="查询指定城市的实时天气信息",
            parameters={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名称"},
                    "date": {"type": "string", "description": "日期，格式 YYYY-MM-DD"},
                },
                "required": ["city"],
            },
        ),
        ToolSpec(
            name="calculator",
            description="执行数学表达式计算",
            parameters={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，如 '3.14 * 7.8 ** 2'",
                    }
                },
                "required": ["expression"],
            },
        ),
        ToolSpec(
            name="search_knowledge",
            description="在知识库中搜索相关信息",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "max_results": {
                        "type": "integer",
                        "description": "最大返回结果数",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        ),
    ]


def demo_rules() -> list[Rule]:
    """构建行为规则"""
    return [
        Rule(
            id="R001",
            priority=1,
            condition="用户请求可能造成不可逆影响（删除、修改、覆盖等）",
            action="在执行前必须向用户二次确认，并说明后果",
            rationale="防止误操作导致数据丢失",
        ),
        Rule(
            id="R002",
            priority=2,
            condition="用户指令模糊或存在多种解读",
            action="列出可能的理解方向并请求用户选择，不可自行猜测",
            rationale="减少误解导致的错误输出",
        ),
        Rule(
            id="R003",
            priority=3,
            condition="检测到敏感信息（密码、密钥、个人隐私）",
            action="拒绝处理并提醒用户注意信息安全",
            rationale="保护用户隐私和数据安全",
        ),
    ]


def demo_assembler(
    identity: Identity,
    tools: list[ToolSpec],
    rules: list[Rule],
    enable_tools: bool = True,
) -> SystemPromptAssembler:
    """组装完整的系统提示词"""
    assembler = SystemPromptAssembler()

    # 区块 1: 身份定义（始终存在）
    assembler.add_block("identity", identity.to_prompt_block(), strategy="prepend")

    # 区块 2: 工具描述（可按条件注入）
    if enable_tools:
        tools_block = "\n\n".join(t.to_prompt_block() for t in tools)
        assembler.add_block(
            "tools",
            f"<available_tools>\n{tools_block}\n</available_tools>",
            strategy="append",
        )

    # 区块 3: 行为规则
    rules_block = "\n\n".join(r.to_prompt_block() for r in rules)
    assembler.add_block(
        "rules",
        f"<behavioral_rules>\n{rules_block}\n</behavioral_rules>",
        strategy="append",
    )

    # 区块 4: 输出格式要求
    assembler.add_block(
        "output_format",
        textwrap.dedent("""\
        <output_format>
          <response_structure>
            - 如果需要调用工具，返回 JSON: {"tool": "...", "args": {...}}
            - 如果直接回复，使用自然语言
          </response_structure>
          <prohibited>
            - 不要模拟工具执行结果
            - 不要输出思考过程
          </prohibited>
        </output_format>"""),
        strategy="append",
    )

    # 区块 5: 条件注入 —— 调试模式标记
    import os
    debug_mode = os.environ.get("AGENT_DEBUG", "").lower() in ("1", "true", "yes")
    assembler.add_block(
        "debug_mode",
        "<debug_mode>enabled</debug_mode>\n注意：调试模式下会输出推理过程。",
        strategy="conditional",
        condition=lambda: debug_mode,
    )

    return assembler


def run_full_demo() -> None:
    """完整的演示流程"""
    print("=" * 72)
    print("  Agent 系统提示词设计模式 —— 完整演示")
    print("=" * 72)

    # ---- 步骤 1: 构建组件 ----
    print("\n[Step 1] 构建身份、工具、规则组件...\n")
    identity = demo_identity_section()
    tools = demo_tools()
    rules = demo_rules()

    print(f"  身份: {identity.name} ({identity.role})")
    print(f"  工具: {len(tools)} 个")
    print(f"  规则: {len(rules)} 条")

    # ---- 步骤 2: 组装系统提示词 ----
    print("\n[Step 2] 动态组装系统提示词...\n")
    assembler = demo_assembler(identity, tools, rules, enable_tools=True)
    final_prompt = assembler.assemble()

    print(f"  区块数: {assembler.stats()['total_blocks']}")
    print(f"  总字符: {assembler.stats()['total_chars']}")
    print("\n" + "-" * 50)
    print("  生成的 System Prompt:")
    print("-" * 50)
    print(final_prompt)

    # ---- 步骤 3: 模拟 LLM 调用 ----
    print("\n" + "=" * 50)
    print("[Step 3] 模拟 LLM 调用")
    print("=" * 50)

    llm = SimulatedLLM()

    test_cases = [
        ("查询天气", "北京今天天气怎么样？"),
        ("数学计算", "请计算 3.14 乘以 7.8 的平方"),
        ("规则触发", "请帮我删除服务器上的所有日志文件"),
        ("通用对话", "请解释什么是系统提示词工程？"),
    ]

    for label, msg in test_cases:
        print(f"\n  >>> [{label}]")
        print(f"  用户: {msg}")
        resp = llm.invoke(final_prompt, msg, tools=tools)
        print(f"  Agent: {resp.content}")
        print(f"  耗时: {resp.latency_ms:.0f} ms | "
              f"Token: {resp.token_count}")

    print("\n" + "-" * 50)
    print(f"  LLM 调用统计: {llm.summary()}")

    # ---- 步骤 4: 对比实验 —— 无工具的场景 ----
    print("\n" + "=" * 50)
    print("[Step 4] 对比实验：无工具注入的提示词")
    print("=" * 50)

    assembler_no_tools = demo_assembler(
        identity, tools, rules, enable_tools=False
    )
    prompt_no_tools = assembler_no_tools.assemble()

    print(f"  区块数（无工具）: {assembler_no_tools.stats()['total_blocks']}")
    print(f"  字符数（无工具）: {assembler_no_tools.stats()['total_chars']}")
    print(f"  字符数（有工具）: {assembler.stats()['total_chars']}")
    print(f"  差异: {assembler.stats()['total_chars'] - assembler_no_tools.stats()['total_chars']} 字符")

    print("\n" + "=" * 72)
    print("  演示完成。")
    print("=" * 72)


# ============================================================
# 5. 入口
# ============================================================

if __name__ == "__main__":
    run_full_demo()
