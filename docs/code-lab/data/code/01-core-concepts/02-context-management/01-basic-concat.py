"""
上下文管理 - 方案一：简单拼接
=============================
最朴素的方案：把所有历史对话按顺序拼接在一起。

核心思路：
  每次调用 LLM 时，把完整的对话历史都塞进 messages 列表。
  没有任何截断、压缩、筛选策略。

运行方式：
  python 01-basic-concat.py

输出：
  模拟 10 轮对话，展示消息列表长度和 Token 估算值。
"""

import json


# ============================================================
# 模拟 LLM 调用（不需要 API Key）
# ============================================================
def llm_call(messages: list[dict]) -> str:
    """模拟 LLM 调用，根据用户输入返回预设的回复"""
    user_msg = messages[-1]["content"] if messages else ""

    # 预设的对话回复
    responses = {
        "我的订单 #12345 什么时候发货？": "您的订单 #12345 已于 3月15日发货，预计3月18日送达。",
        "收货地址是哪里？": "您的收货地址是：北京市朝阳区建国路88号。",
        "我想改地址，能改成上海市浦东新区陆家嘴环路1000号吗？": "已为您将收货地址修改为上海市浦东新区陆家嘴环路1000号。",
        "运费会有变化吗？": "您的订单免运费，修改地址不会产生额外费用。",
        "那之前那个订单的物流单号是什么？": "物流单号是 SF1234567890。",
        "预计送达时间准确吗？": "根据最新物流信息，预计3月18日下午2点前送达。",
        "如果我不在家怎么办？": "快递员会联系您，您也可以授权放在快递柜或物业处。",
        "可以改成公司地址吗？": "已为您将地址修改为：北京市海淀区中关村软件园B座。",
        "好的谢谢，还有我的另一个订单 #67890 到哪了？": "您的订单 #67890 正在运输中，预计3月20日送达。",
        "修改地址会影响 #67890 吗？": "不会，#67890 的地址保持不变。",
    }

    # 默认回复
    default = f"收到您的消息：'{user_msg[:20]}...'，已记录。"
    return responses.get(user_msg, default)


def estimate_tokens(text: str) -> int:
    """估算 Token 数量（中文字符 * 2 + 英文单词 * 1.3）"""
    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len([w for w in text.split() if w.isascii()])
    return chinese_chars * 2 + int(english_words * 1.3)


# ============================================================
# 简单拼接上下文管理器
# ============================================================
class BasicContextManager:
    """
    最简单的上下文管理器 —— 把所有历史拼接在一起。

    特点：
    - 不限制历史长度
    - 没有任何压缩或截断
    - Token 消耗随对话线性增长
    """

    def __init__(self, system_prompt: str):
        self.system_prompt = system_prompt
        self.history: list[dict] = []

    def add_message(self, role: str, content: str):
        """添加一条消息到历史记录"""
        self.history.append({"role": role, "content": content})

    def build_messages(self, user_input: str) -> list[dict]:
        """构建完整的 messages 列表"""
        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history,  # 所有历史！没有任何截断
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
        """处理用户输入，返回回复"""
        messages = self.build_messages(user_input)
        response = llm_call(messages)

        # 将本轮对话加入历史
        self.add_message("user", user_input)
        self.add_message("assistant", response)

        return response

    def status(self) -> dict:
        """返回当前状态"""
        total = 0
        for msg in self.history:
            total += estimate_tokens(msg["content"])
        return {
            "history_rounds": len(self.history) // 2,
            "history_messages": len(self.history),
            "total_tokens": total,
        }


# ============================================================
# 运行演示
# ============================================================
def main():
    print("=" * 60)
    print("  上下文管理 —— 方案一：简单拼接")
    print("=" * 60)

    # 创建上下文管理器
    manager = BasicContextManager(
        system_prompt="你是一个专业的电商客服助手。回答要简洁、准确、友好。"
    )

    # 模拟 10 轮对话
    questions = [
        "我的订单 #12345 什么时候发货？",
        "收货地址是哪里？",
        "我想改地址，能改成上海市浦东新区陆家嘴环路1000号吗？",
        "运费会有变化吗？",
        "那之前那个订单的物流单号是什么？",
        "预计送达时间准确吗？",
        "如果我不在家怎么办？",
        "可以改成公司地址吗？",
        "好的谢谢，还有我的另一个订单 #67890 到哪了？",
        "修改地址会影响 #67890 吗？",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 60}")
        print(f"第 {i} 轮对话")
        print(f"{'─' * 60}")

        response = manager.chat(question)
        status = manager.status()

        print(f"用户: {question}")
        print(f"助手: {response}")
        print(f"历史消息数: {status['history_messages']} 条")
        print(f"历史 Token 估算: {status['total_tokens']} Token")

        # 构建完整消息列表并计算 Token
        messages = manager.build_messages(question)
        total_tokens = manager.total_tokens(messages)
        print(f"完整消息列表 Token 估算: {total_tokens} Token")

    # 总结
    print(f"\n{'=' * 60}")
    print("  运行总结")
    print(f"{'=' * 60}")
    status = manager.status()
    print(f"总对话轮数: {status['history_rounds']}")
    print(f"总历史消息数: {status['history_messages']}")
    print(f"总 Token 估算: {status['total_tokens']}")
    print(f"每次调用成本估算: {status['total_tokens'] * 0.01 / 1000:.4f} 元 (GPT-4 $0.01/1K)")

    print(f"\n⚠️  问题：随着对话增长，Token 会无限增加")
    print(f"   10 轮对话后已使用 ~{status['total_tokens']} Token")
    print(f"   50 轮对话后将超过 ~{status['total_tokens'] * 5} Token")
    print(f"   可能超出模型上下文窗口！")

    print(f"\n✅ 优点：实现简单，信息完整")
    print(f"❌ 缺点：Token 无限制增长，成本线性增加")
    print(f"\n💡 下一步：尝试方案二 —— 滑动窗口")


if __name__ == "__main__":
    main()
