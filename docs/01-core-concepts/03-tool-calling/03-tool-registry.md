# 工具注册中心

> 集中管理所有工具，统一注册、发现、调用。

---

## 为什么需要注册中心？

当 Agent 只有 2-3 个工具时，手动管理还能应付。但当工具数量增长到几十个时，问题就出现了：

```mermaid
graph TB
    subgraph "没有注册中心 → 混乱"
        A[工具定义散落在各处]
        B[不同地方用不同格式]
        C[工具查找困难]
        D[没有统一监控]
        E[工具重复定义]
    end

    subgraph "有注册中心 → 有序"
        F[统一注册]
        G[统一 Schema]
        H[按名称/分类查找]
        I[统一监控和统计]
        J[自动去重]
    end
```

**工具注册中心（Tool Registry）** 就是一个集中管理所有工具的"工具箱"。

## 核心功能

```
┌─────────────────────────────────────────────┐
│              工具注册中心                      │
│                                             │
│  register(name, func, schema)  ← 注册工具    │
│  get(name)                     ← 获取工具    │
│  list(category)                ← 列出工具    │
│  execute(name, args)           ← 执行工具    │
│  get_schemas()                 ← 获取所有 Schema│
│  stats()                       ← 统计信息    │
│                                             │
│  ┌─────────────────────────────────────┐     │
│  │  工具存储                           │     │
│  │  ├── search_order    (订单查询)      │     │
│  │  ├── get_weather     (天气查询)      │     │
│  │  ├── send_email      (发送邮件)      │     │
│  │  ├── calculate       (数学计算)      │     │
│  │  └── ...                            │     │
│  └─────────────────────────────────────┘     │
└─────────────────────────────────────────────┘
```

## 实现架构

```python
class ToolRegistry:
    """
    工具注册中心

    功能:
    1. 注册工具（函数 + Schema）
    2. 按名称/分类查找工具
    3. 统一执行工具
    4. 生成 LLM 可用的工具描述列表
    5. 统计工具使用情况
    """

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, func, name=None, description=None, schema=None):
        """注册一个工具"""
        ...

    def get_schemas(self) -> list[dict]:
        """获取所有工具的 Schema（给 LLM 用）"""
        ...

    def execute(self, name: str, arguments: dict) -> dict:
        """执行指定工具"""
        ...

    def list_tools(self, category: str = None) -> list[Tool]:
        """列出工具，可按分类过滤"""
        ...
```

## 工具分类

企业级系统通常按功能对工具分类：

```python
class ToolCategory:
    RETRIEVAL = "retrieval"     # 信息检索
    COMPUTATION = "computation" # 计算
    COMMUNICATION = "comm"      # 通信
    DATABASE = "database"       # 数据库操作
    SYSTEM = "system"           # 系统操作
    CUSTOM = "custom"           # 自定义
```

分类的好处：
- **按场景加载** —— 客服场景只加载客服相关的工具
- **冲突避免** —— 不同分类的同名工具不会冲突
- **权限控制** —— 不同角色能访问的工具不同

## 动态工具注入

不是所有工具都需要每次都传给 LLM。注册中心支持按需加载：

```python
class DynamicToolRegistry(ToolRegistry):
    def get_relevant_schemas(self, user_input: str, max_tools: int = 10) -> list[dict]:
        """
        根据用户输入，只返回最相关的工具描述。

        策略:
        1. 关键词匹配（工具名称和描述）
        2. 语义相似度（如果支持 embedding）
        3. 历史使用频率
        4. 限制返回数量，避免超出 Token 预算
        """
        # 计算每个工具与用户输入的相关性
        scored_tools = []
        for tool in self._tools.values():
            score = 0
            # 关键词匹配
            if any(word in user_input for word in tool.keywords):
                score += 1
            # 描述匹配
            if any(word in tool.description for word in user_input.split()):
                score += 0.5
            scored_tools.append((score, tool))

        # 按相关性排序，返回最相关的
        scored_tools.sort(key=lambda x: x[0], reverse=True)
        return [t.schema for _, t in scored_tools[:max_tools]]
```

## Schema 自动生成

手动写 JSON Schema 容易出错。使用 Pydantic 或 dataclass 自动生成：

```python
from pydantic import BaseModel, Field

class SearchOrderParams(BaseModel):
    """查询订单的参数"""
    order_id: str = Field(description="订单号")
    include_history: bool = Field(default=False, description="是否包含历史记录")

# 自动生成 JSON Schema
schema = SearchOrderParams.model_json_schema()
# {
#   "type": "object",
#   "properties": {
#     "order_id": {"type": "string", "description": "订单号"},
#     "include_history": {"type": "boolean", "description": "是否包含历史记录"}
#   },
#   "required": ["order_id"]
# }
```

## 代码示例

运行以下代码观察注册中心的工作方式：

```bash
python code/01-core-concepts/03-tool-calling/02-tool-registry.py
```

代码演示了：
1. 注册多个工具到注册中心
2. 按名称和分类查找工具
3. 统一生成 LLM 可用的 Schema 列表
4. 统一执行工具
5. 统计工具使用情况

## 小结

- 工具注册中心集中管理所有工具，避免散落各处
- 支持工具分类，便于按场景加载和权限控制
- 动态注入策略减少 Token 消耗，提高 LLM 调用质量
- Schema 自动生成减少手动编写错误
- 统一执行和监控提供可观测性

**下一步**：学习如何 [编排多个工具](04-multi-tool.md) 完成复杂任务。
