"""
上下文管理 - 方案五：混合策略（企业级）
======================================
组合多种策略，动态适应不同场景，企业级上下文管理的最终方案。

核心思路：
  1. 根据上下文规模自动选择策略（简单拼接 < 滑动窗口 < 摘要压缩 < 混合）
  2. 提取并保留关键信息（订单号、地址变更等）
  3. 集成长期记忆，跨对话保留关键信息
  4. 可观测性：记录每次策略选择和 Token 使用

运行方式：
  python 05-hybrid-strategy.py

输出：
  模拟 30 轮对话，展示策略选择、关键信息提取、长期记忆集成。
"""

import json
import re
import time
from enum import Enum


def estimate_tokens(text: str) -> int:
    """估算 Token 数量"""
    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len([w for w in text.split() if w.isascii()])
    return chinese_chars * 2 + int(english_words * 1.3)


# ============================================================
# 模拟 LLM 调用
# ============================================================
def llm_call(messages: list[dict]) -> str:
    """模拟 LLM 调用"""
    user_msg = messages[-1]["content"] if messages else ""

    responses = {
        "我的订单 #12345 什么时候发货？": "您的订单 #12345 已于 3月15日发货，预计3月18日送达。",
        "收货地址是哪里？": "您的收货地址是：北京市朝阳区建国路88号。",
        "我想改地址，能改成上海市浦东新区吗？": "已修改为上海市浦东新区陆家嘴环路1000号。",
        "运费会有变化吗？": "您的订单免运费，修改地址不影响。",
        "物流单号是什么？": "SF1234567890。",
        "好的，那我的另一个订单 #67890 到哪了？": "正在运输中，预计3月20日送达。",
        "能改成次日达吗？": "已改为次日达，额外费用15元已支付。",
        "费用是多少？": "次日达费用为 15 元，已从您的账户扣除。",
        "可以查询 #12345 的最新物流吗？": "已到达北京分拣中心，预计今天下午送达。",
        "大概什么时候能到？": "预计今天下午2点前送达。",
        "如果我不在家怎么办？": "快递员会电话联系您，可放在快递柜或物业。",
        "好的，谢谢你的帮助": "不客气！还有其他问题吗？",
        "我想退货 #67890": "已为您发起退货流程，请将商品寄回。",
        "退货地址是哪里？": "退货地址：上海市松江区仓储中心B区。",
        "退款多久到账？": "收到退货后 3-5 个工作日退款到账。",
        "运费谁承担？": "质量问题我们承担运费，其他原因用户承担。",
        "好的，那我现在打包寄回": "好的，请确保商品完好，保留所有配件。",
        "寄回后怎么通知你们？": "在订单页面点击'已寄回'上传运单号即可。",
        "你好，我想查一下我之前退货的进度": "您的退货 #67890 已签收，正在质检中。",  # 依赖长期记忆
        "退款什么时候到？": "质检通过后 3-5 个工作日原路退回。",  # 依赖长期记忆
        "能催一下吗？": "已为您催促，质检部门会优先处理。",
        "好的谢谢": "不客气！",
        "我之前改过 #12345 的地址吗？": "是的，您之前将地址从北京改到了上海。",  # 依赖长期记忆
        "改成了哪里？": "上海市浦东新区陆家嘴环路1000号。",  # 依赖长期记忆
        "那个订单收到了吗？": "订单 #12345 已于3月18日送达。",  # 依赖长期记忆
        "好的，那 #67890 退货的退款收到了吗？": "质检通过后3-5个工作日到账，目前还在质检中。",  # 依赖长期记忆
        "行吧，那我等一等": "好的，有疑问随时联系我们。",
        "好的拜拜": "再见！感谢您的惠顾。",
        "等等，我再问一下，我还有第三个订单": "请提供订单号，我帮您查询。",
    }

    default = f"收到：'{user_msg[:20]}...'"
    return responses.get(user_msg, default)


# ============================================================
# 策略枚举
# ============================================================
class Strategy(Enum):
    CONCAT = "简单拼接"
    WINDOW = "滑动窗口"
    SUMMARY = "摘要压缩"
    HYBRID = "混合策略"


# ============================================================
# 关键信息提取器
# ============================================================
class KeyInfoExtractor:
    """从对话中提取关键信息"""

    def extract(self, messages: list[dict]) -> list[dict]:
        """提取关键信息"""
        key_info = []
        for msg in messages:
            content = msg.get("content", "")

            # 提取订单号
            orders = re.findall(r'#?(\d{5,})', content)
            for order in orders:
                key_info.append({
                    "type": "order_id",
                    "value": f"#{order}",
                    "context": content[:50],
                })

            # 提取地址变更
            if any(kw in content for kw in ["改地址", "修改地址", "地址改"]):
                key_info.append({
                    "type": "address_change",
                    "value": content[:60],
                    "context": content[:80],
                })

            # 提取状态变更
            if any(kw in content for kw in ["退货", "取消", "退款"]):
                key_info.append({
                    "type": "status_change",
                    "value": content[:40],
                    "context": content[:60],
                })

        return key_info


# ============================================================
# 长期记忆存储
# ============================================================
class MemoryStore:
    """长期记忆存储"""

    def __init__(self):
        self.memories: list[dict] = []

    def store(self, key_info: list[dict]):
        """存储关键信息"""
        for info in key_info:
            # 去重：同类型同值不重复存储
            if not any(
                m["type"] == info["type"] and m["value"] == info["value"]
                for m in self.memories
            ):
                self.memories.append({
                    **info,
                    "timestamp": len(self.memories),  # 模拟时间
                })

    def retrieve(self, query: str, max_results: int = 5) -> list[dict]:
        """检索与查询相关的记忆"""
        relevant = []
        for mem in self.memories:
            score = 0
            # 简单的关键词匹配
            if mem["type"] == "order_id" and mem["value"] in query:
                score += 2
            if any(word in query for word in ["退货", "退款", "地址", "订单"]):
                if mem["type"] in ["address_change", "status_change", "order_id"]:
                    score += 1
            if score > 0:
                relevant.append({**mem, "relevance": score})

        relevant.sort(key=lambda x: x["relevance"], reverse=True)
        return relevant[:max_results]


# ============================================================
# 混合策略上下文管理器
# ============================================================
class HybridContextManager:
    """
    企业级混合上下文管理器。

    策略选择：
    - Token < 1000: 简单拼接
    - Token < 4000: 滑动窗口
    - Token < 8000: 摘要压缩
    - Token >= 8000: 混合策略（关键信息提取 + 压缩 + 记忆检索）

    参数:
        system_prompt: 系统提示词
        model_window: 模型上下文窗口大小
        output_reserve: 为输出保留的 Token 数
    """

    def __init__(
        self,
        system_prompt: str,
        model_window: int = 8000,
        output_reserve: int = 2000,
    ):
        self.system_prompt = system_prompt
        self.total_budget = model_window - output_reserve
        self.history: list[dict] = []
        self.summary: str | None = None
        self.extractor = KeyInfoExtractor()
        self.memory = MemoryStore()
        self.strategy_history: list[dict] = []  # 策略选择记录

    def _current_tokens(self) -> int:
        """计算当前上下文的 Token 数"""
        total = estimate_tokens(self.system_prompt)
        if self.summary:
            total += estimate_tokens(f"[对话摘要] {self.summary}")
        for msg in self.history:
            total += estimate_tokens(msg["content"])
        return total

    def _choose_strategy(self) -> Strategy:
        """根据上下文规模选择策略"""
        tokens = self._current_tokens()

        if tokens < 1000:
            return Strategy.CONCAT
        elif tokens < 4000:
            return Strategy.WINDOW
        elif tokens < 8000:
            return Strategy.SUMMARY
        else:
            return Strategy.HYBRID

    def _extract_and_store_key_info(self):
        """从历史中提取关键信息并存储到长期记忆"""
        key_info = self.extractor.extract(self.history)
        self.memory.store(key_info)

    def _compress_history(self):
        """压缩历史：提取关键信息，压缩旧对话"""
        if len(self.history) < 6:
            return None

        # 提取并存储关键信息
        self._extract_and_store_key_info()

        # 取最早的 4 条消息压缩
        to_compress = self.history[:4]
        before_tokens = sum(estimate_tokens(m["content"]) for m in to_compress)

        # 生成摘要
        key_points = []
        for msg in to_compress:
            content = msg["content"]
            # 提取关键信息
            if "#12345" in content:
                key_points.append("订单#12345相关")
            if "#67890" in content:
                key_points.append("订单#67890相关")
            if "改地址" in content or "退货" in content:
                key_points.append(content[:30])

        summary_text = f"[摘要: {'; '.join(key_points[:3])}]"
        after_tokens = estimate_tokens(summary_text)

        # 更新摘要
        if self.summary:
            self.summary = f"{self.summary} | {summary_text}"
        else:
            self.summary = summary_text

        # 移除已压缩的消息
        self.history = self.history[4:]

        return {
            "before": before_tokens,
            "after": after_tokens,
            "saved": before_tokens - after_tokens,
        }

    def _build_messages(self, user_input: str) -> tuple[list[dict], Strategy, dict]:
        """构建消息列表，返回 (messages, strategy, info)"""
        strategy = self._choose_strategy()
        info = {"strategy": strategy.value, "tokens_before": self._current_tokens()}

        messages = [{"role": "system", "content": self.system_prompt}]

        if strategy == Strategy.CONCAT:
            # 简单拼接：所有历史都在
            messages.extend(self.history)

        elif strategy == Strategy.WINDOW:
            # 滑动窗口：只保留最近 20 轮
            window = self.history[-40:] if len(self.history) > 40 else self.history
            messages.extend(window)
            info["window_size"] = len(window) // 2

        elif strategy == Strategy.SUMMARY:
            # 摘要压缩：如果超过预算，压缩旧历史
            while self._current_tokens() > self.total_budget * 0.7:
                result = self._compress_history()
                if result:
                    info["compression"] = result
                else:
                    break

            if self.summary:
                messages.append({"role": "system", "content": f"[对话摘要] {self.summary}"})
            messages.extend(self.history)

        elif strategy == Strategy.HYBRID:
            # 混合策略
            # 1. 从长期记忆中检索相关信息
            retrieved = self.memory.retrieve(user_input)
            if retrieved:
                memory_context = "相关历史信息: " + "; ".join(
                    f"[{m['type']}] {m['value']}" for m in retrieved
                )
                messages.append({"role": "system", "content": memory_context})
                info["memory_retrieved"] = len(retrieved)

            # 2. 确保关键信息不被压缩掉
            self._extract_and_store_key_info()

            # 3. 压缩直到预算满足
            while self._current_tokens() > self.total_budget * 0.85:
                result = self._compress_history()
                if result:
                    info["compression"] = info.get("compression", {})
                    info["compression"]["total_saved"] = (
                        info["compression"].get("total_saved", 0) + result["saved"]
                    )
                else:
                    break

            if self.summary:
                messages.append({"role": "system", "content": f"[对话摘要] {self.summary}"})
            messages.extend(self.history)

        # 添加当前用户输入
        messages.append({"role": "user", "content": user_input})

        info["tokens_after"] = sum(estimate_tokens(m["content"]) for m in messages)
        info["compression_ratio"] = (
            round(info["tokens_after"] / max(info["tokens_before"], 1), 2)
            if info["tokens_before"] > 0
            else 1.0
        )

        return messages, strategy, info

    def chat(self, user_input: str) -> tuple[str, Strategy, dict]:
        """处理用户输入，返回 (回复, 策略, 策略信息)"""
        messages, strategy, info = self._build_messages(user_input)

        response = llm_call(messages)

        # 添加到历史
        self.history.append({"role": "user", "content": user_input})
        self.history.append({"role": "assistant", "content": response})

        # 记录策略历史
        self.strategy_history.append({
            "round": len(self.strategy_history) + 1,
            "strategy": strategy.value,
            "info": info,
        })

        return response, strategy, info

    def status(self) -> dict:
        """返回当前状态"""
        return {
            "total_rounds": len(self.history) // 2,
            "history_messages": len(self.history),
            "current_tokens": self._current_tokens(),
            "total_budget": self.total_budget,
            "has_summary": self.summary is not None,
            "memory_count": len(self.memory.memories),
            "strategy_summary": {
                s.value: sum(1 for h in self.strategy_history if h["strategy"] == s.value)
                for s in Strategy
            },
        }


# ============================================================
# 运行演示
# ============================================================
def main():
    print("=" * 70)
    print("  上下文管理 —— 方案五：混合策略（企业级）")
    print("=" * 70)

    manager = HybridContextManager(
        system_prompt="你是一个专业的电商客服助手。回答要简洁、准确、友好。",
        model_window=8000,
        output_reserve=2000,
    )

    print(f"模型窗口: 8000 Token")
    print(f"输出预留: 2000 Token")
    print(f"可用预算: {manager.total_budget} Token")
    print(f"\n策略阈值: 简单拼接(<1000) | 滑动窗口(<4000) | 摘要压缩(<8000) | 混合策略(>=8000)")
    print(f"\n{'=' * 70}")

    # 模拟 30 轮对话
    questions = [
        # Phase 1: 前 5 轮，使用简单拼接
        "我的订单 #12345 什么时候发货？",
        "收货地址是哪里？",
        "我想改地址，能改成上海市浦东新区吗？",
        "运费会有变化吗？",
        "物流单号是什么？",
        # Phase 2: 6-10 轮，可能触发滑动窗口或摘要压缩
        "好的，那我的另一个订单 #67890 到哪了？",
        "能改成次日达吗？",
        "费用是多少？",
        "可以查询 #12345 的最新物流吗？",
        "大概什么时候能到？",
        # Phase 3: 11-15 轮
        "如果我不在家怎么办？",
        "好的，谢谢你的帮助",
        "我想退货 #67890",
        "退货地址是哪里？",
        "退款多久到账？",
        # Phase 4: 16-20 轮
        "运费谁承担？",
        "好的，那我现在打包寄回",
        "寄回后怎么通知你们？",
        "你好，我想查一下我之前退货的进度",  # 依赖长期记忆
        "退款什么时候到？",  # 依赖长期记忆
        # Phase 5: 21-25 轮
        "能催一下吗？",
        "好的谢谢",
        "我之前改过 #12345 的地址吗？",  # 依赖长期记忆
        "改成了哪里？",  # 依赖长期记忆
        "那个订单收到了吗？",  # 依赖长期记忆
        # Phase 6: 26-30 轮
        "好的，那 #67890 退货的退款收到了吗？",  # 依赖长期记忆
        "行吧，那我等一等",
        "好的拜拜",
        "等等，我再问一下，我还有第三个订单",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 70}")
        print(f"第 {i} 轮对话")
        print(f"{'─' * 70}")

        response, strategy, info = manager.chat(question)
        status = manager.status()

        print(f"用户: {question}")
        print(f"助手: {response}")
        print(f"策略: {strategy.value}")
        print(f"Token: {info['tokens_before']} → {info['tokens_after']} (压缩比: {info['compression_ratio']})")

        if info.get("compression"):
            c = info["compression"]
            print(f"  压缩: 节省 {c.get('saved', c.get('total_saved', '?'))} Token")

        if info.get("memory_retrieved"):
            print(f"  长期记忆: 检索到 {info['memory_retrieved']} 条相关信息")

        if status["memory_count"] > 0:
            print(f"  记忆库: {status['memory_count']} 条")

    # 总结
    print(f"\n{'=' * 70}")
    print("  运行总结")
    print(f"{'=' * 70}")
    status = manager.status()

    print(f"\n总对话轮数: {status['total_rounds']}")
    print(f"当前 Token: {status['current_tokens']}/{status['total_budget']}")
    print(f"摘要: {'有' if status['has_summary'] else '无'}")
    print(f"长期记忆: {status['memory_count']} 条")

    print(f"\n策略使用统计:")
    for strategy_name, count in status["strategy_summary"].items():
        bar = "█" * count + "░" * (max(0, 30 - count))
        print(f"  {strategy_name:<10} |{bar}| {count} 次")

    print(f"\n记忆库内容:")
    for mem in manager.memory.memories:
        print(f"  [{mem['type']}] {mem['value'][:50]}")

    print(f"\n✅ 优点：场景自适应，关键信息保留，长期记忆集成")
    print(f"❌ 缺点：实现复杂，需要调参")
    print(f"\n💡 至此，你已掌握了上下文管理的全部五种方案！")


if __name__ == "__main__":
    main()
