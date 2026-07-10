# 成本优化 (Cost Optimization)

## 概述

LLM API 调用是 Agent 系统的主要运营成本。一个不加控制的 Agent 可能会产生大量不必要的 Token 消耗。通过合理的策略，可以在保持服务质量的同时显著降低成本。

## 成本构成分析

```mermaid
graph TB
    subgraph Token 消耗构成
        IN[输入 Token] --> IN1[系统提示词]
        IN --> IN2[用户问题]
        IN --> IN3[对话历史]
        IN --> IN4[工具调用结果]

        OUT[输出 Token] --> OUT1[最终回答]
        OUT --> OUT2[中间推理]
        OUT --> OUT3[工具调用]
    end

    subgraph 成本因素
        PRICE[模型单价]
        TOKENS[Token 数量]
        FREQ[调用频率]
    end

    IN --> COST[总成本]
    OUT --> COST
    PRICE --> COST
    TOKENS --> COST
    FREQ --> COST
```

## 优化策略

### 1. 缓存策略

```mermaid
flowchart LR
    Q[用户问题] --> D{缓存命中?}

    D -->|命中| SC[语义缓存]
    D -->|未命中| LLM[调用 LLM]

    SC --> R[返回缓存结果]
    LLM --> S[存入缓存]

    subgraph 缓存层级
        L1[精确缓存<br/>Exact Match]
        L2[语义缓存<br/>Semantic Cache]
        L3[模板缓存<br/>Template Cache]
    end
```

**缓存类型对比：**

| 类型 | 匹配方式 | 缓存命中率 | 实现复杂度 | 适用场景 |
|------|---------|-----------|-----------|---------|
| 精确缓存 | 字符串完全匹配 | 低 | 低 | 重复问题 |
| 语义缓存 | 语义相似度匹配 | 中 | 中 | 相似意图问题 |
| 模板缓存 | 模板参数替换 | 高 | 低 | 固定格式请求 |

### 2. 模型路由

根据任务复杂度选择合适的模型：

```mermaid
sequenceDiagram
    participant Q as 请求
    participant R as 路由决策
    participant C as 低成本模型
    participant E as 高成本模型

    Q->>R: 分析请求复杂度
    R->>R: 判断复杂度等级

    alt 简单任务
        R->>C: 路由到低成本模型
        C-->>Q: 响应
    else 复杂任务
        R->>E: 路由到高成本模型
        E-->>Q: 响应
    end
```

**模型分级策略：**

| 复杂度级别 | 推荐模型 | 相对成本 | 适用场景 |
|-----------|---------|---------|---------|
| 简单 | 轻量模型 (如 GPT-4o-mini) | 0.1x | 分类、提取、格式化 |
| 中等 | 标准模型 | 1x | 问答、总结、翻译 |
| 复杂 | 高级模型 | 5-10x | 推理、代码生成、分析 |
| 关键 | 最强模型 | 15-20x | 安全敏感、高质量要求 |

### 3. Token 预算管理

```mermaid
flowchart TD
    A[接收请求] --> B{预算检查}
    B -->|有预算| C[处理请求]
    B -->|超预算| D[降级策略]

    D --> D1[截断对话历史]
    D --> D2[使用更便宜的模型]
    D --> D3[简化输出格式]
    D --> D4[拒绝请求并提示]

    C --> E[记录 Token 消耗]
    E --> F{更新预算}
    F --> G[正常结束]
```

### 4. 请求批处理

将多个小请求合并为一个大请求：

```mermaid
graph LR
    subgraph 批处理前
        R1[请求1] --> L1[LLM调用]
        R2[请求2] --> L2[LLM调用]
        R3[请求3] --> L3[LLM调用]
    end

    subgraph 批处理后
        B[批量请求] --> L[单次LLM调用]
        L --> R1R[结果1]
        L --> R2R[结果2]
        L --> R3R[结果3]
    end
```

## 成本优化效果预估

| 策略 | 预估节省 | 实施难度 | 风险 |
|------|---------|---------|------|
| 语义缓存 | 20-40% | 中 | 缓存过期导致旧结果 |
| 模型路由 | 30-50% | 中 | 路由判断不准 |
| Token 预算 | 10-20% | 低 | 对话质量下降 |
| 请求批处理 | 10-15% | 低 | 批处理延迟增加 |
| 提示词优化 | 20-30% | 低 | 需反复调试 |

## 配套代码

运行以下命令查看成本优化系统的演示：

```bash
PYTHONIOENCODING=utf-8 python code/04-engineering/03-cost-optimization.py
```

代码文件实现了：
- Token 用量统计与分析
- 语义缓存实现
- 模型路由决策
- Token 预算管理
- 成本节省计算