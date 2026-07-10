"""
05-enterprise-memory.py
=======================
企业级记忆系统 —— 融合感官、工作、情景、长期四类记忆，
带遗忘机制、重要性评分、合并管线和监控统计。

核心概念：
  1. 感官记忆 (Sensory Memory)   — 原始输入暂存，快速衰减
  2. 工作记忆 (Working Memory)   — 当前活动上下文，有限容量
  3. 情景记忆 (Episodic Memory)  — 带结果反馈的经验记录
  4. 长期记忆 (Long-term Memory) — 经合并的持久化知识，带重要性评分
  5. 遗忘机制                    — 基于时间衰减 + 重要性阈值
  6. 合并管线 (Consolidation)    — 感官→工作→情景→长期 自动流转
  7. 统计监控                    — 各类记忆使用指标

运行方式：
  python 05-enterprise-memory.py
"""

from __future__ import annotations

import time
import math
import json
import random
from dataclasses import dataclass, field, asdict
from typing import Optional, Literal
from enum import Enum


# ===========================================================================
# 1. 常量与配置
# ===========================================================================

# 衰减参数（秒）
SENSORY_DECAY_SEC = 5.0        # 感官记忆 5 秒后衰减
WORKING_MEMORY_MAX = 7          # 工作记忆容量（7 ± 2）
CONSOLIDATION_INTERVAL = 3      # 每 N 次操作触发一次合并

# 重要性评分权重
IMPORTANCE_WEIGHTS = {
    "recency": 0.25,     # 时间越近越高
    "frequency": 0.20,   # 出现越频繁越高
    "novelty": 0.15,     # 越独特越高
    "impact": 0.25,      # 结果影响度（成功/失败）
    "relevance": 0.15,   # 与当前任务的关联度
}

# 遗忘阈值
FORGET_IMPORTANCE_THRESHOLD = 0.30   # 低于此值可能被遗忘
DECAY_BASE = 0.95                     # 每次衰减乘数


# ===========================================================================
# 2. 数据类型定义
# ===========================================================================

class Outcome(Enum):
    SUCCESS = "成功"
    FAILURE = "失败"
    PARTIAL = "部分成功"
    UNKNOWN = "未知"


@dataclass
class SensoryRecord:
    """感官记忆 —— 原始输入暂存。"""
    id: int
    source: str                          # 输入源（如 "user", "system", "sensor"）
    raw_content: str
    timestamp: float = field(default_factory=time.time)
    attention_score: float = 0.5         # 注意力分数（0~1），决定是否进入工作记忆

    def is_decayed(self) -> bool:
        return (time.time() - self.timestamp) > SENSORY_DECAY_SEC

    def age_sec(self) -> float:
        return time.time() - self.timestamp

    def __str__(self) -> str:
        return (f"[S#{self.id}] {self.source}:{self.raw_content[:40]} "
                f"attn={self.attention_score:.2f} age={self.age_sec():.1f}s")


@dataclass
class WorkingMemoryItem:
    """工作记忆条目。"""
    id: int
    content: str
    source: str
    timestamp: float = field(default_factory=time.time)
    access_count: int = 1
    last_access: float = field(default_factory=time.time)

    def touch(self):
        self.access_count += 1
        self.last_access = time.time()

    def __str__(self) -> str:
        return (f"[W#{self.id}] {self.content[:40]} "
                f"access={self.access_count} last={time.strftime('%H:%M:%S', time.localtime(self.last_access))}")


@dataclass
class EpisodicMemory:
    """情景记忆 —— 一次完整的经验。"""
    id: int
    context: str                         # 情境描述
    action: str                          # 采取的行动
    outcome: Outcome                     # 结果
    reflection: str                      # 反思/学到的经验
    timestamp: float = field(default_factory=time.time)
    importance: float = 0.5              # 动态重要性评分
    consolidated: bool = False           # 是否已合并到长期记忆

    def age_hours(self) -> float:
        return (time.time() - self.timestamp) / 3600.0

    def __str__(self) -> str:
        return (f"[E#{self.id}] ctx={self.context[:30]} "
                f"-> {self.outcome.value} imp={self.importance:.2f} "
                f"age={self.age_hours():.1f}h")


@dataclass
class LongTermMemory:
    """长期记忆 —— 持久化知识，带重要性评分。"""
    id: int
    topic: str                           # 主题/概念
    content: str                         # 知识内容
    source_episode_ids: list[int] = field(default_factory=list)  # 来源情景
    importance: float = 0.5              # 重要性（0~1）
    strength: float = 1.0                # 记忆强度（随时间衰减）
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 1

    def decay(self, factor: float = DECAY_BASE):
        """衰减记忆强度。"""
        self.strength *= factor

    def reinforce(self, amount: float = 0.1):
        """强化记忆。"""
        self.strength = min(1.0, self.strength + amount)
        self.last_accessed = time.time()
        self.access_count += 1

    def effective_importance(self) -> float:
        """有效重要性 = 原始重要性 * 记忆强度。"""
        return self.importance * self.strength

    def __str__(self) -> str:
        return (f"[L#{self.id}] {self.topic[:30]} "
                f"imp={self.importance:.2f} str={self.strength:.2f} "
                f"access={self.access_count}")


# ===========================================================================
# 3. 重要性评分引擎
# ===========================================================================

class ImportanceScorer:
    """为记忆条目计算重要性分数。"""

    @staticmethod
    def score_episode(episode: EpisodicMemory,
                      all_episodes: list[EpisodicMemory],
                      current_context: str = "") -> float:
        """综合计算情景记忆的重要性。"""
        now = time.time()

        # --- 时间近因 (recency) ---
        max_age_h = max((e.age_hours() for e in all_episodes), default=1.0)
        recency = 1.0 - (episode.age_hours() / max(max_age_h, 1.0))

        # --- 结果影响 (impact) ---
        impact_map = {
            Outcome.SUCCESS: 1.0,
            Outcome.PARTIAL: 0.6,
            Outcome.FAILURE: 0.3,
            Outcome.UNKNOWN: 0.5,
        }
        impact = impact_map.get(episode.outcome, 0.5)

        # --- 新颖性 (novelty) —— 与现有记忆的语义差异 ---
        overlap_count = sum(
            1 for e in all_episodes
            if e.id != episode.id
            and len(set(episode.context.split()) & set(e.context.split())) > 2
        )
        novelty = 1.0 - min(overlap_count / max(len(all_episodes), 1), 1.0)

        # --- 上下文相关性 (relevance) ---
        if current_context:
            ctx_tokens = set(current_context.lower().split())
            ep_tokens = set(episode.context.lower().split())
            overlap = ctx_tokens & ep_tokens
            relevance = len(overlap) / max(len(ctx_tokens | ep_tokens), 1)
        else:
            relevance = 0.5

        # --- 频率 (frequency) —— 同一情境出现次数 ---
        similar_count = sum(
            1 for e in all_episodes
            if e.id != episode.id
            and len(set(episode.context.split()) & set(e.context.split())) > 1
        )
        frequency = min(similar_count / 5.0, 1.0)  # 最多 5 次算高频

        # --- 加权汇总 ---
        score = (
            IMPORTANCE_WEIGHTS["recency"] * recency
            + IMPORTANCE_WEIGHTS["frequency"] * frequency
            + IMPORTANCE_WEIGHTS["novelty"] * novelty
            + IMPORTANCE_WEIGHTS["impact"] * impact
            + IMPORTANCE_WEIGHTS["relevance"] * relevance
        )

        return round(max(0.0, min(1.0, score)), 4)

    @staticmethod
    def score_longterm(memory: LongTermMemory) -> float:
        """长期记忆的有效重要性。"""
        return memory.effective_importance()


# ===========================================================================
# 4. 企业级记忆系统
# ===========================================================================

class EnterpriseMemorySystem:
    """融合四类记忆的企业级记忆系统。"""

    def __init__(self, agent_name: str = "EnterpriseAgent"):
        self.agent_name = agent_name

        # --- 四层记忆存储 ---
        self.sensory_buffer: list[SensoryRecord] = []
        self.working_memory: list[WorkingMemoryItem] = []
        self.episodic_store: list[EpisodicMemory] = []
        self.longterm_store: list[LongTermMemory] = []

        # --- 内部状态 ---
        self._next_id = [1, 1, 1, 1]  # S, W, E, L 各自 ID
        self._operation_count = 0
        self._last_consolidation_time = time.time()

        # --- 统计指标 ---
        self.stats = {
            "sensory_received": 0,
            "sensory_decayed": 0,
            "working_promoted": 0,
            "episodic_created": 0,
            "episodic_consolidated": 0,
            "longterm_created": 0,
            "longterm_forgotten": 0,
            "retrieval_hits": 0,
            "retrieval_misses": 0,
        }

        # 初始化一些种子长期记忆
        self._seed_longterm_memories()

    # ------------------------------------------------------------------
    # 4a. 感官记忆 (Sensory Memory)
    # ------------------------------------------------------------------

    def sense(self, source: str, raw_content: str,
              attention_score: float = 0.5) -> SensoryRecord:
        """接收原始输入，存入感官缓冲区。"""
        record = SensoryRecord(
            id=self._next_id[0],
            source=source,
            raw_content=raw_content,
            attention_score=attention_score,
        )
        self._next_id[0] += 1
        self.sensory_buffer.append(record)
        self.stats["sensory_received"] += 1

        print(f"  [感官] 收到输入 from {source}: \"{raw_content[:50]}\" "
              f"(注意力={attention_score:.2f})")
        return record

    def process_sensory(self) -> list[SensoryRecord]:
        """处理感官缓冲区：衰减丢弃 + 高注意力提升到工作记忆。"""
        now = time.time()
        remaining = []
        promoted = []

        for record in self.sensory_buffer:
            if record.is_decayed():
                self.stats["sensory_decayed"] += 1
                print(f"  [感官] #{record.id} 已衰减 (年龄={record.age_sec():.1f}s)，丢弃")
                continue

            if record.attention_score >= 0.6:
                promoted.append(record)
                self._promote_to_working(record)
            else:
                remaining.append(record)

        self.sensory_buffer = remaining
        return promoted

    def _promote_to_working(self, record: SensoryRecord):
        """将感官记录提升到工作记忆。"""
        item = WorkingMemoryItem(
            id=self._next_id[1],
            content=record.raw_content,
            source=record.source,
        )
        self._next_id[1] += 1

        # 工作记忆容量检查：超出则丢弃最久未访问的
        if len(self.working_memory) >= WORKING_MEMORY_MAX:
            discarded = min(self.working_memory,
                           key=lambda x: x.last_access)
            self.working_memory.remove(discarded)
            print(f"  [工作] 容量已满，丢弃 #{discarded.id} \"{discarded.content[:30]}\"")

        self.working_memory.append(item)
        self.stats["working_promoted"] += 1
        print(f"  [工作] 提升 #{item.id} \"{item.content[:40]}\" (共 {len(self.working_memory)} 项)")

    # ------------------------------------------------------------------
    # 4b. 工作记忆 (Working Memory)
    # ------------------------------------------------------------------

    def access_working(self, content_prefix: str) -> Optional[WorkingMemoryItem]:
        """按内容前缀查找并触摸工作记忆项。"""
        for item in self.working_memory:
            if item.content.startswith(content_prefix):
                item.touch()
                return item
        return None

    def get_working_context(self) -> str:
        """获取工作记忆中所有内容作为上下文。"""
        return "\n".join(f"- [{w.source}] {w.content}" for w in self.working_memory)

    def flush_working_to_episodic(self, action: str, outcome: Outcome,
                                  reflection: str = "") -> EpisodicMemory:
        """将工作记忆刷新为情景记忆。"""
        context = self.get_working_context()
        episode = EpisodicMemory(
            id=self._next_id[2],
            context=context,
            action=action,
            outcome=outcome,
            reflection=reflection or f"针对 '{context[:40]}' 采取了 '{action}'，结果为 {outcome.value}",
        )
        self._next_id[2] += 1
        self.episodic_store.append(episode)
        self.stats["episodic_created"] += 1

        print(f"  [情景] 创建 #{episode.id}: {outcome.value} | {action[:30]}")
        return episode

    # ------------------------------------------------------------------
    # 4c. 情景记忆 (Episodic Memory)
    # ------------------------------------------------------------------

    def retrieve_episodic(self, query: str, top_k: int = 3) -> list[EpisodicMemory]:
        """检索相似情景记忆（基于关键词重叠 + 重要性加权）。"""
        if not self.episodic_store:
            self.stats["retrieval_misses"] += 1
            return []

        query_tokens = set(query.lower().split())

        scored: list[tuple[EpisodicMemory, float]] = []
        for ep in self.episodic_store:
            ep_tokens = set(ep.context.lower().split())
            overlap = query_tokens & ep_tokens
            sim = len(overlap) / max(len(query_tokens | ep_tokens), 1) if query_tokens else 0
            # 重要性加权
            weighted = sim * 0.6 + ep.importance * 0.4
            scored.append((ep, weighted))

        scored.sort(key=lambda x: x[1], reverse=True)
        top = [ep for ep, s in scored[:top_k] if s > 0.05]

        if top:
            self.stats["retrieval_hits"] += 1
        else:
            self.stats["retrieval_misses"] += 1

        return top

    # ------------------------------------------------------------------
    # 4d. 长期记忆 (Long-term Memory)
    # ------------------------------------------------------------------

    def _seed_longterm_memories(self):
        """初始化种子长期记忆。"""
        seeds = [
            ("系统架构", "本系统采用分层架构，包括感官、工作、情景、长期四层记忆。"),
            ("对话原则", "始终使用中文回答用户问题，保持友好专业的语气。"),
            ("错误处理", "遇到 API 错误应先重试，最多 3 次，使用指数退避。"),
        ]
        for topic, content in seeds:
            ltm = LongTermMemory(
                id=self._next_id[3],
                topic=topic,
                content=content,
                importance=0.85,
                strength=1.0,
            )
            self._next_id[3] += 1
            self.longterm_store.append(ltm)
            self.stats["longterm_created"] += 1

    def consolidate_to_longterm(self):
        """合并管线：将高重要性情景记忆合并到长期记忆。"""
        print("\n" + "-" * 60)
        print("  [合并管线] 开始合并...")
        print("-" * 60)

        for episode in self.episodic_store:
            if episode.consolidated:
                continue

            # 更新重要性
            episode.importance = ImportanceScorer.score_episode(
                episode, self.episodic_store
            )

            if episode.importance < 0.4:
                print(f"  [合并] E#{episode.id} 重要性 {episode.importance:.2f} < 0.4，跳过")
                continue

            # 查找或创建长期记忆
            topic = episode.context[:30]
            existing = None
            for ltm in self.longterm_store:
                if ltm.topic == topic:
                    existing = ltm
                    break

            if existing:
                existing.reinforce(0.15)
                if episode.id not in existing.source_episode_ids:
                    existing.source_episode_ids.append(episode.id)
                print(f"  [合并] 强化 L#{existing.id} \"{existing.topic}\" "
                      f"(强度={existing.strength:.2f})")
            else:
                ltm = LongTermMemory(
                    id=self._next_id[3],
                    topic=topic,
                    content=episode.reflection,
                    source_episode_ids=[episode.id],
                    importance=episode.importance,
                    strength=1.0,
                )
                self._next_id[3] += 1
                self.longterm_store.append(ltm)
                self.stats["longterm_created"] += 1
                print(f"  [合并] 创建 L#{ltm.id} \"{ltm.topic}\" "
                      f"(重要性={ltm.importance:.2f})")

            episode.consolidated = True
            self.stats["episodic_consolidated"] += 1

        self._last_consolidation_time = time.time()
        print("  [合并管线] 合并完成\n")

    # ------------------------------------------------------------------
    # 4e. 遗忘机制
    # ------------------------------------------------------------------

    def apply_forgetting(self):
        """应用遗忘机制：衰减长期记忆强度，遗忘低重要性记忆。"""
        print("\n  [遗忘] 执行遗忘检查...")

        # 衰减所有长期记忆
        for ltm in self.longterm_store:
            ltm.decay(DECAY_BASE)

        # 遗忘低有效重要性的记忆
        before = len(self.longterm_store)
        self.longterm_store = [
            ltm for ltm in self.longterm_store
            if ltm.effective_importance() >= FORGET_IMPORTANCE_THRESHOLD
        ]
        forgotten = before - len(self.longterm_store)
        self.stats["longterm_forgotten"] += forgotten

        if forgotten > 0:
            print(f"  [遗忘] 遗忘了 {forgotten} 条低重要性长期记忆")
        else:
            print(f"  [遗忘] 无记忆被遗忘 (最低有效重要性="
                  f"{min((ltm.effective_importance() for ltm in self.longterm_store), default=0):.2f})")

    # ------------------------------------------------------------------
    # 4f. 统计与监控
    # ------------------------------------------------------------------

    def print_memory_stats(self):
        """打印完整的记忆统计报告。"""
        sep = "=" * 62

        print(f"\n{sep}")
        print(f"  记忆系统统计报告 — {self.agent_name}".center(62))
        print(f"  {time.strftime('%Y-%m-%d %H:%M:%S')}".center(62))
        print(sep)

        # 容量统计
        print(f"\n  [存储容量]")
        print(f"    感官缓冲: {len(self.sensory_buffer)} 条")
        print(f"    工作记忆: {len(self.working_memory)} / {WORKING_MEMORY_MAX} 条")
        print(f"    情景记忆: {len(self.episodic_store)} 条")
        print(f"    长期记忆: {len(self.longterm_store)} 条")

        # 操作统计
        print(f"\n  [操作统计]")
        for key, label in [
            ("sensory_received", "感官输入接收"),
            ("sensory_decayed", "感官衰减丢弃"),
            ("working_promoted", "提升到工作记忆"),
            ("episodic_created", "情景记忆创建"),
            ("episodic_consolidated", "已合并到长期"),
            ("longterm_created", "长期记忆创建"),
            ("longterm_forgotten", "长期记忆遗忘"),
            ("retrieval_hits", "检索命中"),
            ("retrieval_misses", "检索未命中"),
        ]:
            print(f"    {label}: {self.stats[key]}")

        # 检索命中率
        total_retrievals = self.stats["retrieval_hits"] + self.stats["retrieval_misses"]
        hit_rate = (self.stats["retrieval_hits"] / total_retrievals * 100
                    if total_retrievals > 0 else 0)
        print(f"    {f'检索命中率: {hit_rate:.1f}%'}")
        print(f"    操作总数: {self._operation_count}")
        print(f"    上次合并: {time.strftime('%H:%M:%S', time.localtime(self._last_consolidation_time))}")

        # 长期记忆详情
        if self.longterm_store:
            print(f"\n  [长期记忆详情]")
            for ltm in sorted(self.longterm_store,
                            key=lambda x: x.effective_importance(),
                            reverse=True):
                bar_len = int(ltm.effective_importance() * 20)
                bar = "#" * bar_len + "." * (20 - bar_len)
                print(f"    [{bar}] L#{ltm.id} {ltm.topic[:25]:25s} "
                      f"imp={ltm.importance:.2f} str={ltm.strength:.2f} "
                      f"eff={ltm.effective_importance():.2f}")

        # 情景记忆详情
        if self.episodic_store:
            print(f"\n  [情景记忆详情]")
            for ep in sorted(self.episodic_store,
                           key=lambda x: x.importance, reverse=True)[:5]:
                status = "已合并" if ep.consolidated else "待合并"
                print(f"    E#{ep.id:2d} {ep.context[:30]:30s} "
                      f"→ {ep.outcome.value} imp={ep.importance:.2f} [{status}]")

        print(f"\n{sep}\n")

    def step(self):
        """执行一个完整的记忆周期。"""
        self._operation_count += 1

        # 1) 处理感官衰减
        self.process_sensory()

        # 2) 定期合并
        if self._operation_count % CONSOLIDATION_INTERVAL == 0:
            self.consolidate_to_longterm()
            self.apply_forgetting()

        # 3) 定期重新计算情景重要性
        for ep in self.episodic_store:
            ep.importance = ImportanceScorer.score_episode(
                ep, self.episodic_store
            )


# ===========================================================================
# 5. 模拟 LLM 工具
# ===========================================================================

def simulate_llm_think(context: str) -> str:
    """模拟 LLM 根据上下文做出决策。"""
    time.sleep(0.2)
    if "错误" in context or "失败" in context or "超时" in context:
        return "重试并使用指数退避策略"
    if "配置" in context or "设置" in context:
        return "验证配置后再应用"
    if "数据库" in context:
        return "检查连接池并清理空闲连接"
    return "使用默认策略继续执行"


# ===========================================================================
# 6. 演示入口
# ===========================================================================

def demo():
    print("=" * 70)
    print("  企业级记忆系统演示 (Enterprise Memory System)".center(70))
    print("  融合感官 | 工作 | 情景 | 长期 四类记忆".center(70))
    print("=" * 70)

    # 创建记忆系统
    agent = EnterpriseMemorySystem(agent_name="企业智能体")

    # ---- 场景 1: 感官输入 -> 工作记忆 ----
    print("\n" + "-" * 70)
    print("场景 1: 感官输入 -> 注意力筛选 -> 工作记忆")
    print("-" * 70)

    agent.sense("user", "用户报告支付接口 503 超时错误", attention_score=0.85)
    agent.sense("system", "系统日志: CPU 使用率 92%", attention_score=0.60)
    agent.sense("sensor", "环境温度 26°C", attention_score=0.15)  # 低注意力，将被衰减
    agent.sense("user", "订单创建失败，数据库连接池耗尽", attention_score=0.90)
    agent.sense("user", "今天天气不错", attention_score=0.10)  # 低注意力

    agent.step()  # 处理感官衰减 + 提升

    # ---- 场景 2: 工作记忆 -> 决策 -> 情景记忆 ----
    print("\n" + "-" * 70)
    print("场景 2: 基于工作记忆做出决策 -> 创建情景记忆")
    print("-" * 70)

    context = agent.get_working_context()
    action = simulate_llm_think(context)
    print(f"  [决策] 基于工作记忆，决定: {action}")

    # 模拟成功结果
    agent.flush_working_to_episodic(
        action=action,
        outcome=Outcome.SUCCESS,
        reflection="支付接口超时后使用指数退避重试成功，这是处理临时故障的有效策略。"
    )

    agent.step()

    # ---- 场景 3: 更多感官输入与情景 ----
    print("\n" + "-" * 70)
    print("场景 3: 持续学习 — 多个经验的积累")
    print("-" * 70)

    # 第二次经验
    agent.sense("user", "数据库连接池再次耗尽，系统响应变慢", attention_score=0.88)
    agent.step()

    action2 = simulate_llm_think("数据库连接池耗尽")
    print(f"  [决策] 决定: {action2}")
    agent.flush_working_to_episodic(
        action=action2,
        outcome=Outcome.SUCCESS,
        reflection="检查数据库连接池并清理空闲连接，恢复了正常服务。"
    )

    # 第三次经验 - 失败案例
    agent.sense("user", "配置文件更新后服务启动失败", attention_score=0.80)
    agent.step()

    action3 = simulate_llm_think("配置更新失败")
    print(f"  [决策] 决定: {action3}")
    agent.flush_working_to_episodic(
        action=action3,
        outcome=Outcome.FAILURE,
        reflection="直接应用配置导致启动失败，应该先在测试环境验证配置。"
    )

    # 第四次经验 - 部分成功
    agent.sense("user", "缓存失效后页面加载缓慢", attention_score=0.70)
    agent.step()

    action4 = simulate_llm_think("缓存失效")
    print(f"  [决策] 决定: {action4}")
    agent.flush_working_to_episodic(
        action=action4,
        outcome=Outcome.PARTIAL,
        reflection="部分缓解了页面加载问题，但需要更彻底的缓存预热策略。"
    )

    agent.step()

    # ---- 场景 4: 情景检索 ----
    print("\n" + "-" * 70)
    print("场景 4: 情景记忆检索 — 从经验中学习")
    print("-" * 70)

    queries = [
        "数据库连接失败怎么办",
        "支付接口超时了",
        "天气怎么样",
    ]

    for query in queries:
        print(f"\n  [检索] 查询: \"{query}\"")
        results = agent.retrieve_episodic(query, top_k=2)
        if results:
            for ep in results:
                print(f"    → E#{ep.id}: {ep.context[:35]:35s} "
                      f"行动={ep.action[:20]:20s} 结果={ep.outcome.value}")
        else:
            print(f"    → 未找到相关情景记忆")

    # ---- 场景 5: 统计报告 ----
    print("\n" + "-" * 70)
    print("场景 5: 记忆系统统计报告")
    print("-" * 70)

    agent.print_memory_stats()

    # ---- 总结 ----
    print("=" * 70)
    print("  总结".center(70))
    print("=" * 70)
    print("""
  企业级记忆系统包含四个层级：

  1. 感官记忆 (Sensory Memory)
     - 接收原始输入，低注意力内容自动衰减丢弃
     - 高注意力内容提升到工作记忆

  2. 工作记忆 (Working Memory)
     - 有限容量（7±2 项），LRU 淘汰策略
     - 作为当前推理的上下文

  3. 情景记忆 (Episodic Memory)
     - 记录完整经验：情境 + 行动 + 结果 + 反思
     - 基于相似度 + 重要性加权检索

  4. 长期记忆 (Long-term Memory)
     - 经合并管线从情景记忆提取知识
     - 带重要性评分和强度衰减
     - 低于阈值的记忆被遗忘

  关键机制:
    - 重要性评分: 时间近因 + 结果影响 + 新颖性 + 相关性 + 频率
    - 合并管线: 情景 -> 长期，每 N 次操作自动触发
    - 遗忘机制: 记忆强度衰减 + 低重要性清除
    - 统计监控: 完整的使用指标和命中率
    """)
    print("=" * 70)


if __name__ == "__main__":
    demo()
