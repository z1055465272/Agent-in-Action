"""
01-basic-chat-memory.py
========================
基础内存对话存储 —— Agent 最原始的记忆方式。

核心概念：
  1. 消息列表存储（append-only list）
  2. 上下文检索（全部 / 最近 N 条）
  3. 滑动窗口（超限时丢弃最早的消息）
  4. 模拟 LLM 调用（无需 API Key）

运行方式：
  python 01-basic-chat-memory.py
"""

from __future__ import annotations

import time
import json
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Literal

# ---------------------------------------------------------------------------
# 1. 消息模型
# ---------------------------------------------------------------------------

@dataclass
class ChatMessage:
    """单条对话消息。"""
    role: Literal["system", "user", "assistant"]
    content: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    def __str__(self) -> str:
        ts = time.strftime("%H:%M:%S", time.localtime(self.timestamp))
        return f"[{ts}] {self.role.upper()}: {self.content[:60]}{'...' if len(self.content) > 60 else ''}"


# ---------------------------------------------------------------------------
# 2. 记忆管理器 —— 核心数据结构
# ---------------------------------------------------------------------------

class ChatMemory:
    """基于列表的对话记忆，支持滑动窗口。"""

    def __init__(self, max_window_size: int = 6):
        """
        Args:
            max_window_size: 滑动窗口最大消息数（含 system 消息）。
                            超过此数量时，丢弃最旧的 user/assistant 对。
        """
        self._messages: List[ChatMessage] = []
        self._max_window_size = max_window_size

    # ---- 写操作 ------------------------------------------------------------

    def add_message(self, role: str, content: str) -> ChatMessage:
        """添加一条消息并自动执行滑动窗口裁剪。"""
        msg = ChatMessage(role=role, content=content)
        self._messages.append(msg)
        self._apply_sliding_window()
        return msg

    def add_system(self, content: str) -> ChatMessage:
        """添加系统消息（不会被滑动窗口丢弃）。"""
        msg = ChatMessage(role="system", content=content)
        self._messages.insert(0, msg)   # system 始终在开头
        return msg

    # ---- 读操作 ------------------------------------------------------------

    def get_all(self) -> List[ChatMessage]:
        """获取全部消息。"""
        return self._messages.copy()

    def get_recent(self, n: int) -> List[ChatMessage]:
        """获取最近 N 条消息。"""
        return self._messages[-n:].copy()

    def get_context(self, include_system: bool = True,
                    last_k: Optional[int] = None) -> List[dict]:
        """
        获取适合传给 LLM 的上下文（dict 列表）。
        如果指定 last_k，只取最近 K 条（system 总是保留）。
        """
        if last_k is not None and last_k < len(self._messages):
            # 保留 system + 最近 last_k 条
            system_msgs = [m for m in self._messages if m.role == "system"]
            recent_msgs = self._messages[-last_k:]
            selected = system_msgs + [m for m in recent_msgs if m.role != "system"]
        else:
            selected = self._messages

        if not include_system:
            selected = [m for m in selected if m.role != "system"]

        return [{"role": m.role, "content": m.content} for m in selected]

    def count(self) -> int:
        return len(self._messages)

    def token_estimate(self) -> int:
        """粗略估算 token 数（中英文混合：~1.5 token/字符）。"""
        total_chars = sum(len(m.content) for m in self._messages)
        return int(total_chars * 1.5)

    # ---- 滑动窗口 ----------------------------------------------------------

    def _apply_sliding_window(self):
        """
        当消息数超过 max_window_size 时，丢弃最早的非 system 消息。
        策略：保留 system + 最新的 (max_window_size - 1) 条。
        """
        non_system = [m for m in self._messages if m.role != "system"]
        system_msgs = [m for m in self._messages if m.role == "system"]

        if len(non_system) > self._max_window_size:
            # 只保留最近 max_window_size 条非 system 消息
            non_system = non_system[-self._max_window_size:]
            self._messages = system_msgs + non_system

    def reset(self):
        """清空所有消息。"""
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)

    def __repr__(self) -> str:
        return (f"ChatMemory(messages={len(self._messages)}, "
                f"window={self._max_window_size}, "
                f"~tokens={self.token_estimate()})")


# ---------------------------------------------------------------------------
# 3. 模拟 LLM（无需 API Key）
# ---------------------------------------------------------------------------

class MockLLM:
    """模拟大语言模型，根据对话历史生成回复。"""

    def __init__(self, model_name: str = "MockGPT-4"):
        self.model_name = model_name

    def generate(self, context: List[dict]) -> str:
        """
        模拟 LLM 调用：根据上下文生成回复。
        实际项目中此处应替换为真实的 API 调用。
        """
        # 模拟推理延迟
        time.sleep(0.3)

        # 从上下文中提取最后一条用户消息
        user_msg = ""
        for m in reversed(context):
            if m["role"] == "user":
                user_msg = m["content"]
                break

        # 模拟回复逻辑
        replies = {
            "你好": "你好！我是智能助手，有什么可以帮你的吗？",
            "你叫什么": "我叫 MockGPT，一个模拟的 AI 助手。",
            "天气": "抱歉，我没有联网能力，无法查询实时天气。",
            "记忆": "记忆是 Agent 的核心能力之一。当前我使用列表存储所有对话历史，并支持滑动窗口裁剪。",
        }

        # 关键词匹配
        for keyword, reply in replies.items():
            if keyword in user_msg:
                return reply

        # 默认回复
        return (f"收到你的消息：\"{user_msg[:30]}{'...' if len(user_msg) > 30 else ''}\""
                f" 当前对话共 {len(context)} 轮上下文。")


# ---------------------------------------------------------------------------
# 4. Agent —— 将 Memory + LLM 组装在一起
# ---------------------------------------------------------------------------

class ChatAgent:
    """一个拥有记忆的简单对话 Agent。"""

    def __init__(self, system_prompt: str = "你是一个有用的助手。"):
        self.memory = ChatMemory(max_window_size=6)
        self.llm = MockLLM()
        # 初始化 system 消息
        self.memory.add_system(system_prompt)

    def chat(self, user_input: str) -> str:
        """单轮对话：记忆用户输入 -> LLM 推理 -> 记忆模型输出。"""
        # 1) 存储用户消息
        self.memory.add_message("user", user_input)

        # 2) 构建上下文
        context = self.memory.get_context(last_k=6)

        # 3) LLM 推理
        reply = self.llm.generate(context)

        # 4) 存储助手回复
        self.memory.add_message("assistant", reply)

        return reply

    def show_memory_state(self, label: str = ""):
        """打印当前记忆状态。"""
        sep = "=" * 60
        width = len(sep)
        print(f"\n{sep}")
        print(f"  记忆状态 [{label}]".center(width))
        print(f"  {self.memory}")
        print(sep)
        for msg in self.memory.get_all():
            print(f"  {msg}")
        print(sep)


# ---------------------------------------------------------------------------
# 5. 演示入口
# ---------------------------------------------------------------------------

def demo():
    print("=" * 60)
    print("  基础内存对话存储演示 (Basic Chat Memory)".center(60))
    print("  展示 Agent 如何利用列表存储对话历史".center(60))
    print("=" * 60)

    # ---- 创建 Agent ----
    agent = ChatAgent(
        system_prompt="你是 MockGPT，一个模拟助手。请用中文回答用户问题。"
    )
    agent.show_memory_state("初始化")

    # ---- 第一轮对话 ----
    print("\n>>> 用户: 你好")
    reply = agent.chat("你好")
    print(f"<<< 助手: {reply}")
    agent.show_memory_state("第 1 轮结束")

    # ---- 第二轮对话 ----
    print("\n>>> 用户: 你叫什么")
    reply = agent.chat("你叫什么")
    print(f"<<< 助手: {reply}")
    agent.show_memory_state("第 2 轮结束")

    # ---- 第三轮对话 ----
    print("\n>>> 用户: 什么是记忆")
    reply = agent.chat("什么是记忆")
    print(f"<<< 助手: {reply}")
    agent.show_memory_state("第 3 轮结束")

    # ---- 第四轮对话（填满窗口） ----
    print("\n>>> 用户: 今天的天气怎么样")
    reply = agent.chat("今天的天气怎么样")
    print(f"<<< 助手: {reply}")
    agent.show_memory_state("第 4 轮结束")

    # ---- 第五轮对话（触发滑动窗口，丢弃最旧消息） ----
    print("\n>>> 用户: 你还记得我第一句说了什么吗？")
    reply = agent.chat("你还记得我第一句说了什么吗？")
    print(f"<<< 助手: {reply}")
    agent.show_memory_state("第 5 轮结束 (滑动窗口已触发)")

    # ---- 单独演示 get_context 方法 ----
    print("\n" + "=" * 60)
    print("  get_context() 方法演示".center(60))
    print("=" * 60)
    print("\n>>> 最近 2 条上下文:")
    for msg in agent.memory.get_context(last_k=2):
        print(f"    {msg['role']}: {msg['content'][:50]}...")

    print("\n>>> 全部上下文（不含 system）:")
    for msg in agent.memory.get_context(include_system=False):
        print(f"    {msg['role']}: {msg['content'][:50]}...")

    # ---- token 估算 ----
    print(f"\n  估算 Token 数: {agent.memory.token_estimate()}")

    # ---- 重置记忆 ----
    print("\n>>> 执行 memory.reset()，清空所有历史...")
    agent.memory.reset()
    agent.show_memory_state("重置后")

    print("\n" + "=" * 60)
    print("  演示结束".center(60))
    print("=" * 60)


if __name__ == "__main__":
    demo()
