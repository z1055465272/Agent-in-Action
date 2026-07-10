# 方案一：感官记忆（对话缓存）

## 1. 什么是感官/工作记忆

感官记忆（Sensory Memory）在 LLM Agent 的上下文中，指的是**当前对话轮次内可访问的全部上下文信息**。它类比于人类的短时/工作记忆——即 Agent 在当前会话中"看到"的所有消息，包括系统提示、用户输入、工具调用结果以及模型的历史回复。

在技术层面，感官记忆就是 LLM 上下文窗口（Context Window）中填充的消息列表。它是所有记忆层级中最短命但也最精确的一层：一旦会话结束或上下文被截断，这部分记忆就永久丢失。

**核心特征：**

- **生命周期短**：仅存在于当前对话轮次或会话期间。
- **容量有限**：受限于 LLM 的上下文窗口大小（如 8K、32K、128K tokens）。
- **高保真度**：原始信息无压缩、无摘要，直接保留。
- **自动刷新**：每轮交互都会追加新消息，旧消息随滑动窗口被淘汰。

## 2. 实现方案：基于滑动窗口的内存消息列表

最直接的感官记忆实现是维护一个**有序的消息列表**，并在每次交互时向列表追加新消息。当消息总长度超过预设阈值时，从列表头部（最早的消息）开始移除，直到总长度低于阈值。

### 滑动窗口策略

```
输入: 新消息 msg, 当前消息列表 messages, 最大 token 限制 max_tokens
输出: 裁剪后的消息列表

1. 将 msg 追加到 messages 末尾
2. 计算 messages 的总 token 数 total
3. while total > max_tokens:
   a. 移除 messages[0]（最早的消息）
   b. 重新计算 total
4. 返回 messages
```

### 保留策略的关键选择

| 策略 | 做法 | 适用场景 |
|------|------|----------|
| **保留系统提示** | 系统提示不参与滑动淘汰 | 所有场景，系统提示通常必须保留 |
| **保留最近 N 轮** | 固定保留最近 N 轮用户-助手对话对 | 对话历史重要性递减的场景 |
| **保留最近 N 条消息** | 按消息条数而非轮次截断 | 工具调用密集的场景 |
| **基于 Token 精确截断** | 精确计算每条消息的 token 数，按需移除 | 上下文窗口接近极限的场景 |

## 3. 代码示例

以下是一个基于滑动窗口的感官记忆实现：

```python
import tiktoken
from typing import List, Dict, Any

class SensoryMemory:
    """感官记忆：基于滑动窗口的对话缓存。"""

    def __init__(self, max_tokens: int = 4096, model: str = "gpt-4"):
        self.max_tokens = max_tokens
        self.encoding = tiktoken.encoding_for_model(model)
        self.messages: List[Dict[str, Any]] = []

    def _count_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """计算消息列表的总 token 数。"""
        text = ""
        for msg in messages:
            text += msg.get("content", "") or ""
        return len(self.encoding.encode(text))

    def add_message(self, role: str, content: str, **kwargs) -> None:
        """添加一条消息，并自动执行滑动窗口淘汰。"""
        new_msg = {"role": role, "content": content, **kwargs}
        self.messages.append(new_msg)
        self._evict_if_needed()

    def _evict_if_needed(self) -> None:
        """当总 token 超过上限时，从最早的消息开始淘汰。"""
        # 始终保留第一条消息（通常是系统提示）
        while len(self.messages) > 1:
            total = self._count_tokens(self.messages)
            if total <= self.max_tokens:
                break
            # 移除最早的非系统消息
            removed = self.messages.pop(1)
            print(f"[SensoryMemory] 淘汰消息: role={removed['role']}, "
                  f"content_preview={removed['content'][:50]}...")

    def get_context(self) -> List[Dict[str, Any]]:
        """获取当前完整的上下文消息列表。"""
        return self.messages

    def clear(self) -> None:
        """清空所有消息（保留系统提示请手动处理）。"""
        self.messages.clear()


# 使用示例
if __name__ == "__main__":
    memory = SensoryMemory(max_tokens=1000)

    # 添加系统提示（不会被淘汰）
    memory.add_message("system", "你是一个 helpful assistant。")

    # 模拟多轮对话
    for i in range(20):
        memory.add_message("user", f"这是第 {i+1} 轮的用户消息，包含一些上下文信息。")
        memory.add_message("assistant", f"这是第 {i+1} 轮的助手回复。")

    context = memory.get_context()
    print(f"\n最终上下文包含 {len(context)} 条消息")
    print(f"第一条消息 role: {context[0]['role']}")
    print(f"最后一条消息 role: {context[-1]['role']}")
```

## 4. 优缺点分析

### 优点

| 优点 | 说明 |
|------|------|
| **实现简单** | 仅需维护一个列表和简单的 token 计数逻辑，无外部存储依赖 |
| **无延迟** | 所有数据在内存中，访问延迟为纳秒级 |
| **高保真度** | 消息内容完全无损，不丢失细节 |
| **无额外成本** | 不需要向量数据库、外部缓存等基础设施 |
| **易于调试** | 可以直接查看和打印当前完整的消息列表 |

### 缺点

| 缺点 | 说明 |
|------|------|
| **容量有限** | 受 LLM 上下文窗口上限约束，无法保留长时间的历史 |
| **信息丢失** | 滑动窗口淘汰最早消息，可能丢弃关键的上文信息 |
| **无持久化** | 进程重启后记忆全部丢失，无法跨会话复用 |
| **线性成本** | 每轮都要对整个消息列表进行 token 计数，O(n) 复杂度 |
| **缺乏结构化** | 所有消息平铺存储，无法表达记忆的重要性层级 |

## 5. 适用场景

感官记忆（对话缓存）最适合以下场景：

### 强烈推荐使用

- **单轮/短对话应用**：如问答机器人、单次代码生成，上下文窗口足够容纳全部内容。
- **Agent 内部子任务**：Agent 执行一个原子操作时（如调用一次工具、生成一段 SQL），使用感官记忆即可满足需求。
- **原型验证阶段**：在项目早期快速验证核心逻辑，无需引入复杂的记忆系统。
- **固定上下文的工具调用**：每次调用都有完整的上下文输入，不需要跨轮次记忆。

### 不建议单独使用

- **需要长期记忆的助手**：如个人助手需要记住用户偏好、历史对话，感官记忆无法满足，需要结合短期记忆（向量检索）和长期记忆（持久化存储）。
- **超长对话场景**：当对话轮次超过数十轮，滑动窗口会丢失大量上下文，导致 Agent "失忆"。
- **跨会话应用**：需要跨天、跨设备保持记忆的场景，感官记忆无法持久化。

### 混合方案建议

在实际生产系统中，感官记忆通常作为**第一层缓存**与其他记忆层级配合使用：

```
感官记忆 (当前对话缓存)
    |
    v  (上下文溢出时)
短期记忆 (向量检索 + RAG)
    |
    v  (重要信息固化)
长期记忆 (持久化存储, 如 SQLite/Redis)
```

**实践建议**：始终将感官记忆作为默认的记忆实现，并在检测到上下文即将溢出时，主动将早期的重要信息压缩摘要后存入短期记忆层。

---

*对应代码位置：`memory/sensory_memory.py`*
