# 动态工具选择

> 不是所有工具都需要每次都出现，让 Agent 智能选择最合适的工具。

---

## 为什么需要动态选择？

当工具数量增多时，把所有工具定义都传给 LLM 会带来问题：

```mermaid
graph TB
    subgraph "把所有工具都传过去"
        A[50 个工具定义] --> B[大量 Token 消耗]
        A --> C[LLM 选择困难]
        A --> D[无关工具干扰]
        B --> E[成本高]
        C --> F[选错工具]
        D --> G[产生幻觉]
    end

    subgraph "动态选择工具"
        H[只传最相关的 5-10 个] --> I[Token 消耗低]
        H --> J[LLM 选择准确]
        H --> K[减少干扰]
        I --> L[成本低]
        J --> M[结果准确]
    end
```

## 动态选择策略

### 1. 基于关键词匹配

最简单的策略 —— 根据用户输入中的关键词匹配工具：

```python
class KeywordToolSelector:
    """基于关键词的工具选择器"""

    def __init__(self, registry):
        self.registry = registry
        # 工具关键词映射
        self.keywords = {
            "search_order": ["订单", "order", "物流", "快递", "发货"],
            "get_weather": ["天气", "温度", "下雨", "晴", "weather"],
            "send_email": ["邮件", "email", "发送", "通知"],
            "calculate": ["计算", "算", "加", "减", "乘", "除"],
            "get_stock": ["股票", "股价", "stock", "行情"],
        }

    def select(self, user_input: str, max_tools: int = 5) -> list[str]:
        """根据关键词选择工具"""
        scores = {}
        for tool_name, tool_keywords in self.keywords.items():
            score = sum(1 for kw in tool_keywords if kw in user_input)
            if score > 0:
                scores[tool_name] = score

        # 按分数排序，返回 top N
        sorted_tools = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [name for name, _ in sorted_tools[:max_tools]]
```

### 2. 基于语义相似度

使用 embedding 计算用户输入和工具描述的相似度：

```python
class SemanticToolSelector:
    """基于语义相似度的工具选择器"""

    def __init__(self, registry, embedding_model=None):
        self.registry = registry
        self.embedding_model = embedding_model or self._default_embedder
        self.tool_embeddings = {}  # 工具描述 → 向量

    def _build_index(self):
        """为所有工具建立 embedding 索引"""
        for tool in self.registry.list_tools():
            text = f"{tool.name}: {tool.description}"
            self.tool_embeddings[tool.name] = self.embedding_model(text)

    def select(self, user_input: str, max_tools: int = 5) -> list[str]:
        """根据语义相似度选择工具"""
        query_embedding = self.embedding_model(user_input)

        # 计算余弦相似度
        similarities = []
        for tool_name, tool_embedding in self.tool_embeddings.items():
            sim = cosine_similarity(query_embedding, tool_embedding)
            similarities.append((sim, tool_name))

        # 按相似度排序
        similarities.sort(reverse=True)
        return [name for _, name in similarities[:max_tools]]
```

### 3. 基于历史使用

根据历史数据预测用户可能需要哪些工具：

```python
class HistoryBasedSelector:
    """基于历史使用的工具选择器"""

    def __init__(self):
        # 工具共现矩阵: tool_A 被调用后 tool_B 被调用的次数
        self.co_occurrence: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.last_tools: list[str] = []

    def record_call(self, tool_name: str):
        """记录工具调用"""
        for last_tool in self.last_tools:
            self.co_occurrence[last_tool][tool_name] += 1
        self.last_tools = [tool_name]

    def predict_next(self, top_n: int = 3) -> list[str]:
        """预测下一个可能用到的工具"""
        if not self.last_tools:
            return []

        # 聚合所有最近工具的共现信息
        scores = defaultdict(int)
        for tool in self.last_tools:
            for next_tool, count in self.co_occurrence[tool].items():
                scores[next_tool] += count

        sorted_tools = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [name for name, _ in sorted_tools[:top_n]]
```

### 4. 混合策略

综合多种策略进行选择：

```python
class HybridToolSelector:
    """
    混合工具选择器

    结合多种策略:
    - 关键词匹配（快速过滤）
    - 语义相似度（精确匹配）
    - 历史使用（预测）
    - 规则配置（人工指定）
    """

    def __init__(self, registry):
        self.registry = registry
        self.keyword_selector = KeywordToolSelector(registry)
        self.history_selector = HistoryBasedSelector()
        self.required_tools = set()  # 必须包含的工具

    def select(self, user_input: str, context: dict = None) -> list[str]:
        """综合选择工具"""
        candidates = set()

        # 1. 必须包含的工具
        candidates.update(self.required_tools)

        # 2. 关键词匹配
        keyword_matches = self.keyword_selector.select(user_input, max_tools=8)
        candidates.update(keyword_matches)

        # 3. 场景预设
        if context and "scene" in context:
            scene_tools = self._get_scene_tools(context["scene"])
            candidates.update(scene_tools)

        # 4. 历史预测
        predicted = self.history_selector.predict_next(top_n=3)
        candidates.update(predicted)

        # 5. 限制数量，按优先级排序
        all_tools = self.registry.list_tools()
        prioritized = []
        for tool in all_tools:
            if tool.name in candidates:
                priority = self._calculate_priority(tool.name, user_input)
                prioritized.append((priority, tool))

        prioritized.sort(reverse=True)
        return [tool.name for _, tool in prioritized[:10]]

    def _get_scene_tools(self, scene: str) -> list[str]:
        """获取场景预设的工具"""
        scenes = {
            "customer_service": ["search_order", "get_tracking", "send_email"],
            "data_analysis": ["query_database", "calculate", "visualize"],
            "coding": ["run_code", "search_docs", "git_operation"],
        }
        return scenes.get(scene, [])

    def _calculate_priority(self, tool_name: str, user_input: str) -> float:
        """计算工具优先级"""
        score = 0
        # 关键词匹配加分
        keywords = self.keyword_selector.keywords.get(tool_name, [])
        for kw in keywords:
            if kw in user_input:
                score += 1
        # 历史使用加分
        if tool_name in self.history_selector.last_tools:
            score += 0.5
        return score
```

## 工具数量与 Token 消耗

```python
def estimate_tool_token_cost(num_tools: int, avg_tool_schema_size: int = 200) -> int:
    """估算工具定义的 Token 消耗"""
    return num_tools * avg_tool_schema_size

# 假设每个工具 Schema 约 200 Token
# 50 个工具 = 10,000 Token = GPT-4 $0.30
# 10 个工具 = 2,000 Token = GPT-4 $0.06
# 节省: 80% 的 Token 成本
```

## 动态选择的挑战

```mermaid
flowchart TD
    A[动态工具选择] --> B{挑战}
    B --> C[冷启动问题]
    B --> D[选择错误]
    B --> E[延迟增加]
    B --> F[工具覆盖不全]

    C --> C1[新工具没有历史数据]
    D --> D1[选错了工具]
    D --> D2[LLM 用错了工具]
    E --> E1[embedding 计算耗时]
    F --> F1[用户需要但没被选到]
```

应对策略：
- **冷启动**：新工具上线后，强制在部分请求中包含
- **选择错误**：LLM 可以拒绝使用选中的工具，要求重新选择
- **延迟**：embedding 预计算 + 缓存
- **覆盖不全**：保留 1-2 个"兜底"工具始终包含

## 代码示例

```bash
# 动态工具选择在 enterprise-tool-system.py 中演示
python code/01-core-concepts/03-tool-calling/05-enterprise-tool-system.py
```

## 小结

- 工具数量增多后，必须动态选择而非全部传递
- 动态选择策略：关键词、语义、历史、场景预设
- 混合策略综合多种方法效果最好
- 动态选择可以节省 80% 的 Token 成本
- 需要处理冷启动、选择错误等挑战
- 保留兜底工具，防止关键工具被漏选

**下一步**：查看 [总结与对比](08-summary.md)，回顾整个工具调用知识体系。
