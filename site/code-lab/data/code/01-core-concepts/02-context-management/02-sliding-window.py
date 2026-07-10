"""
上下文管理 - 方案二：滑动窗口
=============================
只保留最近的 N 轮对话，超出窗口的旧历史被丢弃。

核心思路：
  维护一个固定大小的窗口，当历史超过窗口大小时，
  丢弃最早的对话（先进先出），只保留最近的 N 轮。

运行方式：
  python 02-sliding-window.py

输出：
  模拟 15 轮对话，展示窗口如何滑动、旧信息如何丢失。
"""

import json


# ============================================================
# 模拟 LLM 调用（不需要 API Key）
# ============================================================
def llm_call(messages: list[dict]) -> str:
    """模拟 LLM 调用"""
    user_msg = messages[-1]["content"] if messages else ""

    responses = {
        "我的订单 #12345 什么时候发货？": "您的订单 #12345 已于 3月15日发货，预计3月18日送达。",
        "收货地址是哪里？": "您的收货地址是：北京市朝阳区建国路88号。",
        "我想改地址，能改成上海市浦东新区吗？": "已为您将收货地址修改为上海市浦东新区。",
        "运费会有变化吗？": "您的订单免运费，修改地址不会产生额外费用。",
        "物流单号是什么？": "物流单号是 SF1234567890。",
        "预计什么时候到？": "预计3月18日下午2点前送达。",
        "如果不在家怎么办？": "快递员会联系您，也可以放在快递柜。",
        "可以改公司地址吗？": "已改为：北京市海淀区中关村软件园B座。",
        "我之前改过地址吗？": "抱歉，我不确定您是否改过地址。",  # 窗口滑动后丢失了信息！
        "那我的地址是哪里？": "请提供您的订单号，我帮您查询。",  # 窗口滑动后丢失了信息！
        "我之前问过订单 #12345 的发货情况吗？": "抱歉，我不记得之前的对话了。",  # 窗口滑动后丢失了信息！
        "这个订单的收件人是谁？": "我无法确认，请提供更多信息。",
        "能帮我查一下历史记录吗？": "请提供订单号，我重新查询。",
        "我之前申请过退货吗？": "我不确定，请说明您要退货的订单号。",
        "好的，我再问一下 #67890 的状态": "请提供订单号，我帮您查询。",
    }

    default = f"收到：'{user_msg[:15]}...'"
    return responses.get(user_msg, default)


def estimate_tokens(text: str) -> int:
    """估算 Token 数量"""
    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len([w for w in text.split() if w.isascii()])
    return chinese_chars * 2 + int(english_words * 1.3)


# ============================================================
# 滑动窗口上下文管理器
# ============================================================
class SlidingWindowContextManager:
    """
    滑动窗口上下文管理器 —— 只保留最近的 N 轮对话。

    参数:
        window_size: 保留的对话轮数（一轮 = 一问一答）
        token_based: 如果为 True，则基于 Token 数而非轮数
        max_tokens: token_based 模式下的最大 Token 数
    """

    def __init__(
        self,
        system_prompt: str,
        window_size: int = 5,
        token_based: bool = False,
        max_tokens: int = 4000,
    ):
        self.system_prompt = system_prompt
        self.window_size = window_size
        self.token_based = token_based
        self.max_tokens = max_tokens
        self.history: list[dict] = []

    def add_message(self, role: str, content: str):
        """添加一条消息，如果超过窗口则丢弃最早的消息"""
        self.history.append({"role": role, "content": content})

        if self.token_based:
            # 基于 Token 数的窗口管理
            while self._total_tokens() > self.max_tokens:
                self.history.pop(0)
        else:
            # 基于轮数的窗口管理（每轮 = user + assistant 两条消息）
            if len(self.history) > self.window_size * 2:
                # 丢弃最早的两条消息（一轮对话）
                self.history.pop(0)
                self.history.pop(0)

    def _total_tokens(self) -> int:
        """计算历史总 Token 数"""
        return sum(estimate_tokens(msg["content"]) for msg in self.history)

    def build_messages(self, user_input: str) -> list[dict]:
        """构建 messages 列表"""
        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history,
            {"role": "user", "content": user_input},
        ]
        return messages

    def total_tokens(self, messages: list[dict]) -> int:
        """计算消息列表的总 Token 数"""
        total = 0
        for msg in messages:
            total += estimate_tokens(msg["content"])
        return total

    def chat(self, user_input: str) -> str:
        """处理用户输入"""
        messages = self.build_messages(user_input)
        response = llm_call(messages)

        self.add_message("user", user_input)
        self.add_message("assistant", response)

        return response

    def status(self) -> dict:
        """返回当前状态"""
        return {
            "history_rounds": len(self.history) // 2,
            "history_messages": len(self.history),
            "window_size": self.window_size,
            "total_tokens": self._total_tokens(),
            "is_window_full": len(self.history) >= self.window_size * 2,
        }


# ============================================================
# 运行演示
# ============================================================
def main():
    print("=" * 60)
    print("  上下文管理 —— 方案二：滑动窗口")
    print("=" * 60)

    # 创建滑动窗口管理器，窗口大小为 5 轮
    manager = SlidingWindowContextManager(
        system_prompt="你是一个电商客服助手。回答要简洁准确。",
        window_size=5,
    )

    print(f"窗口大小: {manager.window_size} 轮对话")
    print(f"{'=' * 60}")

    # 模拟 15 轮对话
    questions = [
        "我的订单 #12345 什么时候发货？",
        "收货地址是哪里？",
        "我想改地址，能改成上海市浦东新区吗？",
        "运费会有变化吗？",
        "物流单号是什么？",
        "预计什么时候到？",
        "如果不在家怎么办？",
        "可以改公司地址吗？",
        "我之前改过地址吗？",
        "那我的地址是哪里？",
        "我之前问过订单 #12345 的发货情况吗？",
        "这个订单的收件人是谁？",
        "能帮我查一下历史记录吗？",
        "我之前申请过退货吗？",
        "好的，我再问一下 #67890 的状态",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 60}")
        print(f"第 {i} 轮对话")
        print(f"{'─' * 60}")

        response = manager.chat(question)
        status = manager.status()

        print(f"用户: {question}")
        print(f"助手: {response}")
        print(f"历史消息数: {status['history_messages']} 条 ({status['history_rounds']} 轮)")

        if status['is_window_full']:
            print(f"⚠️  窗口已满，最早的历史已被丢弃")

        # 计算完整消息列表的 Token
        messages = manager.build_messages(question)
        total = manager.total_tokens(messages)
        print(f"本次调用 Token 估算: {total}")

    # 总结
    print(f"\n{'=' * 60}")
    print("  运行总结")
    print(f"{'=' * 60}")
    print(f"总对话轮数: 15")
    print(f"窗口大小: {manager.window_size} 轮")
    print(f"最终保留: {manager.status()['history_rounds']} 轮")
    print(f"丢弃: {15 - manager.status()['history_rounds']} 轮")

    print(f"\n⚠️  关键问题：")
    print(f"   第 9-11 轮，Agent 已经忘记之前改过地址")
    print(f"   '最近'不等于'最重要' —— 关键信息可能被丢弃")

    print(f"\n✅ 优点：Token 可控，实现简单")
    print(f"❌ 缺点：可能丢失关键信息")
    print(f"\n💡 下一步：尝试方案三 —— 摘要压缩")


if __name__ == "__main__":
    main()
