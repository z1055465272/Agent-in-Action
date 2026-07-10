#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业智能客服系统 - 意图识别与多轮对话
========================================

本模块演示了智能客服系统的核心流程：
1. 意图识别：分类用户意图
2. 实体抽取：提取关键信息
3. 多轮对话管理：维护对话状态
4. 知识库检索：FAQ 匹配
5. 人工兜底：转人工机制

运行方式：
    PYTHONIOENCODING=utf-8 python 03-customer-service.py

无需 API Key，使用模拟的 LLM 调用。
"""

import json
import re
import time
from typing import List, Dict, Any, Optional, Callable
from enum import Enum


class Intent(Enum):
    """客服系统支持的意图类型。"""
    ORDER_QUERY = "订单查询"
    ORDER_RETURN = "退货申请"
    PRODUCT_QUERY = "产品咨询"
    SHIPPING_QUERY = "物流查询"
    ACCOUNT_ISSUE = "账户问题"
    COMPLAINT = "投诉建议"
    CHITCHAT = "闲聊"
    UNKNOWN = "未知意图"


def simulate_intent_classification(message: str) -> tuple:
    """模拟意图分类模型。"""
    intent_patterns = [
        (Intent.ORDER_QUERY, ["订单", "下单", "购买记录", "订单号", "查订单"]),
        (Intent.ORDER_RETURN, ["退货", "退款", "换货", "退换", "不想要了"]),
        (Intent.PRODUCT_QUERY, ["产品", "商品", "功能", "规格", "参数", "多少钱", "价格"]),
        (Intent.SHIPPING_QUERY, ["物流", "快递", "发货", "配送", "到哪了", "运单"]),
        (Intent.ACCOUNT_ISSUE, ["账户", "密码", "登录", "注册", "账号", "修改信息"]),
        (Intent.COMPLAINT, ["投诉", "差评", "不满", "失望", "态度差"]),
        (Intent.CHITCHAT, ["你好", "在吗", "谢谢", "再见", "哈哈"]),
    ]

    best_intent = Intent.UNKNOWN
    best_score = 0.0

    for intent, patterns in intent_patterns:
        matches = sum(1 for p in patterns if p in message)
        if matches > 0:
            score = matches / len(patterns)
            if score > best_score:
                best_score = score
                best_intent = intent

    confidence = min(best_score * 2 + 0.3, 0.98)
    print(f"[意图识别] 消息: {message[:30]}...")
    print(f"           意图: {best_intent.value} (置信度: {confidence:.2%})")
    return best_intent, confidence


def simulate_entity_extraction(message: str, intent: Intent) -> Dict[str, str]:
    """模拟实体抽取模型。"""
    entities = {}

    order_match = re.search(r"ORD\d{7,}", message)
    if order_match:
        entities["order_id"] = order_match.group()

    if "order_id" not in entities:
        num_match = re.search(r"\b(\d{8,})\b", message)
        if num_match:
            entities["order_id"] = num_match.group()

    product_names = ["手机", "电脑", "耳机", "键盘", "鼠标", "充电器", "数据线", "背包"]
    for pname in product_names:
        if pname in message:
            entities["product_name"] = pname
            break

    amount_match = re.search(r"(\d+\.?\d*)\s*元", message)
    if amount_match:
        entities["amount"] = amount_match.group(1)

    phone_match = re.search(r"1[3-9]\d{9}", message)
    if phone_match:
        entities["phone"] = phone_match.group()

    if entities:
        print(f"[实体抽取] 提取到: {json.dumps(entities, ensure_ascii=False)}")
    else:
        print(f"[实体抽取] 未提取到实体")
    return entities


def simulate_llm_reply(intent: Intent, entities: Dict[str, str],
                        dialog_history: List[Dict]) -> str:
    """模拟大语言模型生成客服回复。"""
    print("[LLM 生成回复...]")

    if intent == Intent.ORDER_QUERY:
        order_id = entities.get("order_id", "未提供订单号")
        return (
            f"好的，我来帮您查询订单信息。\n\n"
            f"订单 {order_id} 的最新状态如下：\n"
            f"  - 订单状态：已发货\n"
            f"  - 下单时间：2024-01-15 10:30\n"
            f"  - 订单金额：¥299.00\n"
            f"  - 物流单号：SF1234567890\n"
            f"  - 预计送达：2024-01-18\n\n"
            f"请问还有其他需要帮助的吗？"
        )

    elif intent == Intent.ORDER_RETURN:
        order_id = entities.get("order_id", "")
        product = entities.get("product_name", "商品")
        if not order_id:
            return "很抱歉，办理退货需要提供订单号，请问您的订单号是多少？"
        return (
            f"好的，我来为您处理订单 {order_id} 的退货申请。\n\n"
            f"**退货流程**：\n"
            f"1. 请确保 {product} 完好无损，配件齐全\n"
            f"2. 我们将安排快递上门取件（免费）\n"
            f"3. 收到商品后 3 个工作日内完成退款\n\n"
            f"请问您确认要退货吗？"
        )

    elif intent == Intent.PRODUCT_QUERY:
        product = entities.get("product_name", "该产品")
        return (
            f"感谢您对 {product} 的关注！\n\n"
            f"**{product} 主要参数**：\n"
            f"  - 型号：最新款\n"
            f"  - 价格：¥399.00\n"
            f"  - 颜色：黑色、白色、蓝色\n"
            f"  - 保修：一年质保\n\n"
            f"目前有满 300 减 50 的优惠活动，感兴趣的话我可以为您生成购买链接。"
        )

    elif intent == Intent.SHIPPING_QUERY:
        order_id = entities.get("order_id", "")
        if not order_id:
            return "查询物流需要订单号，请问您的订单号是多少？"
        return (
            f"订单 {order_id} 的物流信息如下：\n\n"
            f"  - 物流公司：顺丰快递\n"
            f"  - 运单号：SF1234567890\n"
            f"  - 最新状态：正在派送中\n"
            f"  - 预计送达：今天 18:00 前\n\n"
            f"快递员电话：138****5678，如有需要可直接联系。"
        )

    elif intent == Intent.ACCOUNT_ISSUE:
        return (
            "关于账户问题，您可以：\n\n"
            "1. **重置密码**：在登录页面点击'忘记密码'，通过手机验证码重置\n"
            "2. **修改信息**：登录后在'个人中心'修改个人信息\n"
            "3. **账户注销**：联系人工客服处理\n\n"
            "如果以上无法解决，请描述具体问题，我将进一步协助您。"
        )

    elif intent == Intent.COMPLAINT:
        return (
            "非常抱歉给您带来了不好的体验！\n\n"
            "我已经记录了您的投诉，会第一时间反馈给相关部门处理。\n"
            "为了更快解决问题，请问您能提供更多细节吗？\n"
            "（如订单号、具体问题描述等）"
        )

    elif intent == Intent.CHITCHAT:
        return "您好！很高兴为您服务。请问有什么可以帮您的吗？"

    else:
        return (
            "抱歉，我没有完全理解您的问题。\n\n"
            "您可以尝试以下方式：\n"
            "1. 更详细地描述您的问题\n"
            "2. 输入「人工客服」转接人工服务\n"
            "3. 点击查看常见问题列表"
        )


class KnowledgeBase:
    """FAQ 知识库，存储常见问题和答案。"""

    def __init__(self):
        self.faqs = [
            {
                "question": "如何退货？",
                "answer": "在订单详情页点击「申请退货」，按提示操作即可。如有疑问可联系在线客服。",
                "keywords": ["退货", "退款", "退换"]
            },
            {
                "question": "发货时间多久？",
                "answer": "一般下单后 24 小时内发货，预售商品按页面标注时间发货。",
                "keywords": ["发货", "配送", "快递"]
            },
            {
                "question": "如何修改收货地址？",
                "answer": "订单未发货前可在订单详情页修改地址；已发货需联系快递公司改址。",
                "keywords": ["地址", "收货", "修改地址"]
            },
            {
                "question": "保修政策是怎样的？",
                "answer": "电子产品享受一年质保，非人为损坏免费维修。超出保修期需付费维修。",
                "keywords": ["保修", "维修", "质保"]
            },
            {
                "question": "如何联系人工客服？",
                "answer": "工作时间（9:00-21:00）可直接转接人工；非工作时间留言，次日回复。",
                "keywords": ["人工", "客服", "转人工"]
            },
        ]

    def search(self, query: str) -> Optional[str]:
        for faq in self.faqs:
            for keyword in faq["keywords"]:
                if keyword in query:
                    print(f"[知识库] 匹配 FAQ: {faq['question']}")
                    return faq["answer"]
        return None


class DialogState:
    """多轮对话状态管理。"""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.current_intent: Optional[Intent] = None
        self.collected_info: Dict[str, str] = {}
        self.missing_info: List[str] = []
        self.history: List[Dict[str, str]] = []
        self.turn_count: int = 0
        self.fail_count: int = 0
        self.needs_human: bool = False

    def update(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        self.turn_count += 1

    def get_history_summary(self) -> str:
        return "\n".join([
            f"[{msg['role']}] {msg['content'][:80]}"
            for msg in self.history[-4:]
        ])

    def reset(self):
        self.current_intent = None
        self.collected_info = {}
        self.missing_info = []
        self.fail_count = 0
        self.needs_human = False


class CustomerServiceSystem:
    """智能客服系统主类。"""

    def __init__(self):
        self.knowledge_base = KnowledgeBase()
        self.sessions: Dict[str, DialogState] = {}
        self.max_fail_count = 3

    def get_session(self, session_id: str) -> DialogState:
        if session_id not in self.sessions:
            self.sessions[session_id] = DialogState(session_id)
        return self.sessions[session_id]

    def process_message(self, session_id: str, message: str) -> str:
        session = self.get_session(session_id)
        session.update("user", message)

        print(f"\n[会话 {session_id}] 第 {session.turn_count} 轮")
        print(f"[用户] {message}")

        if "人工客服" in message or "转人工" in message:
            session.needs_human = True
            reply = "正在为您转接人工客服，请稍候...\n\n已生成对话摘要，人工客服将了解您的问题。"
            session.update("assistant", reply)
            return reply

        intent, confidence = simulate_intent_classification(message)
        entities = simulate_entity_extraction(message, intent)
        kb_answer = self.knowledge_base.search(message)

        if kb_answer and intent != Intent.UNKNOWN:
            reply = kb_answer
        elif confidence < 0.4:
            reply = (
                "抱歉，我没有完全理解您的问题。请问您是想咨询以下哪方面？\n\n"
                "1. 订单查询\n"
                "2. 退货退款\n"
                "3. 产品咨询\n"
                "4. 物流查询\n"
                "5. 账户问题\n"
                "6. 投诉建议"
            )
            session.fail_count += 1
        else:
            reply = simulate_llm_reply(intent, entities, session.history)

        if session.fail_count >= self.max_fail_count:
            reply += "\n\n---\n连续多次未能解决您的问题，已为您转接人工客服。"
            session.needs_human = True

        session.current_intent = intent
        session.collected_info.update(entities)
        session.update("assistant", reply)
        return reply

    def get_session_status(self, session_id: str) -> str:
        session = self.sessions.get(session_id)
        if not session:
            return "会话不存在"
        return (
            f"会话: {session_id}\n"
            f"当前意图: {session.current_intent.value if session.current_intent else '无'}\n"
            f"对话轮次: {session.turn_count}\n"
            f"失败次数: {session.fail_count}\n"
            f"转人工: {'是' if session.needs_human else '否'}"
        )


def main():
    """主函数：演示智能客服系统的完整流程。"""
    system = CustomerServiceSystem()

    print("=" * 60)
    print("  企业智能客服系统演示")
    print("=" * 60)

    test_scenarios = [
        ["我的订单 ORD2024001 到哪了？", "什么时候能送到？"],
        ["我要退货", "订单号是 20240115001", "是的，确认退货"],
        ["asdfgh", "qwerty", "zxcvbn", "人工客服"],
    ]

    for scenario_idx, scenario in enumerate(test_scenarios, 1):
        print(f"\n\n{'='*60}")
        print(f"  场景 {scenario_idx}: 多轮对话演示")
        print(f"{'='*60}")

        sess = f"sess_00{scenario_idx}"

        for message in scenario:
            reply = system.process_message(sess, message)
            print(f"\n[客服] {reply}")

            if system.sessions[sess].needs_human:
                print(f"\n[系统] 会话状态:")
                print(system.get_session_status(sess))
                break

            print("\n" + "-" * 40)

    print(f"\n\n{'='*60}")
    print("  演示结束")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
