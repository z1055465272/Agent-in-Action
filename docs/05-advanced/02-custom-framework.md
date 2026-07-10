# 05-02 自定义 Agent 框架

> 构建可扩展、可维护的企业级 Agent 基础设施。

---

## 为什么需要自定义框架？

当 Agent 从原型验证走向生产部署时，你会遇到以下挑战：

- **重复劳动**：每个新 Agent 都要重新实现工具调用、记忆管理等基础设施
- **不一致**：不同开发者编写的 Agent 风格各异，难以维护
- **扩展困难**：添加新功能需要修改核心代码
- **测试困难**：缺乏统一的测试和评估框架

一个良好的自定义框架能解决上述所有问题。

---

## 设计原则

```mermaid
flowchart LR
    subgraph 原则["核心设计原则"]
        A1["🔌 可扩展\nPlugin Architecture"]
        A2["🔧 可配置\nConfiguration Driven"]
        A3["🧪 可测试\nTestability"]
        A4["📊 可观测\nObservability"]
    end

    A1 --> B1["通过插件添加能力"]
    A2 --> B2["YAML / JSON 配置行为"]
    A3 --> B3["Mock 工具和 LLM"]
    A4 --> B4["日志 / 追踪 / 指标"]

    style 原则 fill:#e8f5e9,stroke:#388e3c
```

### 1. 关注点分离（Separation of Concerns）

将 Agent 拆分为独立的模块，每个模块只负责一件事：

| 模块 | 职责 | 示例 |
|------|------|------|
| **Core** | Agent 生命周期管理 | 初始化、运行、停止 |
| **LLM Provider** | 与大模型交互 | OpenAI、Claude、本地模型 |
| **Tool Registry** | 工具注册和调度 | 搜索工具、计算工具 |
| **Memory** | 对话历史管理 | 短期记忆、长期记忆 |
| **Planner** | 任务规划 | ReAct、Plan-and-Solve |
| **Config** | 配置管理 | 从文件/环境变量加载 |

### 2. 依赖注入（Dependency Injection）

通过构造函数注入依赖，而非在内部创建：

```python
# 不好的做法
class MyAgent:
    def __init__(self):
        self.llm = OpenAIModel()  # 硬编码依赖

# 好的做法
class MyAgent:
    def __init__(self, llm_provider, tool_registry, memory):
        self.llm = llm_provider  # 依赖注入
        self.tools = tool_registry
        self.memory = memory
```

### 3. 插件化架构（Plugin Architecture）

```mermaid
flowchart TB
    subgraph 核心["Agent Core"]
        A["Agent 引擎"]
        B["生命周期管理"]
        C["事件系统"]
    end

    subgraph 插件["插件生态"]
        D["日志插件"]
        E["监控插件"]
        F["缓存插件"]
        G["限流插件"]
        H["自定义插件"]
    end

    A -->|"事件驱动"| C
    C -->|"hook"| D
    C -->|"hook"| E
    C -->|"hook"| F
    C -->|"hook"| G
    C -->|"hook"| H

    B -.-> A

    style 核心 fill:#e1f5fe,stroke:#0288d1
    style 插件 fill:#fff3e0,stroke:#f57c00
```

---

## 核心抽象

### Agent 抽象基类

```python
from abc import ABC, abstractmethod
from typing import Any

class BaseAgent(ABC):
    """所有 Agent 的抽象基类"""

    @abstractmethod
    async def initialize(self) -> None:
        """初始化 Agent，加载配置和资源"""

    @abstractmethod
    async def run(self, user_input: str) -> str:
        """处理用户输入并返回响应"""

    @abstractmethod
    async def shutdown(self) -> None:
        """清理资源，优雅关闭"""
```

### 工具抽象

```python
class BaseTool(ABC):
    """工具的抽象基类"""

    name: str          # 工具名称
    description: str   # 工具描述
    parameters: dict   # 参数 Schema

    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        """执行工具逻辑"""
```

### 记忆抽象

```python
class BaseMemory(ABC):
    """记忆模块的抽象基类"""

    @abstractmethod
    async def add(self, message: dict) -> None:
        """添加一条消息到记忆"""

    @abstractmethod
    async def get_context(self, query: str) -> list:
        """获取与查询相关的上下文"""

    @abstractmethod
    async def clear(self) -> None:
        """清空记忆"""
```

---

## 配置驱动架构

### 配置文件示例（YAML）

```yaml
agent:
  name: "customer-service-agent"
  description: "客服 Agent"
  model:
    provider: "openai"
    name: "gpt-4o"
    temperature: 0.7
    max_tokens: 4096

  tools:
    - name: "search_knowledge_base"
      enabled: true
      config:
        index_path: "./data/kb_index"

    - name: "query_order"
      enabled: true

  memory:
    type: "hybrid"  # short_term + long_term
    short_term:
      max_tokens: 4096
    long_term:
      type: "vector_store"
      path: "./data/vector_store"

  plugins:
    - name: "logging"
      config:
        level: "INFO"
    - name: "rate_limiter"
      config:
        max_requests: 100
        window_seconds: 60

  hooks:
    before_tool_call: ["validate_input"]
    after_tool_call: ["log_result"]
    on_error: ["notify_admin"]
```

---

## 插件系统设计

```mermaid
flowchart TB
    subgraph 生命周期["Plugin Lifecycle"]
        A["加载插件\n(load)"] --> B["初始化插件\n(init)"]
        B --> C["注册 Hook\n(register_hooks)"]
        C --> D["运行中\n(running)"]
        D --> E["卸载插件\n(unload)"]
    end

    subgraph Hook点["Available Hooks"]
        F["before_agent_run"]
        G["after_agent_run"]
        H["before_tool_call"]
        I["after_tool_call"]
        J["on_error"]
        K["on_token_usage"]
    end

    C --> F
    C --> G
    C --> H
    C --> I
    C --> J
    C --> K

    style 生命周期 fill:#e8f5e9,stroke:#388e3c
    style Hook点 fill:#f3e5f5,stroke:#7b1fa2
```

### 插件接口

```python
class Plugin(ABC):
    """插件基类"""

    @abstractmethod
    def on_load(self, config: dict) -> None:
        """插件被加载时调用"""

    @abstractmethod
    def on_unload(self) -> None:
        """插件被卸载时调用"""

    def before_tool_call(self, tool_name: str, args: dict) -> dict:
        """在工具调用前执行，可以修改参数"""
        return args

    def after_tool_call(self, tool_name: str, result: Any) -> Any:
        """在工具调用后执行，可以修改结果"""
        return result

    def on_error(self, error: Exception) -> None:
        """发生错误时执行"""
```

---

## 完整框架架构

```mermaid
flowchart TB
    subgraph 用户层["User Layer"]
        A["用户输入"]
    end

    subgraph 接口层["API Layer"]
        B["REST API / WebSocket"]
        C["CLI"]
    end

    subgraph 核心层["Core Layer"]
        D["Agent 引擎"]
        E["工具注册中心"]
        F["记忆管理器"]
        G["规划器"]
    end

    subgraph 插件层["Plugin Layer"]
        H["日志"]
        I["监控"]
        J["缓存"]
        K["限流"]
    end

    subgraph 基础设施["Infrastructure"]
        L["LLM Provider"]
        M["向量数据库"]
        N["消息队列"]
        O["配置中心"]
    end

    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
    D --> F
    D --> G
    D --> H
    D --> I
    D --> J
    D --> K
    E --> L
    F --> M
    G --> D
    H --> O
    I --> O
    J --> O
    K --> O

    style 用户层 fill:#e8f5e9,stroke:#388e3c
    style 接口层 fill:#e1f5fe,stroke:#0288d1
    style 核心层 fill:#fff3e0,stroke:#f57c00
    style 插件层 fill:#f3e5f5,stroke:#7b1fa2
    style 基础设施 fill:#fce4ec,stroke:#e53935
```

---

## 总结

- **好的框架从抽象开始**：清晰的抽象基类让扩展变得简单
- **配置驱动 > 代码驱动**：改变行为不需要改代码
- **插件系统是扩展性的核心**：通过 Hook 机制实现非侵入式扩展
- **关注可观测性**：日志、追踪、指标是生产环境的必需品

---

*上一节：[Agent 微调](01-fine-tuning.md) | 下一节：[前沿趋势](03-trends.md)*
