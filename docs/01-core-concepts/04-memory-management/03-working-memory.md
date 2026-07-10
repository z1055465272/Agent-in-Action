# 方案二：工作记忆（结构化上下文）

## 1. 什么是工作记忆 —— 超越原始消息的结构化上下文

工作记忆（Working Memory）位于感官记忆与长期记忆之间，是 Agent 在当前会话中维持的**结构化上下文**。与原始消息列表不同，工作记忆是有组织、可查询、可更新的中间存储层，专门用于跟踪当前任务的进度、状态、中间结果和决策依据。

| 特性 | 原始消息列表 | 工作记忆（结构化上下文） |
|------|-------------|------------------------|
| 组织形式 | 线性、追加写入 | 结构化（KV / JSON / Schema） |
| 查询能力 | 全文回溯，O(n) | 键值/字段查询，O(1) |
| 更新方式 | 只追加，不可原地修改 | 原地更新、删除、合并 |
| 语义压缩 | 无，消息体积持续增长 | 有，只保留必要状态 |
| 生命周期 | 整个会话 | 当前任务或子任务 |
| 序列化开销 | 每次调用携带全量消息 | 仅携带紧凑的状态对象 |

工作记忆的核心作用是**将"隐含在消息历史中的状态"显式化**。一个没有工作记忆的 Agent 只能通过回读所有历史消息来理解当前状态，这在长会话中会导致上下文窗口膨胀、Token 浪费、注意力分散。工作记忆提供了一个"共享白板"，Agent 自身和外部系统都可以读写它。

## 2. 面向当前任务状态的键值存储

工作记忆本质上是面向当前任务状态的**键值存储**。每一轮交互中，Agent 可以读取工作记忆来快速了解"我在做什么、做到哪一步了、有什么已知信息"，并在本轮结束时更新它。

### 2.1 键值设计原则

| 维度 | 原则 | 示例 |
|------|------|------|
| 键名 | 语义化、命名空间隔离 | `task.current_step`, `data.extracted_entities` |
| 值类型 | 原始类型或可 JSON 序列化的对象 | string, number, array, object |
| 生命周期 | 由命名空间控制自动清理 | `session.*` 会话级, `task.*` 任务级 |
| 可变性 | 只允许当前所有者写入 | 同一 Agent 实例独占写，外部只读 |
| 版本 | 可选的时间戳或版本号 | `_updated_at`, `_version` |

### 2.2 工作记忆 Schema 设计

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `session_id` | string | 是 | 会话唯一标识 |
| `task_id` | string | 是 | 当前任务标识 |
| `task.goal` | string | 是 | 任务目标描述 |
| `task.current_step` | string | 是 | 当前执行步骤名称 |
| `task.steps_total` | integer | 是 | 总步骤数 |
| `task.steps_completed` | array[string] | 否 | 已完成步骤列表 |
| `task.context` | object | 否 | 任务级上下文数据（自由格式） |
| `data.intermediate_results` | object | 否 | 中间结果缓存 |
| `data.extracted_entities` | array[object] | 否 | 提取的实体列表 |
| `decisions.history` | array[object] | 否 | 关键决策记录 |
| `decisions.pending` | array[object] | 否 | 待确认的决策 |
| `errors.retry_count` | integer | 否 | 当前重试次数 |
| `errors.last_error` | string | 否 | 最近一次错误信息 |
| `meta.created_at` | string (ISO 8601) | 是 | 创建时间 |
| `meta.updated_at` | string (ISO 8601) | 是 | 最后更新时间 |
| `meta.version` | integer | 是 | 乐观锁版本号 |

### 2.3 命名空间约定

```
session.*          → 会话级，整个会话期间有效
task.*             → 任务级，当前任务开始到结束
data.*             → 数据级，中间结果和缓存
decisions.*        → 决策级，记录关键决策点
errors.*           → 错误级，错误恢复相关
meta.*             → 元数据，时间戳、版本等
```

## 3. 实现：维护一个工作记忆对象

### 3.1 核心接口设计

一个工作记忆管理器应暴露以下操作：

```
class WorkingMemory:
    get(key: str) → Any | None
    set(key: str, value: Any) → void
    delete(key: str) → void
    has(key: str) → bool
    keys(prefix: str) → list[str]
    clear(prefix: str) → void
    snapshot() → dict          # 导出当前完整状态
    restore(state: dict) → void  # 从快照恢复
    to_context_string() → str  # 格式化为 LLM 可读的上下文
```

### 3.2 更新策略

| 时机 | 操作 | 说明 |
|------|------|------|
| 任务开始 | `set("task.current_step", "init")` | 初始化工作记忆 |
| 每一步完成 | `set("task.current_step", step_name)` + `data.*` 更新 | 推进进度 |
| 遇到错误 | `set("errors.last_error", msg)` + `incr("errors.retry_count")` | 记录错误 |
| 关键决策 | `decisions.history.append(...)` | 记录决策 |
| 任务完成 | `clear("task.*")` + `clear("data.*")` | 清理任务级数据 |

### 3.3 序列化到 LLM 上下文

工作记忆在每次 LLM 调用前应被格式化为紧凑的文本块，注入到 system prompt 或消息上下文中。示例格式：

```
[Working Memory]
session_id: sess_abc123
task_id: task_456
goal: 从用户提供的简历中提取技能列表并匹配岗位要求
current_step: extract_skills
progress: 2/4 steps completed
  - [done] parse_resume
  - [done] extract_skills
  - [pending] match_requirements
  - [pending] generate_report
last_error: none
retry_count: 0
```

### 3.4 过期与压缩

工作记忆不应无限增长。以下策略用于控制其大小：

1. **命名空间级 TTL**：`data.intermediate_results` 中的临时结果在步骤完成后自动清除
2. **决策摘要**：当 `decisions.history` 超过 N 条时，合并为摘要
3. **快照归档**：长时间运行的任务定期将完整工作记忆归档到长期记忆，然后重置
4. **惰性清理**：仅在上下文窗口接近阈值时触发压缩

## 4. 代码参考

以下是一个 Python 实现示例：

```python
import json
import time
import uuid
from typing import Any, Optional


class WorkingMemory:
    """工作记忆管理器 —— 结构化上下文状态存储。"""

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or uuid.uuid4().hex[:12]
        self._store: dict[str, Any] = {
            "session_id": self.session_id,
            "meta": {
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "version": 1,
            },
        }

    def get(self, key: str) -> Any:
        """通过点分隔路径读取值。"""
        parts = key.split(".")
        value = self._store
        for part in parts:
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                return None
        return value

    def set(self, key: str, value: Any) -> None:
        """通过点分隔路径设置值。"""
        parts = key.split(".")
        target = self._store
        for part in parts[:-1]:
            if part not in target or not isinstance(target[part], dict):
                target[part] = {}
            target = target[part]
        target[parts[-1]] = value
        self._bump_version()

    def delete(self, key: str) -> None:
        """删除指定键。"""
        parts = key.split(".")
        target = self._store
        for part in parts[:-1]:
            if isinstance(target, dict) and part in target:
                target = target[part]
            else:
                return
        if isinstance(target, dict) and parts[-1] in target:
            del target[parts[-1]]
            self._bump_version()

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def keys(self, prefix: str = "") -> list[str]:
        """返回匹配前缀的所有扁平键路径。"""
        result = []

        def _walk(sub: dict, path: str):
            for k, v in sub.items():
                full = f"{path}.{k}" if path else k
                if isinstance(v, dict):
                    _walk(v, full)
                else:
                    result.append(full)

        _walk(self._store, "")
        if prefix:
            return [k for k in result if k.startswith(prefix)]
        return result

    def clear(self, prefix: str) -> None:
        """清除指定命名空间下的所有键。"""
        parts = prefix.split(".")
        target = self._store
        for part in parts[:-1]:
            if isinstance(target, dict) and part in target:
                target = target[part]
            else:
                return
        if isinstance(target, dict) and parts[-1] in target:
            target[parts[-1]] = {}
            self._bump_version()

    def snapshot(self) -> dict:
        """导出完整工作记忆快照。"""
        return json.loads(json.dumps(self._store))

    def restore(self, state: dict) -> None:
        """从快照恢复工作记忆。"""
        self._store = json.loads(json.dumps(state))
        self._bump_version()

    def to_context_string(self) -> str:
        """格式化为 LLM 友好的上下文文本。"""
        task = self._store.get("task", {})
        decisions = self._store.get("decisions", {})
        errors = self._store.get("errors", {})

        lines = ["[Working Memory]", f"session_id: {self.session_id}"]
        if task.get("goal"):
            lines.append(f"goal: {task['goal']}")
        if task.get("current_step"):
            lines.append(f"current_step: {task['current_step']}")
        if task.get("steps_completed"):
            lines.append(f"steps_completed: {len(task['steps_completed'])}")
        if task.get("steps_total"):
            done = len(task.get("steps_completed", []))
            lines.append(f"progress: {done}/{task['steps_total']} steps completed")

        lines.append(f"last_error: {errors.get('last_error', 'none')}")
        lines.append(f"retry_count: {errors.get('retry_count', 0)}")

        if decisions.get("pending"):
            lines.append(f"pending_decisions: {len(decisions['pending'])}")

        return "\n".join(lines)

    def _bump_version(self) -> None:
        self._store.setdefault("meta", {})
        self._store["meta"]["updated_at"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        )
        self._store["meta"]["version"] += 1
```

### 与 LLM 调用集成

```python
class Agent:
    def __init__(self):
        self.memory = WorkingMemory()

    def run(self, goal: str):
        self.memory.set("task.goal", goal)
        self.memory.set("task.current_step", "planning")
        self.memory.set("task.steps_total", 3)
        self.memory.set("task.steps_completed", [])

        steps = ["planning", "execution", "verification"]
        for step in steps:
            self.memory.set("task.current_step", step)
            context = self.memory.to_context_string()
            prompt = f"{context}\n\nUser: {self._user_input()}"
            response = self._call_llm(prompt)
            self.memory.set("data.intermediate_results", response)
            completed = self.memory.get("task.steps_completed") or []
            completed.append(step)
            self.memory.set("task.steps_completed", completed)

        self.memory.clear("task.*")
        self.memory.clear("data.*")
```

## 5. 与感官记忆的对比

| 维度 | 感官记忆（Sensory Memory） | 工作记忆（Working Memory） |
|------|---------------------------|---------------------------|
| 数据来源 | 外部感知（用户输入、环境信号） | 感官记忆 + 长期记忆检索结果 |
| 数据结构 | 原始、未处理的消息 | 结构化、语义化状态 |
| 容量 | 受 Token 限制（上下文窗口） | 受 Schema 限制（有选择地保留） |
| 持久性 | 当前交互周期 | 当前任务周期 |
| 更新频率 | 每次用户输入后追加 | 每次 LLM 输出后更新 |
| 查询方式 | 线性回溯 | 键值查找 |
| 核心价值 | 保留完整交互历史 | 保持任务状态的一致性 |

感官记忆是"原材料仓库"，工作记忆是"工作台"。前者存储所有看到的原始信息，后者只保留当前任务需要处理的关键状态。

## 6. 使用场景

### 6.1 多步骤任务编排

Agent 需要执行一个包含多个步骤的复杂任务（如数据爬取 → 清洗 → 分析 → 生成报告）。工作记忆追踪当前步骤、中间结果和错误状态，确保即使某一步失败也能从断点恢复。

### 6.2 人机协作决策

当 Agent 需要等待用户确认才能继续时，工作记忆保存"待确认的决策"列表。用户回复后，Agent 直接从工作记忆中读取上下文，无需重新解析全部历史。

### 6.3 长时间运行的背景任务

Agent 在后台执行长时间任务（如批量数据处理），工作记忆定期更新进度。当用户中途询问"进行到哪了"时，Agent 直接从工作记忆返回状态，而非重新扫描所有日志。

### 6.4 多 Agent 协作

多个 Agent 共享同一个工作记忆存储（通过分布式 KV 存储），实现状态同步。Agent A 写入 `data.extracted_entities`，Agent B 直接读取使用，无需消息传递。

### 6.5 容错与重试

当 LLM 调用失败或返回异常结果时，工作记忆中的 `errors.retry_count` 和 `errors.last_error` 指导重试策略。达到最大重试次数后，将错误状态写入 `decisions.pending`，请求人工介入。

### 6.6 上下文窗口优化

在长会话中，工作记忆作为"上下文摘要"注入每次 LLM 调用，而原始感官记忆可以被裁剪或归档到长期记忆。这显著降低了 Token 消耗，同时保留了关键状态。

---

工作记忆是 Agent 记忆体系中的"交通枢纽"——它连接感官记忆（当前输入）、长期记忆（历史知识）和行动计划（下一步做什么）。设计良好的工作记忆能够将 Agent 从"逐条回看消息"的低效模式中解放出来，实现真正的"状态感知"智能。
