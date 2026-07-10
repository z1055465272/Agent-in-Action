"""
上下文管理 - 方案四：Token 预算分配
===================================
给上下文的不同部分分配固定的 Token 额度，精细化管理。

核心思路：
  1. 将上下文分为系统提示、工具定义、对话历史等部分
  2. 每个部分有独立的 Token 预算上限
  3. 超出预算时按优先级降级处理（压缩或丢弃）
  4. 支持动态调整和实时监控

运行方式：
  python 04-token-budget.py

输出：
  模拟 12 轮对话，展示预算分配、使用监控和触发压缩。
"""

import json
from enum import IntEnum


def estimate_tokens(text: str) -> int:
    """估算 Token 数量"""
    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len([w for w in text.split() if w.isascii()])
    return chinese_chars * 2 + int(english_words * 1.3)


# ============================================================
# Token 预算管理器
# ============================================================
class Priority(IntEnum):
    """优先级枚举（数字越小优先级越高）"""
    CRITICAL = 0     # 系统提示、安全指令
    HIGH = 1         # 当前输入、工具调用结果
    MEDIUM = 2       # 关键上下文（订单号、用户ID）
    LOW = 3          # 最近对话历史
    BACKGROUND = 4   # 摘要、非关键信息


class TokenBudget:
    """
    Token 预算分配器

    管理上下文中不同部分的 Token 配额，支持：
    - 额度分配和检查
    - 优先级降级
    - 动态调整
    - 使用统计
    """

    def __init__(self, total_budget: int):
        self.total_budget = total_budget
        self.sections: dict[str, dict] = {}  # name -> {max, used, priority}
        self.history = []  # 记录历史使用情况

    def add_section(self, name: str, max_tokens: int, priority: Priority):
        """添加一个预算部分"""
        self.sections[name] = {
            "max": max_tokens,
            "used": 0,
            "priority": priority,
            "overflow_count": 0,
        }

    def can_fit(self, section: str, tokens: int) -> bool:
        """检查某个部分能否容纳 tokens"""
        if section not in self.sections:
            return False
        sec = self.sections[section]
        return sec["used"] + tokens <= sec["max"]

    def add(self, section: str, tokens: int) -> bool:
        """尝试添加 tokens，成功返回 True，超限返回 False"""
        if section not in self.sections:
            return False
        sec = self.sections[section]
        if sec["used"] + tokens <= sec["max"]:
            sec["used"] += tokens
            return True
        sec["overflow_count"] += 1
        return False

    def reset_section(self, section: str):
        """重置某个部分的 used 计数"""
        if section in self.sections:
            self.sections[section]["used"] = 0

    def get_usage(self, section: str) -> dict:
        """获取某个部分的使用情况"""
        if section not in self.sections:
            return {}
        sec = self.sections[section]
        return {
            "used": sec["used"],
            "max": sec["max"],
            "remaining": sec["max"] - sec["used"],
            "percentage": round(sec["used"] / sec["max"] * 100, 1),
            "priority": sec["priority"].name,
        }

    def get_total_used(self) -> int:
        """获取总使用 Token 数"""
        return sum(sec["used"] for sec in self.sections.values())

    def get_summary(self) -> dict:
        """获取完整的预算使用摘要"""
        total_used = self.get_total_used()
        return {
            "total_budget": self.total_budget,
            "total_used": total_used,
            "remaining": self.total_budget - total_used,
            "percentage": round(total_used / self.total_budget * 100, 1),
            "sections": {
                name: self.get_usage(name)
                for name in self.sections
            },
        }

    def find_overflow_sections(self) -> list[str]:
        """查找超限的部分"""
        return [
            name for name, sec in self.sections.items()
            if sec["used"] > sec["max"] * 0.9  # 超过 90% 就预警
        ]

    def find_low_priority_sections(self, threshold: Priority = Priority.LOW) -> list[str]:
        """查找低于指定优先级的可降级部分"""
        return [
            name for name, sec in self.sections.items()
            if sec["priority"] >= threshold
        ]


# ============================================================
# 模拟 LLM 调用
# ============================================================
def llm_call(messages: list[dict]) -> str:
    """模拟 LLM 调用"""
    user_msg = messages[-1]["content"] if messages else ""

    responses = {
        "我的订单 #12345 什么时候发货？": "您的订单 #12345 已于 3月15日发货，预计3月18日送达。",
        "收货地址是哪里？": "您的收货地址是：北京市朝阳区建国路88号。",
        "我想改地址到上海": "已修改为上海市浦东新区陆家嘴环路1000号。",
        "运费有变化吗": "免运费，修改地址不影响。",
        "物流单号是多少": "SF1234567890。",
        "#67890 到哪了": "正在运输中，预计3月20日送达。",
        "改成次日达": "已改为次日达，额外费用15元已支付。",
        "查询 #12345 最新物流": "已到达北京分拣中心，预计今天送达。",
        "不在家怎么办": "快递员会电话联系，可放快递柜。",
        "好的谢谢": "不客气！还有其他问题吗？",
        "我想退货": "已发起退货流程，请将商品寄回。",
        "退货地址是": "上海市松江区仓储中心B区。",
    }

    default = f"收到：'{user_msg[:15]}...'"
    return responses.get(user_msg, default)


# ============================================================
# Token 预算上下文管理器
# ============================================================
class TokenBudgetContextManager:
    """
    基于 Token 预算的上下文管理器。

    给系统提示、工具定义、对话历史等部分分配预算，
    超出时按优先级降级处理。
    """

    def __init__(self, system_prompt: str, total_budget: int = 6000):
        self.system_prompt = system_prompt
        self.budget = TokenBudget(total_budget)

        # 分配预算
        self.budget.add_section("system", 500, Priority.CRITICAL)
        self.budget.add_section("tools", 1000, Priority.HIGH)
        self.budget.add_section("history", 3000, Priority.LOW)
        self.budget.add_section("input", 500, Priority.HIGH)
        self.budget.add_section("state", 500, Priority.MEDIUM)
        self.budget.add_section("reserved", 500, Priority.CRITICAL)

        self.history: list[dict] = []
        self.compression_count = 0

    def add_message(self, role: str, content: str):
        """添加消息到历史"""
        tokens = estimate_tokens(content)
        if self.budget.can_fit("history", tokens):
            self.history.append({"role": role, "content": content, "tokens": tokens})
            self.budget.add("history", tokens)
        else:
            # 历史预算不足，尝试压缩
            self._compress_history()

    def _compress_history(self):
        """压缩历史：将最早的消息合并为摘要"""
        if len(self.history) < 4:
            return

        # 取最早的两轮对话压缩
        to_compress = self.history[:4]
        compressed_tokens = sum(m["tokens"] for m in to_compress)

        summary_text = f"[压缩摘要: {' | '.join(m['content'][:20] for m in to_compress)}]"
        summary_tokens = estimate_tokens(summary_text)

        # 更新预算
        self.budget.add("history", -compressed_tokens)  # 释放 Token
        self.budget.add("history", summary_tokens)

        # 替换历史
        self.history = [{"role": "system", "content": summary_text, "tokens": summary_tokens}] + self.history[4:]

        self.compression_count += 1

    def build_messages(self, user_input: str) -> list[dict]:
        """构建消息列表"""
        messages = [{"role": "system", "content": self.system_prompt}]

        # 工具定义（模拟）
        if self.budget.can_fit("tools", 0):
            messages.append({
                "role": "system",
                "content": "可用工具: search_order(query), modify_address(order_id, address)",
            })

        # 历史
        for msg in self.history:
            messages.append({"role": msg["role"], "content": msg["content"]})

        # 当前输入
        messages.append({"role": "user", "content": user_input})

        return messages

    def chat(self, user_input: str) -> str:
        """处理用户输入"""
        # 记录用户输入到预算
        input_tokens = estimate_tokens(user_input)
        self.budget.add("input", input_tokens)

        # 构建消息并调用 LLM
        messages = self.build_messages(user_input)
        response = llm_call(messages)

        # 添加本次对话到历史
        self.add_message("user", user_input)
        self.add_message("assistant", response)

        return response

    def status(self) -> dict:
        """返回当前状态"""
        budget_summary = self.budget.get_summary()
        return {
            "budget": budget_summary,
            "history_count": len(self.history),
            "compression_count": self.compression_count,
            "overflow_sections": self.budget.find_overflow_sections(),
        }


# ============================================================
# 运行演示
# ============================================================
def main():
    print("=" * 70)
    print("  上下文管理 —— 方案四：Token 预算分配")
    print("=" * 70)

    manager = TokenBudgetContextManager(
        system_prompt="你是一个专业的电商客服助手。回答要简洁、准确、友好。",
        total_budget=6000,
    )

    print(f"\n预算配置:")
    print(f"{'部分':<10} {'预算':>8} {'优先级':<12}")
    print(f"{'─' * 35}")
    for name, sec in manager.budget.sections.items():
        print(f"{name:<10} {sec['max']:>6} Token  {sec['priority'].name:<12}")
    print(f"{'总计':<10} {manager.budget.total_budget:>6} Token")
    print(f"\n{'=' * 70}")

    # 模拟 12 轮对话
    questions = [
        "我的订单 #12345 什么时候发货？",
        "收货地址是哪里？",
        "我想改地址到上海",
        "运费有变化吗",
        "物流单号是多少",
        "#67890 到哪了",
        "改成次日达",
        "查询 #12345 最新物流",
        "不在家怎么办",
        "好的谢谢",
        "我想退货",
        "退货地址是",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 70}")
        print(f"第 {i} 轮对话")
        print(f"{'─' * 70}")

        response = manager.chat(question)
        status = manager.status()

        print(f"用户: {question}")
        print(f"助手: {response}")

        # 显示预算使用
        budget = status["budget"]
        print(f"\n预算使用: ", end="")
        parts = []
        for name, usage in budget["sections"].items():
            parts.append(f"{name}({usage['used']}/{usage['max']})")
        print(f"{' + '.join(parts)} = {budget['total_used']}/{budget['total_budget']}")

        if status["overflow_sections"]:
            print(f"⚠️  超限预警: {', '.join(status['overflow_sections'])}")

        if status["compression_count"] > 0:
            print(f"📦 压缩次数: {status['compression_count']}")

    # 总结
    print(f"\n{'=' * 70}")
    print("  运行总结")
    print(f"{'=' * 70}")
    status = manager.status()
    budget = status["budget"]

    print(f"\n最终预算使用:")
    for name, usage in budget["sections"].items():
        bar = "█" * int(usage["percentage"] / 5) + "░" * (20 - int(usage["percentage"] / 5))
        print(f"  {name:<10} |{bar}| {usage['used']:>4}/{usage['max']:<4} ({usage['percentage']}%) [{usage['priority']}]")

    print(f"\n总使用: {budget['total_used']}/{budget['total_budget']} ({budget['percentage']}%)")
    print(f"历史消息: {status['history_count']} 条")
    print(f"压缩次数: {status['compression_count']}")

    print(f"\n✅ 优点：精细化管理，优先级保障，可观测")
    print(f"❌ 缺点：配置复杂，需要调参")
    print(f"\n💡 下一步：尝试方案五 —— 混合策略（企业级）")


if __name__ == "__main__":
    main()
