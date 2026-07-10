#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
编排模式 (Orchestration Pattern) - 路由器实现

本示例演示了路由器（Router）编排模式。
一个中心化的 Intent Router 根据用户请求的意图，将请求分发到不同的处理链（Pipeline）：

  1. 意图识别：分析用户请求属于哪一类（订单、问答、闲聊等）
  2. 路由分发：将请求发送到对应的处理链
  3. Pipeline 处理：每个 Pipeline 内部包含多个处理步骤
  4. 结果返回：将处理结果返回给用户

运行方式：
  PYTHONIOENCODING=utf-8 python 03-orchestration.py
"""

import time
import json
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 意图识别器
# ============================================================

class IntentClassifier:
    """意图分类器 - 分析用户输入，判断意图类别"""

    def __init__(self):
        self.intent_rules = {
            "order": {
                "keywords": ["订单", "下单", "购买", "购物", "商品", "价格", "库存", "发货", "物流", "退款", "退货", "换货", "订单号", "支付"],
                "description": "订单相关查询和处理"
            },
            "qa": {
                "keywords": ["什么是", "如何", "怎样", "为什么", "哪个", "什么", "怎么", "解释", "说明", "定义", "原理", "概念", "区别", "联系"],
                "description": "知识问答和咨询"
            },
            "chat": {
                "keywords": ["你好", "嗨", "在吗", "聊天", "闲聊", "今天天气", "心情", "推荐", "建议", "你觉得", "怎么样"],
                "description": "日常闲聊和推荐"
            },
        }

    def classify(self, user_input: str) -> str:
        """基于关键词匹配识别意图"""
        print(f"\n  [意图识别] 分析: {user_input}")
        scores = {}
        for intent, config in self.intent_rules.items():
            score = sum(1 for kw in config["keywords"] if kw in user_input)
            scores[intent] = score
            if score > 0:
                print(f"    {intent}: 匹配到 {score} 个关键词")
        best_intent = max(scores, key=scores.get)
        best_score = scores[best_intent]
        if best_score == 0:
            print(f"    未匹配到任何意图，默认使用 chat")
            return "chat"
        print(f"    => 判定意图: {best_intent} (得分: {best_score})")
        return best_intent


# ============================================================
# Pipeline 定义
# ============================================================

@dataclass
class PipelineResult:
    """Pipeline 处理结果"""
    pipeline_name: str
    steps: list
    final_output: str
    total_steps: int = 0


class BasePipeline:
    """Pipeline 基类"""

    def __init__(self, name: str):
        self.name = name
        self.steps = []

    def add_step(self, step_name: str, step_fn: callable):
        """添加处理步骤"""
        self.steps.append((step_name, step_fn))

    def process(self, user_input: str) -> PipelineResult:
        """执行 Pipeline 中的所有步骤"""
        print(f"\n  [Pipeline: {self.name}] 开始处理...")
        context = {"input": user_input, "intermediate": []}
        for step_name, step_fn in self.steps:
            print(f"    -> 执行步骤: {step_name}")
            context = step_fn(context)
            context["intermediate"].append(step_name)
            time.sleep(0.2)
        final_output = context.get("output", "处理完成")
        print(f"  [Pipeline: {self.name}] 处理完成")
        return PipelineResult(pipeline_name=self.name, steps=[s[0] for s in self.steps], final_output=final_output, total_steps=len(self.steps))


def step_validate_input(context: dict) -> dict:
    """步骤：验证输入"""
    user_input = context.get("input", "")
    if not user_input or len(user_input.strip()) == 0:
        context["output"] = "错误：输入为空"
    else:
        context["output"] = f"验证通过：输入长度为 {len(user_input)} 字符"
    return context


def step_extract_order_info(context: dict) -> dict:
    """步骤：提取订单信息"""
    order_info = {"order_id": "ORD20260708001", "status": "已发货", "items": ["智能手表 x1", "蓝牙耳机 x2"], "total": 1299.00, "estimated_delivery": "2026-07-10"}
    context["order_info"] = order_info
    context["output"] = json.dumps(order_info, ensure_ascii=False, indent=2)
    return context


def step_check_inventory(context: dict) -> dict:
    """步骤：检查库存"""
    user_input = context.get("input", "")
    inventory = {"智能手表": {"stock": 150, "price": 699.00}, "蓝牙耳机": {"stock": 320, "price": 299.00}, "笔记本电脑": {"stock": 45, "price": 5999.00}, "机械键盘": {"stock": 200, "price": 399.00}}
    for product_name in inventory:
        if product_name in user_input:
            info = inventory[product_name]
            context["inventory_info"] = info
            context["output"] = f"{product_name} - 库存: {info['stock']}件, 价格: ¥{info['price']:.2f}"
            return context
    context["output"] = "未找到指定商品的库存信息，请确认商品名称"
    return context


def step_generate_order_response(context: dict) -> dict:
    """步骤：生成订单相关回复"""
    oi = context.get("order_info", {})
    context["output"] = f"【订单查询结果】\n订单号: {oi.get('order_id', '未知')}\n状态: {oi.get('status', '未知')}\n商品: {', '.join(oi.get('items', []))}\n金额: ¥{oi.get('total', 0):.2f}\n预计送达: {oi.get('estimated_delivery', '未知')}"
    return context


def step_search_knowledge(context: dict) -> dict:
    """步骤：搜索知识库"""
    user_input = context.get("input", "")
    kb = {"人工智能": "人工智能（AI）是计算机科学的分支，致力于创造智能机器。", "机器学习": "机器学习是AI的核心领域，使系统能从数据中学习。", "深度学习": "深度学习使用多层神经网络，在图像识别等领域表现优异。"}
    for keyword, answer in kb.items():
        if keyword in user_input:
            context["knowledge"] = answer
            context["output"] = answer
            return context
    context["output"] = f"关于「{user_input}」的知识正在检索中，请稍后再试。"
    return context


def step_generate_qa_response(context: dict) -> dict:
    """步骤：生成问答回复"""
    knowledge = context.get("knowledge", "")
    ui = context.get("input", "")
    context["output"] = f"【知识问答】\n问题: {ui}\n\n回答: {knowledge}\n\n以上内容仅供参考，如需更详细的信息请进一步提问。"
    return context


def step_analyze_sentiment(context: dict) -> dict:
    """步骤：分析情绪"""
    user_input = context.get("input", "")
    pos_words = ["好", "棒", "喜欢", "开心", "推荐", "不错", "赞"]
    neg_words = ["差", "烂", "不喜欢", "生气", "糟糕", "失望"]
    pos_count = sum(1 for w in pos_words if w in user_input)
    neg_count = sum(1 for w in neg_words if w in user_input)
    if pos_count > neg_count:
        context["sentiment"] = "positive"
        context["output"] = "检测到积极情绪，准备友好回复"
    elif neg_count > pos_count:
        context["sentiment"] = "negative"
        context["output"] = "检测到消极情绪，准备安抚性回复"
    else:
        context["sentiment"] = "neutral"
        context["output"] = "检测到中性情绪，准备常规回复"
    return context


def step_generate_chat_response(context: dict) -> dict:
    """步骤：生成闲聊回复"""
    user_input = context.get("input", "")
    sentiment = context.get("sentiment", "neutral")
    replies = {"positive": f"很高兴您有好心情！关于「{user_input}」，我很乐意和您聊聊。", "negative": f"听起来您有些不开心。关于「{user_input}」，让我来帮您想想办法。", "neutral": f"您好！关于「{user_input}」，这是一个有趣的话题。"}
    context["output"] = replies.get(sentiment, replies["neutral"])
    return context


# ============================================================
# Pipeline 工厂
# ============================================================

def create_order_pipeline() -> BasePipeline:
    pipeline = BasePipeline("订单处理链")
    pipeline.add_step("输入验证", step_validate_input)
    pipeline.add_step("提取订单信息", step_extract_order_info)
    pipeline.add_step("检查库存", step_check_inventory)
    pipeline.add_step("生成订单回复", step_generate_order_response)
    return pipeline


def create_qa_pipeline() -> BasePipeline:
    pipeline = BasePipeline("问答处理链")
    pipeline.add_step("输入验证", step_validate_input)
    pipeline.add_step("搜索知识库", step_search_knowledge)
    pipeline.add_step("生成问答回复", step_generate_qa_response)
    return pipeline


def create_chat_pipeline() -> BasePipeline:
    pipeline = BasePipeline("闲聊处理链")
    pipeline.add_step("输入验证", step_validate_input)
    pipeline.add_step("情绪分析", step_analyze_sentiment)
    pipeline.add_step("生成闲聊回复", step_generate_chat_response)
    return pipeline


# ============================================================
# Intent Router（路由器）
# ============================================================

class IntentRouter:
    """意图路由器 - 根据意图将请求路由到不同的 Pipeline"""

    def __init__(self):
        self.classifier = IntentClassifier()
        self.pipelines = {"order": create_order_pipeline(), "qa": create_qa_pipeline(), "chat": create_chat_pipeline()}
        print("  [路由器] 初始化完成，可用处理链:")
        for name, pipeline in self.pipelines.items():
            print(f"    - {name}: {' -> '.join([s[0] for s in pipeline.steps])}")

    def route(self, user_input: str) -> PipelineResult:
        """路由用户请求到对应的 Pipeline"""
        print(f"\n{'='*60}\n用户: {user_input}\n{'='*60}")
        intent = self.classifier.classify(user_input)
        pipeline = self.pipelines.get(intent)
        if not pipeline:
            print(f"  [路由器] 错误：找不到 '{intent}' 对应的处理链，使用 chat 处理链")
            pipeline = self.pipelines["chat"]
        print(f"\n  [路由器] 路由到: {pipeline.name}")
        result = pipeline.process(user_input)
        print(f"\n{'='*60}\n处理链: {result.pipeline_name}\n步骤数: {result.total_steps}\n{'='*60}")
        print(f"最终回复:\n{result.final_output}\n{'='*60}")
        print(f"\n--- 运行摘要 ---")
        print(f"识别意图: {intent}")
        print(f"处理链: {result.pipeline_name}")
        print(f"执行步骤数: {result.total_steps}")
        return result


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：运行示例，展示路由编排"""
    print("=" * 60)
    print("  编排模式 - 路由器模式演示")
    print("=" * 60)
    router = IntentRouter()
    print("\n\n>>> 示例 1: 订单查询")
    router.route("查询我的订单状态，订单号是 ORD20260708001")
    print("\n\n>>> 示例 2: 知识问答")
    router.route("什么是人工智能？请解释一下")
    print("\n\n所有示例运行完成。")


if __name__ == "__main__":
    main()
