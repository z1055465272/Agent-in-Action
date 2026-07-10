"""
01-basic-prompt.py — 基础提示工程 (Prompt Engineering) 演示

展示五大核心概念:
  1. 角色结构: system / user / assistant 三角色消息
  2. 模板变量: 用字符串模板实现动态参数注入
  3. 多种提示风格对比: zero-shot / few-shot / chain-of-thought / role-prompting / step-back
  4. 模拟 LLM 调用: 无需真实 API 即可运行
  5. 可直接执行: python 01-basic-prompt.py
"""

import re
import textwrap
from string import Template

# ==============================================================
# 1. 模拟 LLM 调用引擎
# ==============================================================

class SimulatedLLM:
    """一个基于规则的模式匹配 LLM 模拟器。

    根据提示内容中的关键词和句式,返回预设的"模拟回复",
    无需真实 API 即可演示 prompt engineering 的效果差异。
    """

    def __init__(self, model_name: str = "Simulated-GPT-4o") -> None:
        self.model_name = model_name

    def _keyword_match(self, text: str, keyword: str) -> bool:
        return keyword.lower() in text.lower()

    def _count_tokens(self, text: str) -> int:
        """粗略按英文单词+中文字符估算 token 数。"""
        words = re.findall(r"[a-zA-Z]+", text)
        chars = re.findall(r"[一-鿿]", text)
        return len(words) + len(chars) * 2

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
    ) -> dict[str, str]:
        """模拟 LLM chat completions 接口。

        Parameters
        ----------
        messages : list[dict[str, str]]
            格式: [{"role": "system", "content": "..."},
                   {"role": "user",   "content": "..."},
                   {"role": "assistant", "content": "..."}]
        temperature : float
            模拟"随机性",此处仅用于日志展示。

        Returns
        -------
        dict[str, str]
            {"role": "assistant", "content": "模拟回复文本"}
        """
        # 提取最后一条 user 消息用于匹配
        user_msg = ""
        sys_msg = ""
        for m in messages:
            if m["role"] == "user":
                user_msg = m["content"]
            elif m["role"] == "system":
                sys_msg = m["content"]

        prompt = user_msg
        reply = self._generate_reply(prompt, sys_msg)

        # 模拟返回格式
        return {
            "role": "assistant",
            "content": reply,
            "model": self.model_name,
            "usage": {
                "prompt_tokens": self._count_tokens(str(messages)),
                "completion_tokens": self._count_tokens(reply),
            },
        }

    def _generate_reply(self, prompt: str, system: str = "") -> str:
        """根据 prompt 关键词生成预设回复。"""

        # --- Chain-of-Thought 检测 ---
        if self._keyword_match(prompt, "一步一步") or self._keyword_match(
            prompt, "let's think step by step"
        ):
            return (
                "好的,我们一步一步来推理:\n\n"
                "1. 首先,分析问题中的已知条件。\n"
                "2. 其次,找出需要求解的目标变量。\n"
                "3. 然后,应用相关的公式或逻辑规则。\n"
                "4. 最后,验证结果的合理性。\n\n"
                "结论: 通过以上步骤,我们得到了可靠的答案。"
            )

        # --- Few-shot 检测 (示例中有例子) ---
        if self._keyword_match(prompt, "示例") or self._keyword_match(
            prompt, "例如"
        ):
            return (
                "参考你提供的示例模式:\n"
                "- 示例 1: 正向案例 (输入 A → 输出 B)\n"
                "- 示例 2: 边界案例 (输入 C → 输出 D)\n\n"
                "根据这些模式,当前输入应该输出: 分类结果为 Positive。"
            )

        # --- 角色扮演检测 ---
        if self._keyword_match(prompt, "扮演") or self._keyword_match(
            prompt, "你是一位"
        ):
            role = re.search(r"(?:扮演|你是一位)(\S+)", prompt)
            role_name = role.group(1) if role else "专家"
            return (
                f"作为{role_name},我从专业角度给出以下分析:\n\n"
                f"1. 基于{role_name}领域的核心原理...\n"
                f"2. 结合最佳实践,建议采取以下方案...\n"
                f"3. 同时需要注意的风险点包括...\n\n"
                f"希望以上{role_name}视角的分析对你有帮助。"
            )

        # --- Step-back 检测 ---
        if self._keyword_match(prompt, "退一步") or self._keyword_match(
            prompt, "更高层次的"
        ):
            return (
                "从更高层次审视这个问题:\n\n"
                "【抽象原则】该问题属于「分类决策」范畴。\n"
                "【通用模式】类似的决策问题通常遵循: "
                "收集证据 → 权衡利弊 → 做出选择 的框架。\n"
                "【领域迁移】在机器学习、商业分析、医疗诊断中,"
                "该框架都有广泛应用。\n\n"
                "回到具体问题,运用上述原则可以得出更稳健的结论。"
            )

        # --- 情感分析/分类 (默认匹配) ---
        if self._keyword_match(prompt, "情感") or self._keyword_match(
            prompt, "sentiment"
        ):
            return (
                "情感分析结果: Positive (正面)\n"
                "置信度: 0.92\n"
                "依据: 文本中出现 'excellent', 'amazing', 'love' 等积极词汇。"
            )

        # --- 摘要检测 ---
        if self._keyword_match(prompt, "摘要") or self._keyword_match(
            prompt, "总结"
        ):
            return (
                "【摘要】\n"
                "本文主要讨论了人工智能在医疗领域的应用,"
                "包括影像诊断、药物发现和个性化治疗三个方向。"
                "研究表明 AI 可将诊断准确率提升 20%-30%,"
                "但仍需要大量标注数据和临床验证。"
            )

        # --- 默认回复 ---
        return (
            "这是一个通用回复。我没有检测到特定的提示风格关键词。\n"
            "请尝试使用更明确的提示策略,例如:\n"
            "- 加入 '一步一步' 触发 CoT 推理\n"
            "- 提供示例触发 few-shot 学习\n"
            "- 指定角色 (扮演XX) 触发角色扮演\n"
            "- 使用 '退一步' 触发 step-back 思考"
        )


# ==============================================================
# 2. 提示词模板系统
# ==============================================================

class PromptTemplate:
    """基于 string.Template 的提示词模板,支持变量注入。"""

    def __init__(self, template_str: str) -> None:
        self._template = Template(template_str)

    def render(self, **kwargs: str) -> str:
        return self._template.substitute(**kwargs)


# ==============================================================
# 3. 提示词风格工厂
# ==============================================================

class PromptFactory:
    """提供不同风格的提示词构建方法。"""

    @staticmethod
    def zero_shot(task: str, query: str) -> list[dict[str, str]]:
        """零样本提示: 直接给出任务描述,无示例。"""
        return [
            {
                "role": "system",
                "content": f"你是一个有用的AI助手。请完成以下任务: {task}",
            },
            {"role": "user", "content": query},
        ]

    @staticmethod
    def few_shot(
        task: str, query: str, examples: list[tuple[str, str]]
    ) -> list[dict[str, str]]:
        """少样本提示: 在 user 消息中嵌入示例对。"""
        example_text = "参考以下示例:\n\n"
        for i, (inp, out) in enumerate(examples, 1):
            example_text += f"示例 {i}:\n输入: {inp}\n输出: {out}\n\n"
        example_text += f"现在请分析下面的内容:\n{query}"
        return [
            {"role": "system", "content": f"任务: {task}"},
            {"role": "user", "content": example_text},
        ]

    @staticmethod
    def chain_of_thought(task: str, query: str) -> list[dict[str, str]]:
        """思维链提示: 引导模型逐步推理。"""
        prompt = (
            f"任务: {task}\n\n"
            f"{query}\n\n"
            "让我们一步一步思考,给出详细的推理过程。"
        )
        return [
            {"role": "system", "content": "你是一个擅长逐步推理的AI助手。"},
            {"role": "user", "content": prompt},
        ]

    @staticmethod
    def role_prompting(
        role: str, task: str, query: str
    ) -> list[dict[str, str]]:
        """角色扮演提示: 为模型赋予特定身份。"""
        return [
            {
                "role": "system",
                "content": (
                    f"你是一位{role}。请以{role}的身份回答下面的问题。"
                    f"在回答中体现{role}的专业视角和术语。"
                ),
            },
            {"role": "user", "content": f"【{task}】\n{query}"},
        ]

    @staticmethod
    def step_back(task: str, query: str) -> list[dict[str, str]]:
        """退一步思考: 先抽象再具体。"""
        prompt = (
            f"任务: {task}\n\n{query}\n\n"
            "请先退一步,从更高层次分析这个问题的本质是什么,"
            "它属于哪一类问题,有什么通用的解决原则。"
            "然后再回到具体细节给出答案。"
        )
        return [
            {
                "role": "system",
                "content": "你擅长先抽象再具体的分析方式。",
            },
            {"role": "user", "content": prompt},
        ]


# ==============================================================
# 4. 演示主程序
# ==============================================================

def print_separator(title: str) -> None:
    """打印带标题的分隔线。"""
    width = 70
    print("\n" + "=" * width)
    print(f"  {title}")
    print("=" * width)


def demo_role_structure() -> None:
    """演示 1: 角色结构 (system/user/assistant)。"""
    print_separator("1. 角色结构演示 (System / User / Assistant)")

    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": "你是一个专业的数学导师。请用简单易懂的方式解释概念。",
        },
        {
            "role": "user",
            "content": "请解释什么是贝叶斯定理?",
        },
    ]
    print(f"[System] {messages[0]['content']}")
    print(f"[User]   {messages[1]['content']}")

    llm = SimulatedLLM()
    reply = llm.chat(messages)
    print(f"[Assistant] {reply['content']}")
    print(f"[Usage]     prompt_tokens={reply['usage']['prompt_tokens']}, "
          f"completion_tokens={reply['usage']['completion_tokens']}")


def demo_template_variables() -> None:
    """演示 2: 模板变量。"""
    print_separator("2. 模板变量演示")

    template_str = (
        "你是一个${role}。\n"
        "请用${language}回答。\n"
        "用户的问题是: ${question}\n"
        "请提供${style}的回复。"
    )
    tmpl = PromptTemplate(template_str)

    rendered = tmpl.render(
        role="AI编程助手",
        language="简洁的技术中文",
        question="Python中list和tuple的区别是什么?",
        style="包含代码示例",
    )
    print("[渲染后的提示词]")
    print(rendered)

    llm = SimulatedLLM()
    messages = [{"role": "user", "content": rendered}]
    reply = llm.chat(messages)
    print(f"\n[Assistant]\n{reply['content']}")


def demo_styles_comparison() -> None:
    """演示 3: 五种提示风格对比。"""
    print_separator("3. 提示风格对比")
    task = "情感分析"
    query = "This product is excellent! I absolutely love it."

    factory = PromptFactory()
    llm = SimulatedLLM()

    styles = [
        ("Zero-shot (零样本)", factory.zero_shot(task, query)),
        (
            "Few-shot (少样本)",
            factory.few_shot(
                task,
                query,
                [
                    ("Terrible service.", "Negative"),
                    ("It's okay, nothing special.", "Neutral"),
                ],
            ),
        ),
        ("Chain-of-Thought (思维链)", factory.chain_of_thought(task, query)),
        (
            "Role-prompting (角色扮演)",
            factory.role_prompting("资深语言学家", task, query),
        ),
        ("Step-back (退一步思考)", factory.step_back(task, query)),
    ]

    for style_name, messages in styles:
        print(f"\n  --- {style_name} ---")
        # 只打印 user 消息的第一行/前 60 字符
        for m in messages:
            if m["role"] == "user":
                preview = m["content"][:60].replace("\n", " ")
                print(f"  User: {preview}...")
        reply = llm.chat(messages)
        print(f"  Response: {reply['content'][:80]}...")


def demo_custom_pipeline() -> None:
    """演示 4: 自定义组合 — 模板+角色+CoT。"""
    print_separator("4. 综合示例: 模板 + 角色扮演 + 思维链")

    tmpl = PromptTemplate(
        "你是一位${role}。\n"
        "任务: ${task}\n"
        "用户提问: ${query}\n"
        "要求: ${requirement}"
    )
    prompt_text = tmpl.render(
        role="资深数据科学家",
        task="解释过拟合 (overfitting) 及其解决方案",
        query="我的模型在训练集上准确率 99%,但测试集只有 72%,怎么办?",
        requirement="先用通俗比喻解释,再给出技术方案,最后给出代码建议。",
    )

    messages = [
        {
            "role": "system",
            "content": "你是一位耐心且专业的数据科学家,擅长用比喻解释复杂概念。",
        },
        {"role": "user", "content": prompt_text},
    ]

    print("[System]", messages[0]["content"])
    print("[User  ]", prompt_text[:80] + "...")

    llm = SimulatedLLM()
    reply = llm.chat(messages)
    print(f"\n[Assistant]\n{reply['content']}")


# ==============================================================
# 5. 入口
# ==============================================================

def main() -> None:
    print(
        textwrap.dedent("""\
        ╔══════════════════════════════════════════════════════════╗
        ║          Basic Prompt Engineering 演示                  ║
        ║  核心概念: 角色结构 | 模板变量 | 提示风格对比           ║
        ╚══════════════════════════════════════════════════════════╝
        """)
    )

    demo_role_structure()
    demo_template_variables()
    demo_styles_comparison()
    demo_custom_pipeline()

    print("\n" + "=" * 70)
    print("  演示结束。所有回复均由 SimulatedLLM 模拟生成。")
    print("  将 SimulatedLLM 替换为真实的 API 调用即可投入生产。")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
