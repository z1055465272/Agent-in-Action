"""
上下文管理 - 方案三：摘要压缩
=============================
对旧对话做摘要压缩，保留关键信息的同时节省 Token。

核心思路：
  当 Token 数超过阈值时，将最早的一部分对话压缩为简短摘要。
  摘要保留了关键实体和状态变更，但占用的 Token 大大减少。

运行方式：
  python 03-summary-compression.py

输出：
  模拟 18 轮对话，展示压缩触发、摘要生成、Token 节省效果。
"""

import json
import time


# ============================================================
# 模拟 LLM 调用（不需要 API Key）
# ============================================================
def llm_call(messages: list[dict]) -> str:
    """模拟 LLM 调用"""
    user_msg = messages[-1]["content"] if messages else ""

    responses = {
        "我的订单 #12345 什么时候发货？": "您的订单 #12345 已于 3月15日发货，预计3月18日送达。",
        "收货地址是哪里？": "您的收货地址是：北京市朝阳区建国路88号。",
        "我想改地址，能改成上海市浦东新区吗？": "已修改为上海市浦东新区陆家嘴环路1000号。",
        "运费会有变化吗？": "您的订单免运费，修改地址不影响。",
        "物流单号是什么？": "物流单号是 SF1234567890。",
        "好的，那我的另一个订单 #67890 到哪了？": "您的订单 #67890 正在运输中，预计3月20日送达。",
        "能改成次日达吗？": "已为您将 #67890 的配送方式改为次日达，额外费用已支付。",
        "费用是多少？": "次日达费用为 15 元，已从您的账户扣除。",
        "可以查询 #12345 的最新物流吗？": "#12345 最新物流：已到达北京分拣中心。",
        "大概什么时候能到？": "预计今天下午送达。",
        "如果我不在家怎么办？": "快递员会电话联系您，可放在快递柜或物业。",
        "好的，谢谢你的帮助": "不客气！还有其他问题吗？",
        "我想退货 #67890": "已为您发起退货流程，请将商品寄回。",
        "退货地址是哪里？": "退货地址：上海市松江区仓储中心B区。",
        "退款多久到账？": "收到退货后 3-5 个工作日退款到账。",
        "运费谁承担？": "质量问题我们承担运费，其他原因用户承担。",
        "好的，那我现在打包寄回": "好的，请确保商品完好，保留所有配件。",
        "寄回后怎么通知你们？": "在订单页面点击'已寄回'上传运单号即可。",
    }

    # 如果用户消息以 [摘要] 开头，说明是压缩指令
    if user_msg.startswith("[压缩]"):
        history = user_msg.replace("[压缩]", "").strip()
        return _generate_summary(history)

    default = f"收到：'{user_msg[:15]}...'"
    return responses.get(user_msg, default)


def _generate_summary(history: str) -> str:
    """模拟 LLM 生成摘要（实际场景中应该用真实的 LLM 调用）"""
    # 提取关键信息生成摘要
    summary_parts = []

    if "#12345" in history:
        summary_parts.append("关于订单 #12345: 已发货，地址从北京改为上海，物流单号 SF1234567890，免运费。")
    if "#67890" in history:
        summary_parts.append("关于订单 #67890: 运输中，配送方式改为次日达(已支付15元)，用户申请退货。")
    if "退货" in history or "退款" in history:
        summary_parts.append("退货流程: 用户申请退货#67890，退货地址上海松江仓储中心，退款3-5工作日到账。")

    if not summary_parts:
        summary_parts.append("用户咨询了订单相关问题，包括发货、地址修改、物流查询等。")

    return " | ".join(summary_parts)


def estimate_tokens(text: str) -> int:
    """估算 Token 数量"""
    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len([w for w in text.split() if w.isascii()])
    return chinese_chars * 2 + int(english_words * 1.3)


# ============================================================
# 摘要压缩上下文管理器
# ============================================================
class SummaryCompressionContextManager:
    """
    摘要压缩上下文管理器。

    当 Token 数超过阈值时，将最早的对话压缩为摘要。

    参数:
        system_prompt: 系统提示词
        compression_threshold: 触发压缩的 Token 阈值
        keep_recent_rounds: 压缩时保留最近的 N 轮完整对话
    """

    def __init__(
        self,
        system_prompt: str,
        compression_threshold: int = 4000,
        keep_recent_rounds: int = 5,
    ):
        self.system_prompt = system_prompt
        self.compression_threshold = compression_threshold
        self.keep_recent_rounds = keep_recent_rounds
        self.summary: str | None = None  # 当前的摘要
        self.recent_history: list[dict] = []  # 最近的完整对话
        self.compression_count = 0  # 压缩次数
        self.total_tokens_saved = 0  # 累计节省的 Token

    def add_message(self, role: str, content: str):
        """添加一条消息"""
        self.recent_history.append({"role": role, "content": content})

    def build_messages(self, user_input: str) -> list[dict]:
        """构建消息列表"""
        messages = [{"role": "system", "content": self.system_prompt}]

        # 如果有摘要，添加摘要
        if self.summary:
            messages.append({
                "role": "system",
                "content": f"[对话摘要] {self.summary}",
            })

        # 添加最近的完整对话
        messages.extend(self.recent_history)
        messages.append({"role": "user", "content": user_input})

        return messages

    def _total_tokens(self, messages: list[dict]) -> int:
        """计算消息列表的总 Token 数（排除 system prompt）"""
        total = estimate_tokens(self.system_prompt)
        if self.summary:
            total += estimate_tokens(f"[对话摘要] {self.summary}")
        for msg in self.recent_history:
            total += estimate_tokens(msg["content"])
        return total

    def _compress(self):
        """执行压缩：将最早的历史压缩为摘要"""
        if not self.recent_history:
            return

        # 确定要压缩的消息
        compress_count = len(self.recent_history) - self.keep_recent_rounds * 2
        if compress_count <= 0:
            return

        # 提取要压缩的消息文本
        to_compress = self.recent_history[:compress_count]
        history_text = "\n".join(
            f"{msg['role']}: {msg['content']}"
            for msg in to_compress
        )

        # 计算压缩前的 Token 数
        before_tokens = sum(estimate_tokens(msg["content"]) for msg in to_compress)

        # 调用 LLM 生成摘要（模拟）
        new_summary = llm_call([{"role": "user", "content": f"[压缩]{history_text}"}])

        # 合并摘要
        if self.summary:
            self.summary = f"{self.summary} 后续: {new_summary}"
        else:
            self.summary = new_summary

        # 移除已压缩的消息
        self.recent_history = self.recent_history[compress_count:]

        # 统计
        after_tokens = estimate_tokens(self.summary)
        saved = before_tokens - after_tokens
        self.total_tokens_saved += max(0, saved)
        self.compression_count += 1

        return {
            "before": before_tokens,
            "after": after_tokens,
            "saved": max(0, saved),
            "compressed_rounds": compress_count // 2,
        }

    def chat(self, user_input: str) -> tuple[str, dict | None]:
        """处理用户输入，返回 (回复, 压缩信息)"""
        # 检查是否需要压缩
        test_messages = self.build_messages(user_input)
        total = self._total_tokens(test_messages)
        compression_info = None

        if total > self.compression_threshold:
            compression_info = self._compress()

        # 调用 LLM
        messages = self.build_messages(user_input)
        response = llm_call(messages)

        # 添加本次对话到历史
        self.add_message("user", user_input)
        self.add_message("assistant", response)

        return response, compression_info

    def status(self) -> dict:
        """返回当前状态"""
        return {
            "compression_count": self.compression_count,
            "total_tokens_saved": self.total_tokens_saved,
            "recent_rounds": len(self.recent_history) // 2,
            "has_summary": self.summary is not None,
            "summary_length": len(self.summary) if self.summary else 0,
            "threshold": self.compression_threshold,
        }


# ============================================================
# 运行演示
# ============================================================
def main():
    print("=" * 60)
    print("  上下文管理 —— 方案三：摘要压缩")
    print("=" * 60)

    manager = SummaryCompressionContextManager(
        system_prompt="你是一个电商客服助手。回答要简洁准确。",
        compression_threshold=4000,
        keep_recent_rounds=5,
    )

    print(f"压缩阈值: {manager.compression_threshold} Token")
    print(f"保留最近: {manager.keep_recent_rounds} 轮完整对话")
    print(f"{'=' * 60}")

    # 模拟 18 轮对话
    questions = [
        "我的订单 #12345 什么时候发货？",
        "收货地址是哪里？",
        "我想改地址，能改成上海市浦东新区吗？",
        "运费会有变化吗？",
        "物流单号是什么？",
        "好的，那我的另一个订单 #67890 到哪了？",
        "能改成次日达吗？",
        "费用是多少？",
        "可以查询 #12345 的最新物流吗？",
        "大概什么时候能到？",
        "如果我不在家怎么办？",
        "好的，谢谢你的帮助",
        "我想退货 #67890",
        "退货地址是哪里？",
        "退款多久到账？",
        "运费谁承担？",
        "好的，那我现在打包寄回",
        "寄回后怎么通知你们？",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 60}")
        print(f"第 {i} 轮对话")
        print(f"{'─' * 60}")

        response, compression_info = manager.chat(question)
        status = manager.status()

        if compression_info:
            print(f"⚠️  **触发压缩!**")
            print(f"   压缩前: {compression_info['before']} Token")
            print(f"   压缩后: {compression_info['after']} Token")
            print(f"   节省: {compression_info['saved']} Token ({compression_info['compressed_rounds']} 轮)")
            print(f"   当前摘要: {manager.summary}")

        print(f"用户: {question}")
        print(f"助手: {response}")
        print(f"摘要: {'有' if status['has_summary'] else '无'}")
        print(f"最近对话: {status['recent_rounds']} 轮")

    # 总结
    print(f"\n{'=' * 60}")
    print("  运行总结")
    print(f"{'=' * 60}")
    status = manager.status()
    print(f"总对话轮数: 18")
    print(f"压缩触发次数: {status['compression_count']}")
    print(f"累计节省 Token: {status['total_tokens_saved']}")
    print(f"最终摘要: {manager.summary}")

    print(f"\n✅ 优点：保留关键信息，Token 可控")
    print(f"❌ 缺点：额外 LLM 调用，摘要质量不稳定")
    print(f"\n💡 下一步：尝试方案四 —— Token 预算分配")


if __name__ == "__main__":
    main()
