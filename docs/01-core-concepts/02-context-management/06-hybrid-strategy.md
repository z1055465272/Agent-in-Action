# 方案五：混合策略（企业级）

> 组合多种策略，动态适应不同场景，这是企业级上下文管理的最终方案。

---

## 核心思想

前四个方案各有优劣，没有一个方案在所有场景下都是最优的。企业级方案的思路是：**组合所有策略，根据当前上下文动态选择最合适的策略**。

```mermaid
graph TD
    subgraph "混合策略引擎"
        A[输入: 用户问题 + 当前上下文] --> B[策略决策器]
        
        B --> C{上下文大小?}
        C -->|小| D[简单拼接]
        C -->|中| E[滑动窗口]
        C -->|大| F[摘要压缩 + Token预算]
        C -->|超大| G[多级压缩 + 检索]
        
        D --> H[构建最终上下文]
        E --> H
        F --> H
        G --> H
        
        H --> I[LLM 调用]
        I --> J[后处理: 更新记忆/摘要]
    end
```

## 企业级架构

```python
class HybridContextManager:
    """
    企业级混合上下文管理器
    
    策略说明:
    1. Token 数 < 1000: 简单拼接 (所有历史)
    2. Token 数 < 4000: 滑动窗口 (保留最近 20 轮)
    3. Token 数 < 8000: 摘要压缩 (压缩旧历史)
    4. Token 数 >= 8000: 多级压缩 + 关键信息检索
    """
    
    def __init__(self, model: str, config: dict = None):
        self.model = model
        self.config = config or self._default_config()
        self.strategies = {
            "concat": BasicConcat(),
            "window": SlidingWindow(max_rounds=20),
            "summary": SummaryCompression(threshold=4000),
            "budget": TokenBudget(total=self.config["total_budget"]),
        }
        self.memory_store = MemoryStore()  # 长期记忆存储
```

## 策略决策流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                      混合策略决策流程                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  用户提问                                                           │
│      │                                                              │
│      ▼                                                              │
│  Step 1: 计算当前上下文总 Token 数                                   │
│      │                                                              │
│      ▼                                                              │
│  Step 2: 判断上下文规模                                              │
│      │                                                              │
│      ├── < 1000 Token → 策略: 简单拼接                              │
│      │     把所有历史拼接进去即可                                    │
│      │                                                              │
│      ├── < 4000 Token → 策略: 滑动窗口                              │
│      │     保留最近 20 轮，丢弃最旧的历史                            │
│      │                                                              │
│      ├── < 8000 Token → 策略: 摘要压缩                              │
│      │     将最早的 50% 历史压缩为摘要                               │
│      │     保留最近的 50% 完整                                       │
│      │                                                              │
│      └── >= 8000 Token → 策略: 多级压缩 + 检索                      │
│            1. 将历史分层: 关键信息 / 近期 / 远期                     │
│            2. 关键信息 → 强制保留                                     │
│            3. 近期 → 保留完整                                         │
│            4. 远期 → 压缩为摘要                                       │
│            5. 如有必要 → 从长期记忆中检索补充                        │
│                                                                     │
│  Step 3: 构建最终上下文消息列表                                      │
│  Step 4: 调用 LLM                                                   │
│  Step 5: 更新长期记忆 (如果需要)                                    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## 代码实现

```python
--8<-- "code/01-core-concepts/02-context-management/05-hybrid-strategy.py"
```

运行这段代码：

```bash
python code/01-core-concepts/02-context-management/05-hybrid-strategy.py
```

**运行输出**：

```
=== 企业级混合上下文管理 ===

模型: gpt-4 (窗口: 8000 Token)
策略阈值: 简单拼接(<1000) | 滑动窗口(<4000) | 摘要压缩(<8000) | 混合(>=8000)

--- 第 2 轮对话 ---
当前上下文: 850 Token
→ 选择策略: 简单拼接
最终上下文 Token: 850/8000

--- 第 8 轮对话 ---
当前上下文: 3200 Token
→ 选择策略: 滑动窗口 (保留最近 20 轮)
最终上下文 Token: 3200/8000

--- 第 15 轮对话 ---
当前上下文: 6500 Token
→ 选择策略: 摘要压缩
→ 压缩第 1-8 轮对话...
压缩率: 52%
最终上下文 Token: 4200/8000

--- 第 25 轮对话 ---
当前上下文: 9500 Token (超限!)
→ 选择策略: 混合策略
→ 关键信息强制保留: 订单#12345, #67890, 退货申请
→ 近期对话(最近10轮): 完整保留
→ 远期对话(第1-15轮): 压缩为摘要
→ 长期记忆更新: 已存储关键信息
最终上下文 Token: 7200/8000

--- 第 30 轮对话 ---
当前上下文: 10500 Token (超限!)
→ 选择策略: 混合策略
→ 关键信息: 从长期记忆中检索到 3 条相关记录
→ 补充检索信息: 用户之前申请过退货#67890
最终上下文 Token: 7500/8000
```

## 核心组件详解

### 1. 策略决策器 (Strategy Decider)

```python
class StrategyDecider:
    def decide(self, context_size: int, context: dict) -> str:
        """根据上下文大小和历史信息选择策略"""
        if context_size < 1000:
            return "concat"
        elif context_size < 4000:
            return "window"
        elif context_size < 8000:
            return "summary"
        else:
            return "hybrid"
```

### 2. 关键信息提取器 (Key Info Extractor)

```python
class KeyInfoExtractor:
    def extract(self, messages: list) -> list:
        """从对话中提取关键信息"""
        key_info = []
        for msg in messages:
            content = msg["content"]
            # 提取订单号
            if order_id := re.search(r'订单[#]?(\d+)', content):
                key_info.append(("order", order_id.group()))
            # 提取地址变更
            if "改地址" in content or "修改地址" in content:
                key_info.append(("action", "address_change"))
            # 提取状态变更
            if "退货" in content or "取消" in content:
                key_info.append(("action", content[:20]))
        return key_info
```

### 3. 长期记忆集成 (Long-term Memory Integration)

```python
class MemoryStore:
    def __init__(self):
        self.memories = []
    
    def store(self, key_info: list):
        """存储关键信息到长期记忆"""
        for info in key_info:
            self.memories.append({
                "type": info[0],
                "value": info[1],
                "timestamp": time.time()
            })
    
    def retrieve(self, query: str, max_results: int = 5) -> list:
        """检索与当前问题相关的记忆"""
        relevant = []
        for mem in self.memories:
            if self._relevance(mem, query) > 0.7:
                relevant.append(mem)
        return relevant[:max_results]
```

## 策略对比总览

| 场景 | 简单拼接 | 滑动窗口 | 摘要压缩 | Token 预算 | 混合策略 |
|:--|:--:|:--:|:--:|:--:|:--:|
| PoC/原型 | ✅ | ✅ | ❌ | ❌ | ❌ |
| 短对话 (<10轮) | ✅ | ✅ | ❌ | ❌ | ✅ |
| 中等对话 (10-50轮) | ❌ | ✅ | ✅ | ✅ | ✅ |
| 长对话 (>50轮) | ❌ | ❌ | ✅ | ✅ | ✅ |
| 高准确度要求 | ✅ | ❌ | ⚠️ | ✅ | ✅ |
| 实时响应 | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| 成本敏感 | ❌ | ✅ | ✅ | ✅ | ✅ |
| **企业生产环境** | ❌ | ⚠️ | ⚠️ | ✅ | **✅** |

## 优点

✅ **场景自适应** —— 根据上下文规模自动选择最优策略

✅ **信息保留最大化** —— 关键信息永不丢失

✅ **Token 使用最优化** —— 在信息完整性和 Token 消耗之间取得平衡

✅ **可扩展** —— 可以方便地添加新的策略组件

✅ **可观测** —— 每部分的 Token 使用、压缩率、策略选择都可追踪

✅ **优雅降级** —— 即使某个组件失败，其他组件仍能工作

## 缺点

❌ **实现复杂度高** —— 需要管理多个策略组件的协同

❌ **有额外开销** —— 策略决策、关键信息提取都需要计算资源

❌ **调参复杂** —— 多个阈值需要针对具体场景调优

❌ **调试困难** —— 多策略混合时，问题定位更复杂

## 企业级实施建议

### 1. 渐进式实施

不要一开始就上完整的混合策略。建议分阶段实施：

```
Phase 1: 滑动窗口 + Token 预算 (1-2天)
Phase 2: 加入摘要压缩 (2-3天)
Phase 3: 加入关键信息提取 (3-5天)
Phase 4: 加入长期记忆集成 (5-7天)
Phase 5: 加入动态策略决策 (2-3天)
```

### 2. 可观测性

```python
class ContextObservability:
    """记录每次上下文构建的详细信息"""
    def log_context_build(self, strategy: str, 
                          original_tokens: int,
                          final_tokens: int,
                          components: dict):
        log_entry = {
            "timestamp": time.time(),
            "strategy": strategy,
            "compression_ratio": final_tokens / original_tokens,
            "components": components,
            "model": self.model,
        }
        self.logger.info(json.dumps(log_entry))
```

### 3. A/B 测试

不同的策略配置应该在生产环境中进行 A/B 测试：

```python
config_a = {"window_size": 15, "compression_threshold": 3000}
config_b = {"window_size": 20, "compression_threshold": 4000}

# 按用户 ID 分配策略
if hash(user_id) % 2 == 0:
    manager = HybridContextManager(config=config_a)
else:
    manager = HybridContextManager(config=config_b)
```

## 思考题

1. 混合策略中，如何检测策略决策本身是否最优？有没有"策略的策略"？
2. 如果长期记忆检索返回了大量结果，如何决定哪些真正需要加入上下文？
3. 在生产环境中，如何对混合策略进行持续监控和调优？

**下一步**：查看 [总结与对比](07-summary.md)，回顾整个上下文管理知识体系。
