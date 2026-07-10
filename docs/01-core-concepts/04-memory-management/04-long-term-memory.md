# 方案三: 长期记忆 (向量数据库)

## 1. 什么是长期记忆

**长期记忆** 是 Agent 超越单次会话边界、在多次交互之间持久化存储并检索信息的能力。短期记忆（对话窗口、缓存）在会话结束后即丢失，而长期记忆使 Agent 能够：

- 跨天、跨周记住用户偏好和历史事实
- 在后续会话中引用之前讨论过的内容
- 积累知识库，形成持续学习的能力
- 支持多会话任务（如长期项目跟进、渐进式调研）

从认知科学的角度类比：短期记忆 ≈ 工作台面，长期记忆 ≈ 图书馆。Agent 每次对话开始时从图书馆取出相关书籍，结束时将新的见闻归档回去。

---

## 2. 向量数据库核心概念

### 2.1 嵌入 (Embedding)

嵌入是将文本、图像等非结构化数据转换为固定长度的**浮点数向量**的过程。这个向量在高维空间中编码了语义信息：

```
"我喜欢喝冰美式咖啡"  →  [0.132, -0.045, 0.892, ..., 0.301]  (1536维)
"今天天气真热"        →  [0.901, -0.223, 0.104, ..., -0.512] (1536维)
"我早上通常会点一杯冰咖啡" →  [0.145, -0.038, 0.877, ..., 0.298] (1536维)
```

**关键性质**：语义相近的文本，其嵌入向量在空间中也彼此接近。上例中咖啡相关的两句向量距离更近，而与天气句子距离更远。

常用的嵌入模型：

| 模型 | 维度 | 适用场景 |
|------|------|----------|
| `text-embedding-3-small` (OpenAI) | 1536 | 通用，性价比高 |
| `text-embedding-3-large` (OpenAI) | 3072 | 高精度场景 |
| `BGE-large-zh` (BAAI) | 1024 | 中文优化 |
| `text2vec-large-chinese` | 768 | 中文通用 |

### 2.2 相似度搜索 (Similarity Search)

相似度搜索的核心是计算查询向量与库中所有向量之间的距离，返回最接近的 `top_k` 条记录。

**常用距离度量**：

```
余弦相似度 (Cosine Similarity):
    sim(A, B) = (A · B) / (||A|| × ||B||)
    范围 [-1, 1]，越大越相似。最常用。

欧几里得距离 (L2 Distance):
    dist(A, B) = sqrt(Σ(Ai - Bi)²)
    范围 [0, +∞)，越小越相似。

点积 (Dot Product):
    sim(A, B) = Σ(Ai × Bi)
    范围 (-∞, +∞)，越大越相似（向量需归一化）。
```

**搜索流程**：

```
用户查询 "冰咖啡推荐"
    │
    ▼
嵌入模型 → 查询向量 [0.201, -0.112, ...]
    │
    ▼
向量数据库 ANN 索引 (如 HNSW)
    │
    ▼
返回 top_k 结果:
  1. "冰美式咖啡做法"    sim: 0.92
  2. "夏日冷饮推荐"      sim: 0.78
  3. "咖啡豆选购指南"    sim: 0.65
```

近似最近邻搜索 (ANN) 大幅提升了检索速度，常用算法包括 HNSW (Hierarchical Navigable Small World)、IVF (Inverted File Index) 等。

### 2.3 主流向量数据库对比

| 数据库 | 部署方式 | 是否支持过滤 | 持久化 | 中文社区 |
|--------|----------|-------------|--------|----------|
| **ChromaDB** | 嵌入式/客户端 | 是 (metadata 过滤) | 磁盘/内存 | 活跃 |
| **FAISS** (Meta) | 库 (非数据库) | 有限 | 磁盘序列化 | 广泛 |
| **Milvus** | 服务端 | 是 (标量+向量混合) | 分布式 | 中文支持好 |
| **Qdrant** | 服务端/嵌入式 | 是 (payload 过滤) | 磁盘 | 一般 |
| **Pinecone** | 云托管 | 是 | 托管 | 一般 |

本文以 **ChromaDB** 为例，因其轻量、嵌入简单、支持 metadata 过滤，适合 Agent 场景。

---

## 3. 实现架构

下面用 Mermaid 图展示长期记忆在 Agent 系统中的整体架构。

```mermaid
graph TB
    subgraph "会话层 Session Layer"
        USER["用户输入"]
        AGENT["Agent 主循环"]
        STM["短期记忆<br/>(对话窗口 / 缓存)"]
    end

    subgraph "长期记忆层 Long-Term Memory Layer"
        direction TB
        EMB["嵌入模型<br/>(Embedding Model)"]
        VDB["向量数据库<br/>(ChromaDB / FAISS)"]
        INDEX["索引结构<br/>(HNSW / IVF)"]

        subgraph "存储策略 Storage"
            TSTRAT["时间分片存储"]
            TOPSTRAT["主题分桶存储"]
            ENTSTRAT["实体关联存储"]
        end

        subgraph "检索策略 Retrieval"
            SEM["语义检索<br/>(Cosine Similarity)"]
            REC["时效性加权<br/>(Time Decay)"]
            FILT["Metadata 过滤<br/>(主题/实体/标签)"]
            RERANK["重排序<br/>(MMR / Cross-encoder)"]
        end
    end

    subgraph "记忆管理流程"
        WRITE["写入记忆<br/>→ 生成嵌入 → 存储"]
        READ["读取记忆<br/>→ 查询嵌入 → 检索"]
        MERGE["记忆融合<br/>→ 去重 → 合并 → 更新"]
        EVICT["记忆淘汰<br/>→ LRU → TTL → 容量限制"]
    end

    USER --> AGENT
    AGENT --> STM
    STM --> WRITE
    WRITE --> EMB
    EMB --> VDB
    VDB --> TSTRAT
    VDB --> TOPSTRAT
    VDB --> ENTSTRAT

    AGENT --> READ
    READ --> EMB
    EMB --> SEM
    SEM --> REC
    REC --> FILT
    FILT --> RERANK
    RERANK --> AGENT

    VDB --> MERGE
    VDB --> EVICT
```

**流程说明**：

1. **写入路径**：Agent 决定某段信息值得长期保存 → 调用嵌入模型生成向量 → 存入向量数据库，同时附带 metadata（时间戳、主题标签、实体列表等）。
2. **读取路径**：Agent 需要回忆相关信息 → 将当前上下文转为查询向量 → 执行相似度搜索 → 经时效加权和 metadata 过滤 → 返回最相关的 `top_k` 条记忆 → Agent 将其注入 prompt。
3. **后台维护**：定期去重合并相似记忆、淘汰过期或低价值记忆。

---

## 4. 存储策略

### 4.1 按时间分片存储 (By Time)

将记忆按时间窗口组织，便于按时间范围检索和淘汰。

```python
import chromadb
from chromadb.utils import embedding_functions
import datetime
import uuid

# 初始化 ChromaDB 客户端
client = chromadb.PersistentClient(path="./agent_memory_db")

# 使用 OpenAI 嵌入（也可替换为本地模型）
emb_fn = embedding_functions.OpenAIEmbeddingFunction(
    api_key="sk-xxx",
    model_name="text-embedding-3-small"
)

# 按月份创建集合
def get_time_collection():
    """获取当前月份对应的集合"""
    now = datetime.datetime.now()
    collection_name = f"memory_{now.year}_{now.month:02d}"
    
    try:
        return client.get_collection(
            name=collection_name,
            embedding_function=emb_fn
        )
    except ValueError:
        return client.create_collection(
            name=collection_name,
            embedding_function=emb_fn,
            metadata={"type": "time_shard", "created": now.isoformat()}
        )

def store_memory(content: str, metadata: dict = None):
    """存储一条带时间戳的记忆"""
    collection = get_time_collection()
    mem_id = str(uuid.uuid4())
    
    default_meta = {
        "timestamp": datetime.datetime.now().isoformat(),
        "date": datetime.datetime.now().strftime("%Y-%m-%d"),
    }
    if metadata:
        default_meta.update(metadata)
    
    collection.add(
        documents=[content],
        metadatas=[default_meta],
        ids=[mem_id]
    )
    return mem_id
```

**适用场景**：日记式记忆、日常对话记录、日志分析。

### 4.2 按主题分桶存储 (By Topic)

使用分类器或 LLM 自动判断记忆主题，存入对应桶中。

```python
import chromadb
from chromadb.utils import embedding_functions

client = chromadb.PersistentClient(path="./agent_memory_db")
emb_fn = embedding_functions.OpenAIEmbeddingFunction(
    api_key="sk-xxx",
    model_name="text-embedding-3-small"
)

# 主题标签列表
TOPICS = ["user_preference", "project_context", "technical_knowledge",
          "personal_info", "task_progress", "general"]

def get_topic_collection(topic: str):
    """获取或创建主题集合"""
    if topic not in TOPICS:
        topic = "general"
    
    collection_name = f"topic_{topic}"
    try:
        return client.get_collection(
            name=collection_name,
            embedding_function=emb_fn
        )
    except ValueError:
        return client.create_collection(
            name=collection_name,
            embedding_function=emb_fn,
            metadata={"type": "topic_bucket", "topic": topic}
        )

def classify_topic(content: str, llm_client) -> str:
    """使用 LLM 判断内容主题"""
    prompt = f"""分析以下内容属于哪个主题类别，只返回类别名称：
类别：{', '.join(TOPICS)}
内容：{content}
主题："""
    response = llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=10,
        temperature=0
    )
    topic = response.choices[0].message.content.strip().lower()
    return topic if topic in TOPICS else "general"

def store_by_topic(content: str, topic: str = None, metadata: dict = None):
    """按主题存储记忆"""
    if topic is None:
        topic = classify_topic(content, llm_client)
    
    collection = get_topic_collection(topic)
    mem_id = str(uuid.uuid4())
    
    collection.add(
        documents=[content],
        metadatas=[{"topic": topic, **(metadata or {})}],
        ids=[mem_id]
    )
    return mem_id
```

**适用场景**：用户偏好画像、项目知识库、技能树积累。

### 4.3 按实体关联存储 (By Entity)

提取内容中的命名实体（人物、地点、组织等），建立实体到记忆的映射。

```python
import chromadb
import json

client = chromadb.PersistentClient(path="./agent_memory_db")
emb_fn = embedding_functions.OpenAIEmbeddingFunction(
    api_key="sk-xxx",
    model_name="text-embedding-3-small"
)

def extract_entities(content: str, llm_client) -> list[str]:
    """使用 LLM 提取命名实体"""
    prompt = f"""从以下文本中提取所有命名实体（人名、地名、组织名、产品名等）。
以 JSON 数组格式返回，每个元素是一个实体名称。

文本：{content}

实体："""
    response = llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200,
        temperature=0
    )
    try:
        return json.loads(response.choices[0].message.content)
    except json.JSONDecodeError:
        return []

def store_by_entity(content: str, llm_client, metadata: dict = None):
    """按实体关联存储记忆"""
    entities = extract_entities(content, llm_client)
    
    # 将实体存入 metadata，便于过滤检索
    full_meta = {
        "entities": json.dumps(entities, ensure_ascii=False),
        "entity_count": len(entities),
        **(metadata or {})
    }
    
    # 使用通用集合
    try:
        collection = client.get_collection(
            name="entity_memory",
            embedding_function=emb_fn
        )
    except ValueError:
        collection = client.create_collection(
            name="entity_memory",
            embedding_function=emb_fn,
            metadata={"type": "entity_store"}
        )
    
    mem_id = str(uuid.uuid4())
    collection.add(
        documents=[content],
        metadatas=[full_meta],
        ids=[mem_id]
    )
    
    # 额外存储实体到记忆的映射（可选，用于快速查找）
    for entity in entities:
        _add_entity_index(entity, mem_id)
    
    return {"memory_id": mem_id, "entities": entities}

def _add_entity_index(entity: str, memory_id: str):
    """建立实体到记忆 ID 的映射索引"""
    index_collection_name = "entity_index"
    try:
        idx_col = client.get_collection(name=index_collection_name)
    except ValueError:
        idx_col = client.create_collection(name=index_collection_name)
    
    # 使用实体名称作为文档，关联记忆 ID
    idx_col.add(
        documents=[entity],
        metadatas=[{"memory_ids": json.dumps([memory_id])}],
        ids=[f"entity_{entity}_{memory_id[:8]}"]
    )
```

**适用场景**：人物档案、项目跟踪、客户关系管理。

---

## 5. 检索策略

### 5.1 语义检索 (Semantic Search)

最基础的检索方式，直接利用向量相似度。

```python
def semantic_search(query: str, top_k: int = 5):
    """纯语义检索"""
    collection = client.get_collection(
        name="memory",
        embedding_function=emb_fn
    )
    
    results = collection.query(
        query_texts=[query],
        n_results=top_k
    )
    
    return [
        {
            "content": doc,
            "score": score,
            "metadata": meta
        }
        for doc, score, meta in zip(
            results["documents"][0],
            results["distances"][0],
            results["metadatas"][0]
        )
    ]
```

### 5.2 时效性加权 (Recency Boost)

近期记忆权重更高，使用时间衰减函数。

```python
import numpy as np
from datetime import datetime

def recency_boost(results: list[dict], decay_rate: float = 0.1) -> list[dict]:
    """
    时效性加权：对检索结果按时间衰减重排序
    
    Args:
        results: 原始检索结果列表
        decay_rate: 衰减率，越大则旧记忆衰减越快
    
    Returns:
        重排序后的结果
    """
    now = datetime.now()
    
    for item in results:
        ts_str = item["metadata"].get("timestamp")
        if ts_str:
            ts = datetime.fromisoformat(ts_str)
            days_ago = (now - ts).days
            # 指数衰减: score *= exp(-decay_rate * days_ago)
            recency_factor = np.exp(-decay_rate * days_ago)
            item["recency_score"] = recency_factor
        else:
            item["recency_score"] = 0.5  # 无时间戳的默认值
    
    # 综合得分 = 语义相似度 × 时效因子
    for item in results:
        item["combined_score"] = item["score"] * item["recency_score"]
    
    results.sort(key=lambda x: x["combined_score"], reverse=True)
    return results


def search_with_recency(query: str, top_k: int = 5, decay_rate: float = 0.05):
    """带时效加权的检索"""
    collection = client.get_collection(
        name="memory",
        embedding_function=emb_fn
    )
    
    # 多取一些结果，留给重排序空间
    results = collection.query(
        query_texts=[query],
        n_results=top_k * 3
    )
    
    items = [
        {
            "content": doc,
            "score": 1 - dist,  # 将距离转为相似度
            "metadata": meta
        }
        for doc, dist, meta in zip(
            results["documents"][0],
            results["distances"][0],
            results["metadatas"][0]
        )
    ]
    
    items = recency_boost(items, decay_rate)
    return items[:top_k]
```

### 5.3 Metadata 过滤 (Metadata Filtering)

利用 ChromaDB 的 `where` 参数进行过滤。

```python
def filtered_search(
    query: str,
    topics: list[str] = None,
    date_from: str = None,
    date_to: str = None,
    min_relevance: float = 0.0,
    top_k: int = 5
):
    """带 metadata 过滤的语义检索"""
    collection = client.get_collection(
        name="memory",
        embedding_function=emb_fn
    )
    
    # 构建过滤条件
    where_clause = {}
    filters = []
    
    if topics:
        # 主题过滤（OR 逻辑）
        filters.append({"topic": {"$in": topics}})
    
    if date_from or date_to:
        date_filter = {}
        if date_from:
            date_filter["$gte"] = date_from
        if date_to:
            date_filter["$lte"] = date_to
        filters.append({"timestamp": date_filter})
    
    # 组合多个过滤条件（AND 逻辑）
    if len(filters) == 1:
        where_clause = filters[0]
    elif len(filters) > 1:
        where_clause = {"$and": filters}
    
    results = collection.query(
        query_texts=[query],
        n_results=top_k * 2,
        where=where_clause if where_clause else None
    )
    
    return [
        {
            "content": doc,
            "score": 1 - dist,
            "metadata": meta
        }
        for doc, dist, meta in zip(
            results["documents"][0],
            results["distances"][0],
            results["metadatas"][0]
        )
        if (1 - dist) >= min_relevance
    ][:top_k]


# 使用示例
relevant_memories = filtered_search(
    query="用户对咖啡的偏好",
    topics=["user_preference"],
    date_from="2025-01-01",
    min_relevance=0.6,
    top_k=3
)
```

### 5.4 完整检索管线 (Pipeline)

整合以上策略的完整检索管线。

```python
class LongTermMemoryRetriever:
    """长期记忆检索器，组合多种策略"""
    
    def __init__(self, collection_name: str = "memory", emb_fn=None):
        self.client = chromadb.PersistentClient(path="./agent_memory_db")
        self.emb_fn = emb_fn or embedding_functions.OpenAIEmbeddingFunction(
            api_key="sk-xxx",
            model_name="text-embedding-3-small"
        )
        
        try:
            self.collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.emb_fn
            )
        except ValueError:
            self.collection = self.client.create_collection(
                name=collection_name,
                embedding_function=self.emb_fn
            )
    
    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict = None,
        recency_weight: float = 0.3,
        diversity: bool = False
    ):
        """
        检索记忆
        
        Args:
            query: 查询文本
            top_k: 返回数量
            filters: metadata 过滤条件，如 {"topic": "user_preference"}
            recency_weight: 时效权重 (0~1)，0 表示不考虑时效
            diversity: 是否启用多样性重排序 (MMR)
        
        Returns:
            list[dict]: 检索结果
        """
        # Step 1: 获取候选集（多取一些）
        n_candidates = top_k * 3 if diversity else top_k
        
        results = self.collection.query(
            query_texts=[query],
            n_results=n_candidates,
            where=filters
        )
        
        items = [
            {
                "content": doc,
                "embedding": emb,  # 用于 MMR
                "semantic_score": 1 - dist,
                "metadata": meta,
                "id": id_
            }
            for doc, dist, meta, id_, emb in zip(
                results["documents"][0],
                results["distances"][0],
                results["metadatas"][0],
                results["ids"][0],
                results["embeddings"][0] if results.get("embeddings") else [None] * len(results["documents"][0])
            )
        ]
        
        # Step 2: 时效加权
        if recency_weight > 0:
            for item in items:
                ts_str = item["metadata"].get("timestamp")
                if ts_str:
                    days_ago = (datetime.now() - datetime.fromisoformat(ts_str)).days
                    recency_factor = np.exp(-0.05 * days_ago)
                    item["score"] = (
                        (1 - recency_weight) * item["semantic_score"]
                        + recency_weight * recency_factor
                    )
                else:
                    item["score"] = item["semantic_score"]
        else:
            for item in items:
                item["score"] = item["semantic_score"]
        
        # Step 3: 多样性重排序 (MMR)
        if diversity and len(items) > 1:
            items = self._mmr_rerank(items, top_k, lambda_param=0.7)
        else:
            items.sort(key=lambda x: x["score"], reverse=True)
            items = items[:top_k]
        
        return items
    
    def _mmr_rerank(self, items: list, top_k: int, lambda_param: float = 0.7):
        """
        最大边界相关性 (MMR) 重排序
        在相关性和多样性之间取得平衡
        """
        import numpy as np
        
        selected = []
        candidate_pool = items.copy()
        
        # 提取嵌入矩阵
        emb_matrix = np.array([item["embedding"] for item in candidate_pool])
        
        for _ in range(min(top_k, len(candidate_pool))):
            if not selected:
                # 选第一个：相关性最高
                best_idx = np.argmax([item["score"] for item in candidate_pool])
                selected.append(candidate_pool.pop(best_idx))
                continue
            
            # 计算已选集合的平均嵌入
            selected_embs = np.array([item["embedding"] for item in selected])
            selected_mean = np.mean(selected_embs, axis=0)
            
            # MMR 得分
            mmr_scores = []
            for item in candidate_pool:
                rel = item["score"]
                # 与已选集合的余弦相似度（多样性惩罚）
                div = np.dot(item["embedding"], selected_mean) / (
                    np.linalg.norm(item["embedding"]) * np.linalg.norm(selected_mean) + 1e-8
                )
                mmr = lambda_param * rel - (1 - lambda_param) * div
                mmr_scores.append(mmr)
            
            best_idx = np.argmax(mmr_scores)
            selected.append(candidate_pool.pop(best_idx))
        
        return selected


# 使用示例
retriever = LongTermMemoryRetriever()

# 基础检索
results = retriever.retrieve("用户喜欢什么样的咖啡？", top_k=3)

# 带主题过滤
results = retriever.retrieve(
    "项目进展情况",
    top_k=5,
    filters={"topic": "project_context"},
    recency_weight=0.2
)

# 多样性重排序
results = retriever.retrieve(
    "Python 技术问题",
    top_k=4,
    diversity=True,
    recency_weight=0.1
)

for r in results:
    print(f"[{r['score']:.3f}] {r['content'][:80]}...")
```

---

## 6. 完整 Python 代码示例

下面是一个端到端的长期记忆系统完整示例，整合了存储和检索。

```python
"""
long_term_memory.py - Agent 长期记忆系统
基于 ChromaDB + OpenAI Embeddings
"""

import chromadb
from chromadb.utils import embedding_functions
from datetime import datetime, timedelta
import uuid
import json
import numpy as np
from typing import Optional


class LongTermMemory:
    """
    长期记忆系统
    
    功能：
    - 写入：将重要信息持久化到向量数据库
    - 读取：基于语义 + 时效 + 过滤的检索
    - 管理：统计、去重、清理
    """
    
    def __init__(self, db_path: str = "./agent_long_term_memory"):
        self.client = chromadb.PersistentClient(path=db_path)
        self.emb_fn = embedding_functions.OpenAIEmbeddingFunction(
            api_key="sk-xxx",
            model_name="text-embedding-3-small"
        )
        self._init_collections()
    
    def _init_collections(self):
        """初始化集合"""
        collections = {
            "main": {"description": "主记忆库"},
            "episodic": {"description": "情景记忆（具体事件）"},
            "semantic": {"description": "语义记忆（知识、事实）"},
            "procedural": {"description": "程序记忆（技能、流程）"},
        }
        
        for name, meta in collections.items():
            try:
                self.client.get_collection(
                    name=name,
                    embedding_function=self.emb_fn
                )
            except ValueError:
                self.client.create_collection(
                    name=name,
                    embedding_function=self.emb_fn,
                    metadata=meta
                )
    
    def remember(
        self,
        content: str,
        memory_type: str = "main",
        topic: str = None,
        entities: list[str] = None,
        importance: float = 0.5,
        ttl_days: int = None
    ) -> str:
        """
        记住一条信息
        
        Args:
            content: 记忆内容
            memory_type: 记忆类型 (main/episodic/semantic/procedural)
            topic: 主题标签
            entities: 关联实体列表
            importance: 重要程度 (0~1)
            ttl_days: 过期天数 (None 表示永不过期)
        
        Returns:
            记忆 ID
        """
        mem_id = str(uuid.uuid4())
        now = datetime.now()
        
        metadata = {
            "timestamp": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "memory_type": memory_type,
            "importance": importance,
        }
        
        if topic:
            metadata["topic"] = topic
        if entities:
            metadata["entities"] = json.dumps(entities, ensure_ascii=False)
        if ttl_days:
            metadata["expires_at"] = (now + timedelta(days=ttl_days)).isoformat()
        
        collection = self.client.get_collection(
            name=memory_type if memory_type in ("episodic", "semantic", "procedural") else "main",
            embedding_function=self.emb_fn
        )
        
        collection.add(
            documents=[content],
            metadatas=[metadata],
            ids=[mem_id]
        )
        
        return mem_id
    
    def recall(
        self,
        query: str,
        top_k: int = 5,
        memory_type: str = None,
        topic: str = None,
        date_from: str = None,
        date_to: str = None,
        min_importance: float = 0.0,
        recency_boost: bool = True,
        include_expired: bool = False
    ) -> list[dict]:
        """
        回忆相关信息
        
        Args:
            query: 查询文本
            top_k: 返回数量
            memory_type: 限制记忆类型
            topic: 限制主题
            date_from/date_to: 日期范围
            min_importance: 最低重要程度
            recency_boost: 是否启用时效加权
            include_expired: 是否包含已过期的
        
        Returns:
            按相关性排序的记忆列表
        """
        # 确定查询的集合
        if memory_type and memory_type in ("episodic", "semantic", "procedural"):
            collection = self.client.get_collection(
                name=memory_type,
                embedding_function=self.emb_fn
            )
        else:
            collection = self.client.get_collection(
                name="main",
                embedding_function=self.emb_fn
            )
        
        # 构建过滤条件
        where_clause = {}
        filters = []
        
        if topic:
            filters.append({"topic": topic})
        if date_from or date_to:
            date_filter = {}
            if date_from:
                date_filter["$gte"] = date_from
            if date_to:
                date_filter["$lte"] = date_to
            filters.append({"timestamp": date_filter})
        if min_importance > 0:
            filters.append({"importance": {"$gte": min_importance}})
        if not include_expired:
            now = datetime.now().isoformat()
            filters.append({
                "$or": [
                    {"expires_at": {"$exists": False}},
                    {"expires_at": {"$gte": now}}
                ]
            })
        
        if len(filters) == 1:
            where_clause = filters[0]
        elif len(filters) > 1:
            where_clause = {"$and": filters}
        
        # 执行查询
        results = collection.query(
            query_texts=[query],
            n_results=top_k * 2 if recency_boost else top_k,
            where=where_clause if where_clause else None
        )
        
        items = []
        for doc, dist, meta, id_ in zip(
            results["documents"][0],
            results["distances"][0],
            results["metadatas"][0],
            results["ids"][0]
        ):
            item = {
                "id": id_,
                "content": doc,
                "semantic_score": 1 - dist,
                "metadata": meta,
            }
            
            # 时效加权
            if recency_boost and meta.get("timestamp"):
                ts = datetime.fromisoformat(meta["timestamp"])
                days_ago = (datetime.now() - ts).days
                recency_factor = np.exp(-0.05 * days_ago)
                item["recency_factor"] = float(recency_factor)
                item["final_score"] = float(
                    0.7 * (1 - dist) + 0.3 * recency_factor
                )
            else:
                item["final_score"] = float(1 - dist)
            
            items.append(item)
        
        # 排序并截取
        items.sort(key=lambda x: x["final_score"], reverse=True)
        return items[:top_k]
    
    def forget(self, memory_id: str) -> bool:
        """删除一条记忆"""
        try:
            # 从所有集合中尝试删除
            for name in ("main", "episodic", "semantic", "procedural"):
                try:
                    collection = self.client.get_collection(
                        name=name,
                        embedding_function=self.emb_fn
                    )
                    collection.delete(ids=[memory_id])
                except Exception:
                    continue
            return True
        except Exception:
            return False
    
    def stats(self) -> dict:
        """获取记忆统计信息"""
        stats = {}
        for name in ("main", "episodic", "semantic", "procedural"):
            try:
                collection = self.client.get_collection(
                    name=name,
                    embedding_function=self.emb_fn
                )
                count = collection.count()
                stats[name] = count
            except Exception:
                stats[name] = 0
        stats["total"] = sum(stats.values())
        return stats


# ===== 使用示例 =====
if __name__ == "__main__":
    mem = LongTermMemory()
    
    # 存储一些记忆
    mem.remember(
        "用户张明喜欢喝冰美式咖啡，不加糖",
        memory_type="semantic",
        topic="user_preference",
        entities=["张明", "冰美式咖啡"],
        importance=0.8
    )
    
    mem.remember(
        "2025年3月用户反馈希望增加深色主题",
        memory_type="episodic",
        topic="user_feedback",
        entities=["深色主题"],
        importance=0.6,
        ttl_days=365
    )
    
    # 检索记忆
    results = mem.recall("咖啡偏好", top_k=3)
    for r in results:
        print(f"[{r['final_score']:.3f}] {r['content']}")
    
    # 查看统计
    print(mem.stats())
```

---

## 7. 优缺点对比

| 维度 | 优势 | 劣势 |
|------|------|------|
| **持久性** | 数据持久化到磁盘，跨会话不丢失 | 需要管理存储空间，存在 IO 开销 |
| **语义理解** | 支持模糊匹配和语义相似，不依赖关键词 | 需要嵌入模型，有 API 成本或本地算力消耗 |
| **扩展性** | 支持百万级记忆量，ANN 索引查询快 | 写入和索引构建有一定延迟 |
| **检索精度** | 支持多策略组合（语义+时效+过滤+MMR），精度高 | 参数调优复杂，需要针对场景调试 |
| **灵活性** | 支持多种存储策略和 metadata 过滤 | 记忆管理策略需自行实现（去重、淘汰、合并） |
| **可解释性** | 检索结果可追溯来源和得分 | 嵌入向量的语义含义不可直接解释 |
| **实现复杂度** | 基础使用简单（ChromaDB 几行代码） | 完整系统需处理嵌入、索引、缓存、清理等 |
| **成本** | 开源方案免费，可本地运行 | 使用 OpenAI Embeddings 有 API 费用；大规模需 GPU |
| **实时性** | 查询通常在 10~100ms 级别 | 写入需计算嵌入，较纯文本存储慢 |
| **多模态** | 支持文本、图像等任意可嵌入数据 | 跨模态对齐仍需额外工作 |

**适用场景总结**：

- **强烈推荐**：用户画像积累、跨会话项目跟踪、知识库构建、个性化推荐
- **谨慎使用**：实时性要求 < 50ms 的场景（可加缓存层）、极度资源受限环境
- **不推荐**：仅需当前会话记忆（请用短期记忆）、确定性精确匹配（请用传统数据库）

---

## 参考资源

- [ChromaDB 官方文档](https://docs.trychroma.com/)
- [FAISS 官方文档](https://faiss.ai/)
- [OpenAI Embeddings API](https://platform.openai.com/docs/guides/embeddings)
- [BGE Embedding 模型](https://github.com/FlagOpen/FlagEmbedding)
- [HNSW 算法论文](https://arxiv.org/abs/1603.09320)
