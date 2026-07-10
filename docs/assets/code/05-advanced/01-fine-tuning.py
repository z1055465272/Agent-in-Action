#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Agent 微调数据管理工具

本模块演示了 Agent 微调过程中的数据管理流程，包括：
1. 数据生成 - 从原始数据生成对话训练数据
2. 格式转换 - 在不同微调格式之间转换
3. 训练管理 - 训练配置与进度管理

所有 LLM 调用均为模拟实现，返回中文文本。
无需 API 密钥即可运行。

用法：
    PYTHONIOENCODING=utf-8 python 01-fine-tuning.py
"""

import json
import os
import random
import time
from dataclasses import dataclass, field, asdict
from typing import Any


# ============================================================
# 模拟 LLM 调用
# ============================================================

def mock_llm_chat(messages: list[dict], temperature: float = 0.7) -> str:
    """模拟 LLM 聊天补全调用"""
    user_msg = ""
    for msg in reversed(messages):
        if msg["role"] == "user":
            user_msg = msg["content"]
            break

    responses = {
        "生成客服对话": (
            "用户：你好，我想查询我的订单状态。\n"
            "助手：您好！请问您能提供订单号吗？\n"
            "用户：订单号是 ORD-2024-0089。\n"
            "助手：好的，我帮您查询一下。您的订单目前处于「已发货」状态，"
            "预计后天到达。\n用户：太好了，谢谢！\n助手：不客气，还有其他需要吗？"
        ),
        "生成退货对话": (
            "用户：我要退货。\n"
            "助手：好的，请问您要退货的原因是什么？\n"
            "用户：商品尺寸不合适。\n"
            "助手：明白了。我已为您创建退货申请，退货编号为 RET-2024-0032。"
            "请将商品寄回，我们收到后会为您处理退款。\n用户：好的，谢谢。"
        ),
        "生成退款对话": (
            "用户：我的退款什么时候到账？\n"
            "助手：您好，我查一下您的退款进度。您的退款申请已于三天前审核通过，"
            "预计 1-3 个工作日内到账，请耐心等待。\n用户：好的，我等等看。\n"
            "助手：如果超过时间未到账，请随时联系我们。"
        ),
    }

    for keyword, response in responses.items():
        if keyword in user_msg:
            return response

    return "助手：您好，我是智能客服助手，请问有什么可以帮助您的？"


def mock_llm_judge(generated: str, criteria: str) -> dict:
    """模拟 LLM 作为评判模型评估生成质量"""
    score = random.uniform(0.7, 0.98)
    return {
        "score": round(score, 4),
        "passed": score >= 0.8,
        "feedback": f"生成质量评估完成：{criteria} 维度得分 {score:.2f}",
    }


# ============================================================
# 数据类型定义
# ============================================================

@dataclass
class Message:
    """单条对话消息"""
    role: str
    content: str
    tool_calls: list = field(default_factory=list)
    tool_call_id: str = ""


@dataclass
class Conversation:
    """一条完整的对话数据"""
    messages: list[Message]
    source: str = ""
    quality_score: float = 0.0
    metadata: dict = field(default_factory=dict)

    def to_openai_format(self) -> dict:
        """转换为 OpenAI 微调格式"""
        return {
            "messages": [
                {"role": m.role, "content": m.content}
                for m in self.messages
            ]
        }

    def to_jsonl_line(self) -> str:
        """转换为 JSONL 的一行"""
        return json.dumps(self.to_openai_format(), ensure_ascii=False)


class FineTuningDataset:
    """微调数据集管理器"""

    def __init__(self, name: str = ""):
        self.name = name
        self.conversations: list[Conversation] = []
        self.version = "1.0.0"

    def add_conversation(self, conv: Conversation) -> None:
        self.conversations.append(conv)

    def split(self, train_ratio: float = 0.8, val_ratio: float = 0.1):
        """划分为训练集、验证集、测试集"""
        random.shuffle(self.conversations)
        n = len(self.conversations)
        train_end = int(n * train_ratio)
        val_end = train_end + int(n * val_ratio)

        train_set = FineTuningDataset(f"{self.name}_train")
        train_set.conversations = self.conversations[:train_end]

        val_set = FineTuningDataset(f"{self.name}_val")
        val_set.conversations = self.conversations[train_end:val_end]

        test_set = FineTuningDataset(f"{self.name}_test")
        test_set.conversations = self.conversations[val_end:]

        return train_set, val_set, test_set

    def export_jsonl(self, filepath: str) -> None:
        """导出为 JSONL 文件"""
        with open(filepath, "w", encoding="utf-8") as f:
            for conv in self.conversations:
                f.write(conv.to_jsonl_line() + "\n")
        print(f"[导出] 已导出 {len(self.conversations)} 条数据到 {filepath}")

    def stats(self) -> dict:
        """数据统计"""
        if not self.conversations:
            return {"total": 0}
        total_msgs = sum(len(c.messages) for c in self.conversations)
        avg_msgs = total_msgs / len(self.conversations)
        return {
            "total": len(self.conversations),
            "total_messages": total_msgs,
            "avg_messages_per_conv": round(avg_msgs, 2),
            "avg_quality": round(
                sum(c.quality_score for c in self.conversations) / len(self.conversations),
                4,
            ),
        }


# ============================================================
# 数据生成器
# ============================================================

class DataGenerator:
    """微调数据生成器"""

    def __init__(self):
        self.templates = [
            "生成{scenario}对话",
            "生成{scenario}对话，要求包含{requirement}",
        ]

    def generate_from_template(self, scenario: str, requirement: str = "") -> Conversation:
        """基于模板生成对话数据"""
        prompt = random.choice(self.templates).format(
            scenario=scenario, requirement=requirement
        )
        messages = [
            Message(role="system", content="你是一个专业的客服 Agent。"),
            Message(role="user", content=prompt),
        ]

        generated = mock_llm_chat(
            [{"role": m.role, "content": m.content} for m in messages]
        )

        parsed_messages = self._parse_generated(generated)
        conv = Conversation(
            messages=[
                Message(role="system", content="你是一个专业的客服 Agent。")
            ] + parsed_messages,
            source="template_generation",
        )

        eval_result = mock_llm_judge(generated, "对话流畅度与任务完成度")
        conv.quality_score = eval_result["score"]

        return conv

    def _parse_generated(self, text: str) -> list[Message]:
        """解析 LLM 生成的对话文本为消息列表"""
        messages = []
        lines = text.strip().split("\n")
        for line in lines:
            line = line.strip()
            if line.startswith("用户："):
                messages.append(Message(role="user", content=line[3:]))
            elif line.startswith("助手："):
                messages.append(Message(role="assistant", content=line[3:]))
        return messages

    def augment(self, conv: Conversation) -> Conversation:
        """数据增强：同义改写"""
        augmented_msgs = []
        for msg in conv.messages:
            if msg.role == "user":
                augmented_msgs.append(
                    Message(
                        role="user",
                        content=msg.content
                        .replace("你好", "您好")
                        .replace("谢谢", "感谢")
                        .replace("好的", "可以"),
                    )
                )
            else:
                augmented_msgs.append(msg)
        return Conversation(
            messages=augmented_msgs,
            source="augmented",
            quality_score=conv.quality_score * 0.95,
        )


# ============================================================
# 训练管理器
# ============================================================

@dataclass
class TrainingConfig:
    """LoRA 训练配置"""
    base_model: str = "Qwen2.5-7B"
    lora_r: int = 8
    lora_alpha: int = 32
    lora_dropout: float = 0.1
    target_modules: list = field(default_factory=lambda: ["q_proj", "v_proj"])
    learning_rate: float = 2e-4
    batch_size: int = 4
    num_epochs: int = 3
    max_seq_length: int = 2048

    def display(self) -> None:
        """显示训练配置"""
        print("\n" + "=" * 50)
        print("LoRA 训练配置")
        print("=" * 50)
        for key, value in asdict(self).items():
            print(f"  {key}: {value}")
        print("=" * 50 + "\n")


class TrainingManager:
    """训练过程管理器"""

    def __init__(self, config: TrainingConfig):
        self.config = config
        self.current_epoch = 0
        self.loss_history: list[float] = []
        self.best_loss = float("inf")

    def train_epoch(self, train_data: FineTuningDataset) -> dict:
        """模拟一个训练轮次"""
        self.current_epoch += 1
        epoch_loss = 0.0
        num_batches = max(1, len(train_data.conversations) // self.config.batch_size)

        for batch_idx in range(num_batches):
            batch_loss = random.uniform(0.3, 1.0) / (self.current_epoch * 0.5 + 1)
            epoch_loss += batch_loss
            time.sleep(0.05)

        avg_loss = round(epoch_loss / num_batches, 4)
        self.loss_history.append(avg_loss)

        if avg_loss < self.best_loss:
            self.best_loss = avg_loss

        return {"epoch": self.current_epoch, "avg_loss": avg_loss, "best_loss": self.best_loss}

    def evaluate(self, val_data: FineTuningDataset) -> dict:
        """模拟验证"""
        accuracy = min(0.95, 0.75 + self.current_epoch * 0.05)
        return {
            "accuracy": round(accuracy, 4),
            "tool_call_accuracy": round(accuracy * 0.95, 4),
            "instruction_following": round(min(1.0, accuracy + 0.02), 4),
        }


# ============================================================
# 主流程演示
# ============================================================

def main():
    print("=" * 60)
    print("Agent 微调数据管理工具")
    print("=" * 60)

    # 1. 数据生成
    print("\n[阶段 1] 生成微调数据\n")
    generator = DataGenerator()
    dataset = FineTuningDataset("客服 Agent 微调数据")

    scenarios = [
        ("客服对话", "包含订单查询"),
        ("退货对话", "包含退货流程"),
        ("退款对话", "包含退款进度查询"),
    ]

    for scenario, req in scenarios:
        conv = generator.generate_from_template(scenario, req)
        dataset.add_conversation(conv)
        print(f"  [+] 生成: {scenario} (质量评分: {conv.quality_score:.4f})")

    # 数据增强
    print("\n[增强] 对数据进行同义改写增强\n")
    augmented_count = 0
    original_convs = list(dataset.conversations)
    for conv in original_convs:
        aug_conv = generator.augment(conv)
        if aug_conv.quality_score > 0.7:
            dataset.add_conversation(aug_conv)
            augmented_count += 1
    print(f"  [+] 增强生成: {augmented_count} 条")

    # 2. 数据统计与划分
    print("\n[阶段 2] 数据统计与划分\n")
    stats = dataset.stats()
    print(f"  总对话数: {stats['total']}")
    print(f"  总消息数: {stats['total_messages']}")
    print(f"  平均每轮消息数: {stats['avg_messages_per_conv']}")
    print(f"  平均质量评分: {stats['avg_quality']}")

    train_set, val_set, test_set = dataset.split(0.8, 0.1)
    print(f"\n  训练集: {len(train_set.conversations)} 条")
    print(f"  验证集: {len(val_set.conversations)} 条")
    print(f"  测试集: {len(test_set.conversations)} 条")

    # 3. 导出数据
    print("\n[阶段 3] 导出数据\n")
    export_dir = "ft_data"
    os.makedirs(export_dir, exist_ok=True)
    train_set.export_jsonl(os.path.join(export_dir, "train.jsonl"))
    val_set.export_jsonl(os.path.join(export_dir, "val.jsonl"))
    test_set.export_jsonl(os.path.join(export_dir, "test.jsonl"))

    # 4. 训练配置与管理
    print("\n[阶段 4] 训练管理\n")
    config = TrainingConfig(
        base_model="Qwen2.5-7B",
        lora_r=16,
        lora_alpha=64,
        lora_dropout=0.05,
    )
    config.display()

    manager = TrainingManager(config)

    for epoch in range(1, config.num_epochs + 1):
        train_result = manager.train_epoch(train_set)
        eval_result = manager.evaluate(val_set)
        print(
            f"  Epoch {train_result['epoch']}: "
            f"loss={train_result['avg_loss']:.4f}, "
            f"acc={eval_result['accuracy']:.4f}, "
            f"tool_acc={eval_result['tool_call_accuracy']:.4f}"
        )

    print(f"\n  [完成] 最佳损失: {manager.best_loss:.4f}")
    print(f"  [完成] 损失历史: {[round(l, 4) for l in manager.loss_history]}")

    print("\n" + "=" * 60)
    print("演示完成！以上展示了 Agent 微调的完整数据管理流程。")
    print("=" * 60)


if __name__ == "__main__":
    main()
