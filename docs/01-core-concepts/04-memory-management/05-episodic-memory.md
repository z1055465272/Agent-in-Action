# 方案四: 情节记忆 (经验学习)

## 1. 什么是情节记忆

情节记忆 (Episodic Memory) 是智能体对**过去经历与结果**的显式记录与回放能力。与语义记忆存储"事实知识"不同，情节记忆存储的是"发生了什么、结果如何、当时怎么做的"——它是对历史交互事件的时序化记录。

### 核心特征

| 特征 | 说明 |
|------|------|
| 时序性 | 记录事件发生的先后顺序，保留上下文关联 |
| 体验性 | 包含智能体在特定时刻的观察、行动和反馈 |
| 结果导向 | 每条记录都关联一个明确的成败结果或奖惩信号 |
| 可检索性 | 支持按相似度、时间范围、结果类型等维度查询 |

### 与语义记忆的区别

```text
语义记忆: "当用户说 '退款' 时，应该调用 refund_order 工具"
情节记忆: "2025-03-15 14:32: 用户说 '退款'，我调了 refund_order，返回成功，用户满意"
           2025-03-16 09:12: 用户说 '退款'，我调了 cancel_order，返回错误，用户不满"
```

语义记忆是"规则"，情节记忆是"案例"。

---

## 2. 智能体如何从过去成败中学习

### 学习循环

```
  经历事件
     │
     ▼
  记录情节 (observation + action + outcome)
     │
     ▼
  存储到情节库
     │
     ▼
  新事件到来 → 检索相似情节 → 提取教训 → 指导决策
     │
     ▼
  执行 → 记录结果 → (闭环)
```

### 成功学习模式

当智能体面临与历史相似的情境时，它通过情节记忆做类比推理:

```
当前输入: "帮我查一下上周的订单状态"

检索到的相似情节:
  - [成功] 2025-06-01: "查订单" → 调用了 query_orders(user_id=current) → 返回数据 → 用户满意
  - [失败] 2025-05-20: "查订单" → 调用了 get_all_orders() (无权限) → 403错误 → 用户不满

推理结论: 使用 query_orders 并带上 user_id 参数，不要用 get_all_orders
```

### 失败模式规避

智能体从失败中学习的效果通常比从成功中学习更显著。典型做法:

1. **负样本标记**: 为失败情节打上高权重标签
2. **反模式索引**: 建立"不要这样做"的索引结构
3. **惩罚回放**: 在训练或推理时优先回顾失败案例

```python
class Episode:
    def __init__(self, observation, action, outcome, reward):
        self.observation = observation
        self.action = action
        self.outcome = outcome  # "success" | "failure" | "partial"
        self.reward = reward    # -1.0 ~ 1.0
        self.timestamp = now()
        self.embedding = embed(observation)

    def is_failure(self):
        return self.reward < 0.3 or self.outcome == "failure"

    def weight(self):
        """失败情节在检索时获得更高权重"""
        return 2.0 if self.is_failure() else 1.0
```

---

## 3. 实现方案: 存储对话摘要 + 结果

### 数据结构设计

```python
@dataclass
class EpisodicMemoryEntry:
    id: str                     # 唯一标识
    session_id: str             # 所属会话
    timestamp: datetime         # 发生时间

    # 核心内容
    summary: str                # 对话摘要（用 LLM 生成，压缩长度）
    user_intent: str            # 用户意图分类
    action_taken: str           # 智能体采取的行动
    action_params: dict         # 行动参数
    outcome: str                # "success" | "failure" | "partial"
    reward_score: float         # 0.0 ~ 1.0

    # 上下文
    user_id: str                # 用户标识
    task_type: str              # 任务类型标签
    domain: str                 # 领域

    # 嵌入向量（用于语义检索）
    embedding: List[float] = None

    # 标签
    tags: List[str] = field(default_factory=list)
    # 失败原因分析（仅失败时填写）
    failure_reason: str = None
```

### 存储引擎实现

```python
import sqlite3
import json
import numpy as np
from datetime import datetime
from typing import List, Optional

class EpisodicMemoryStore:
    def __init__(self, db_path: str):
        self.conn = sqlite3.connect(db_path)
        self._init_db()

    def _init_db(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS episodes (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                timestamp TEXT,
                summary TEXT,
                user_intent TEXT,
                action_taken TEXT,
                action_params TEXT,
                outcome TEXT,
                reward_score REAL,
                user_id TEXT,
                task_type TEXT,
                domain TEXT,
                embedding BLOB,
                tags TEXT,
                failure_reason TEXT
            )
        """)
        # 索引
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_outcome ON episodes(outcome)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_task_type ON episodes(task_type)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_user ON episodes(user_id)")
        self.conn.commit()

    def save(self, entry: EpisodicMemoryEntry):
        self.conn.execute("""
            INSERT OR REPLACE INTO episodes
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            entry.id, entry.session_id, entry.timestamp.isoformat(),
            entry.summary, entry.user_intent, entry.action_taken,
            json.dumps(entry.action_params), entry.outcome,
            entry.reward_score, entry.user_id, entry.task_type,
            entry.domain,
            entry.embedding.tobytes() if entry.embedding is not None else None,
            json.dumps(entry.tags), entry.failure_reason
        ))
        self.conn.commit()

    def search_by_similarity(self, query_embedding: np.ndarray,
                             top_k: int = 5,
                             min_reward: float = None,
                             task_type: str = None) -> List[EpisodicMemoryEntry]:
        """
        通过向量相似度检索最相关的情节。
        实际生产环境应使用专门的向量数据库（如 Chroma, Qdrant）。
        这里展示核心逻辑。
        """
        cursor = self.conn.execute("SELECT * FROM episodes")
        results = []
        for row in cursor.fetchall():
            entry = self._row_to_entry(row)
            if min_reward is not None and entry.reward_score < min_reward:
                continue
            if task_type is not None and entry.task_type != task_type:
                continue
            if entry.embedding is not None:
                emb = np.frombuffer(entry.embedding, dtype=np.float32)
                similarity = np.dot(query_embedding, emb) / (
                    np.linalg.norm(query_embedding) * np.linalg.norm(emb)
                )
                results.append((similarity, entry))

        results.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in results[:top_k]]

    def search_recent_failures(self, limit: int = 10) -> List[EpisodicMemoryEntry]:
        cursor = self.conn.execute("""
            SELECT * FROM episodes
            WHERE outcome = 'failure'
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))
        return [self._row_to_entry(row) for row in cursor.fetchall()]

    def _row_to_entry(self, row) -> EpisodicMemoryEntry:
        return EpisodicMemoryEntry(
            id=row[0], session_id=row[1],
            timestamp=datetime.fromisoformat(row[2]),
            summary=row[3], user_intent=row[4],
            action_taken=row[5], action_params=json.loads(row[6]),
            outcome=row[7], reward_score=row[8],
            user_id=row[9], task_type=row[10], domain=row[11],
            embedding=np.frombuffer(row[12], dtype=np.float32) if row[12] else None,
            tags=json.loads(row[13]), failure_reason=row[14]
        )
```

### 对话摘要生成

用 LLM 将长对话压缩为情节摘要，减少存储开销并提升检索质量:

```python
def summarize_conversation(messages: List[dict]) -> str:
    """用 LLM 将对话压缩为摘要"""
    prompt = f"""将以下对话压缩为一条简短的情节记忆（50字以内）。
保留: 用户意图、智能体采取的行动、最终结果。

对话:
{format_messages(messages)}

摘要:"""
    return llm_call(prompt)


def extract_reward(messages: List[dict]) -> float:
    """从对话末尾推断奖励分数"""
    last_user_msg = find_last_user_message(messages)
    if not last_user_msg:
        return 0.5

    positive_keywords = ["谢谢", "很好", "不错", "正确", "满意", "是的", "没错"]
    negative_keywords = ["不对", "错误", "不是", "差劲", "不满意", "重新", "错了"]

    text = last_user_msg.lower()
    score = 0.5
    for kw in positive_keywords:
        if kw in text:
            score += 0.1
    for kw in negative_keywords:
        if kw in text:
            score -= 0.15
    return max(0.0, min(1.0, score))
```

---

## 4. 代码参考

### 完整的情节记忆 Agent 装饰器

```python
import uuid
from functools import wraps

def with_episodic_memory(memory_store: EpisodicMemoryStore,
                         top_k: int = 3,
                         min_similarity: float = 0.6):
    """
    装饰器: 为 Agent 添加情节记忆能力。
    每次调用前检索相似情节，调用后记录结果。
    """
    def decorator(func):
        @wraps(func)
        def wrapper(user_input: str, context: dict, **kwargs):
            # 1. 生成输入嵌入
            input_embedding = embed(user_input)

            # 2. 检索相似情节
            similar_episodes = memory_store.search_by_similarity(
                input_embedding, top_k=top_k
            )

            # 3. 构建情节上下文
            episodic_context = build_episodic_context(similar_episodes)

            # 4. 注入到系统提示中
            enriched_context = {
                **context,
                "episodic_memory": episodic_context
            }

            # 5. 执行原函数
            result = func(user_input, enriched_context, **kwargs)

            # 6. 记录情节
            entry = EpisodicMemoryEntry(
                id=str(uuid.uuid4()),
                session_id=context.get("session_id", "unknown"),
                timestamp=datetime.now(),
                summary=summarize_conversation(context.get("messages", [])),
                user_intent=classify_intent(user_input),
                action_taken=result.get("action", "unknown"),
                action_params=result.get("params", {}),
                outcome="success" if result.get("success") else "failure",
                reward_score=extract_reward(context.get("messages", [])),
                user_id=context.get("user_id", "anonymous"),
                task_type=context.get("task_type", "general"),
                domain=context.get("domain", "general"),
                embedding=input_embedding,
            )
            memory_store.save(entry)

            return result
        return wrapper
    return decorator


def build_episodic_context(episodes: List[EpisodicMemoryEntry]) -> str:
    if not episodes:
        return "没有找到相关的历史经验。"

    lines = ["【相关历史经验】"]
    for ep in episodes:
        outcome_icon = "✓" if ep.outcome == "success" else "✗"
        lines.append(
            f"- [{outcome_icon}] {ep.summary} "
            f"(意图: {ep.user_intent}, 行动: {ep.action_taken}, "
            f"评分: {ep.reward_score:.1f})"
        )
    return "\n".join(lines)
```

### 使用示例

```python
# 初始化
store = EpisodicMemoryStore("agent_memory.db")
agent = create_agent()

@with_episodic_memory(store, top_k=3)
def handle_message(user_input, context):
    return agent.run(user_input, context)

# 第一次调用
handle_message("帮我查订单", {"session_id": "s1", "user_id": "u1"})

# 第二次调用（相似输入，会检索到第一次的经验）
handle_message("查一下我的订单", {"session_id": "s2", "user_id": "u1"})
```

---

## 5. 反思模式: 智能体回顾自身历史

### 定期反思 (Periodic Reflection)

智能体定期回顾自己的情节记忆，从中提炼出可复用的规则和模式:

```python
def reflect_on_recent_experiences(memory_store: EpisodicMemoryStore,
                                   hours_back: int = 24):
    """回顾最近 N 小时内的经历，生成反思摘要"""
    cutoff = datetime.now() - timedelta(hours=hours_back)

    episodes = memory_store.search_by_time_range(cutoff, datetime.now())
    successes = [e for e in episodes if e.outcome == "success"]
    failures = [e for e in episodes if e.outcome == "failure"]

    reflection_prompt = f"""
你是一个智能体，正在回顾自己过去 {hours_back} 小时内的经历。

成功案例 ({len(successes)} 条):
{format_episodes(successes)}

失败案例 ({len(failures)} 条):
{format_episodes(failures)}

请从这些经历中提炼出 3-5 条可复用的经验规则:
1. 哪些做法值得坚持？
2. 哪些做法应该避免？
3. 有没有识别出新的模式或规律？

反思结果:
"""
    reflection = llm_call(reflection_prompt)

    # 将反思结果存入语义记忆（长期知识）
    semantic_memory.save_rule(reflection)

    return reflection
```

### 触发式反思 (Triggered Reflection)

当检测到特定模式时自动触发反思:

```python
def should_reflect(episode: EpisodicMemoryEntry,
                   recent_episodes: List[EpisodicMemoryEntry]) -> bool:
    """判断是否需要触发反思"""
    # 1. 连续失败
    recent_failures = [e for e in recent_episodes[-5:] if e.outcome == "failure"]
    if len(recent_failures) >= 3:
        return True

    # 2. 重复相同错误
    for prev in recent_episodes[:-1]:
        if (prev.failure_reason and episode.failure_reason and
            similar(prev.failure_reason, episode.failure_reason) > 0.8):
            return True

    # 3. 新模式检测：同一任务类型第一次失败
    same_task = [e for e in recent_episodes
                 if e.task_type == episode.task_type]
    if episode.outcome == "failure" and len(same_task) == 1:
        return True

    return False
```

### 反思结果持久化

```python
@dataclass
class Reflection:
    id: str
    timestamp: datetime
    summary: str                    # 反思摘要
    extracted_rules: List[str]      # 提炼的规则
    source_episode_ids: List[str]   # 来源情节 ID
    applies_to_task_types: List[str] # 适用的任务类型
    success_rate: float             # 后续应用该规则的成功率
```

---

## 6. 四种记忆类型对比表

| 维度 | 工作记忆 | 语义记忆 | 程序记忆 | 情节记忆 |
|------|---------|---------|---------|---------|
| **核心内容** | 当前对话上下文 | 事实知识、规则 | 操作技能、流程 | 历史经历、成败案例 |
| **存储形式** | 消息列表 (List[Message]) | 知识图谱 / KV 存储 | 函数 / 工具定义 | 时序事件记录 |
| **生命周期** | 会话级 (短) | 持久化 (长期) | 持久化 (长期) | 持久化 (中-长期) |
| **更新方式** | 每次对话追加 | 知识注入 / 反思提炼 | 代码部署 | 每次交互后写入 |
| **检索方式** | 直接访问最近 N 条 | 语义搜索 / 关系查询 | 工具路由 | 向量相似度 + 结果过滤 |
| **容量** | 数 KB ~ 数百 KB | GB 级 | 固定 (工具集) | MB ~ GB 级 |
| **典型实现** | 滑动窗口 + 摘要 | 向量数据库 (Chroma) | 工具注册表 | SQLite + embedding |
| **遗忘策略** | 超出窗口则丢弃 | 无 (或手动清理) | 无 | TTL / 重要性衰减 |
| **时效性** | 实时 | 不敏感 | 不敏感 | 敏感 (旧经验可能失效) |
| **学习方式** | 无 | 知识注入 | 代码更新 | 经验积累 + 反思 |
| **失败处理** | 上下文丢失 | 知识错误 | 工具缺陷 | 负样本学习 |
| **用户维度** | 不区分 | 不区分 | 不区分 | 按用户 / 任务类型 |
| **跨会话复用** | 否 | 是 | 是 | 是 (按相似度) |
| **适合场景** | 多轮对话、连贯上下文 | 问答、知识密集型任务 | 工具调用、流程自动化 | 自适应优化、错误规避 |
| **不适合场景** | 长期记忆、大规模知识 | 动态变化的上下文 | 非结构化推理 | 冷启动、首次任务 |

---

## 7. 情节记忆何时有用 (以及何时无效)

### 有效场景

| 场景 | 说明 | 效果 |
|------|------|------|
| **重复性任务** | 用户频繁查询类似信息、执行类似操作 | 高 — 经验直接复用 |
| **错误规避** | 某些操作容易出错 (如特定 API 调用) | 极高 — 失败案例价值最大 |
| **个性化适配** | 同一用户有固定偏好或使用模式 | 高 — 按用户检索经验 |
| **领域适应** | Agent 需要适应特定业务领域 | 高 — 积累领域交互经验 |
| **冷启动后** | 初始知识不足，通过少量交互快速学习 | 中 — 需要 3-5 个案例后见效 |
| **多步推理** | 复杂任务需要记住之前的尝试路径 | 高 — 避免重复无效路径 |

### 有效案例

```
场景: 客服 Agent 处理退款请求

无情节记忆:
  Agent: 请问您要退哪个订单？(每次都从头问起)

有情节记忆 (3 次交互后):
  Agent: 您上次退款用的是 order_id = 12345，
          这次还是用同样的方式处理吗？
          上次的经验是直接调用 refund_order 会更快。
```

### 无效或低效场景

| 场景 | 说明 | 原因 |
|------|------|------|
| **冷启动阶段** | 系统刚上线，情节库为空 | 没有经验可以检索 |
| **高度动态环境** | 规则或 API 频繁变更 | 旧经验迅速过时，甚至有害 |
| **一次性问题** | 每次用户请求都是全新的、不重复的 | 检索不到相似案例 |
| **低质量反馈** | 无法准确获取 reward/outcome 信号 | 记录噪音，检索误导 |
| **存储无限膨胀** | 不设 TTL 或容量限制 | 检索性能下降，噪声增多 |
| **隐私敏感场景** | 用户对话内容不可持久化 | 无法构建情节记忆 |

### 缓解冷启动的策略

```python
def warm_up_episodic_memory(memory_store: EpisodicMemoryStore,
                             seed_examples: List[dict]):
    """
    冷启动时注入种子经验，帮助 Agent 快速获得基础经验。
    """
    for example in seed_examples:
        entry = EpisodicMemoryEntry(
            id=str(uuid.uuid4()),
            session_id="seed",
            timestamp=datetime.now(),
            summary=example["summary"],
            user_intent=example["intent"],
            action_taken=example["action"],
            action_params=example.get("params", {}),
            outcome=example["outcome"],
            reward_score=example.get("reward", 0.8),
            user_id="seed_user",
            task_type=example["task_type"],
            domain=example["domain"],
            embedding=embed(example["summary"]),
            tags=example.get("tags", []),
        )
        memory_store.save(entry)


# 种子示例
SEED_EXAMPLES = [
    {
        "summary": "用户查询订单状态，调用 query_orders 成功返回",
        "intent": "query_order",
        "action": "query_orders",
        "outcome": "success",
        "task_type": "order_inquiry",
        "domain": "ecommerce",
    },
    {
        "summary": "用户要求退款但未提供订单号，引导用户提供",
        "intent": "refund",
        "action": "ask_for_order_id",
        "outcome": "success",
        "task_type": "refund",
        "domain": "ecommerce",
    },
]
```

### 防止情节记忆膨胀的策略

```python
class EvictionPolicy(Enum):
    FIFO = "first_in_first_out"
    LRU = "least_recently_used"
    LOW_REWARD = "lowest_reward_first"
    TTL = "time_to_live"


def apply_eviction(memory_store: EpisodicMemoryStore,
                   max_entries: int = 10000,
                   policy: EvictionPolicy = EvictionPolicy.LRU):
    """当情节数超过上限时执行淘汰"""
    count = memory_store.count()
    if count <= max_entries:
        return

    to_delete = count - max_entries
    if policy == EvictionPolicy.FIFO:
        memory_store.delete_oldest(to_delete)
    elif policy == EvictionPolicy.LRU:
        memory_store.delete_least_recently_accessed(to_delete)
    elif policy == EvictionPolicy.LOW_REWARD:
        memory_store.delete_lowest_reward(to_delete, min_reward=0.2)
    elif policy == EvictionPolicy.TTL:
        cutoff = datetime.now() - timedelta(days=30)
        memory_store.delete_older_than(cutoff)
```

---

## 小结

情节记忆是智能体从经验中学习的核心机制。它不依赖静态知识注入，而是通过记录每次交互的"发生了什么、做了什么、结果如何"来积累经验。当与新情境相似的历史经验被检索出来时，智能体可以类比推理、规避已知错误、复用成功模式。

四种记忆类型各有定位:

- **工作记忆**保障对话连贯
- **语义记忆**提供事实知识
- **程序记忆**赋予操作能力
- **情节记忆**赋予学习能力

情节记忆的真正价值在于: 智能体不需要每次都"从零思考"——它带着过去的经验面对未来，每一次交互都在让它变得更好。
