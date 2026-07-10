# 可观测性 (Observability)

## 概述

可观测性是 Agent 工程化的基石。没有可观测性，Agent 就像一个黑盒——你无法知道它为什么做出某个决策、消耗了多少 Token、响应是否超时。建立完善的可观测性体系，让 Agent 的每一次调用都清晰可见。

## 三大支柱

可观测性由三大支柱组成：

```mermaid
graph LR
    subgraph 可观测性三大支柱
        LOG[日志<br/>Logs]
        MET[指标<br/>Metrics]
        TRA[链路追踪<br/>Traces]
    end

    LOG -->|"记录事件详情"| INS[洞察 Insight]
    MET -->|"聚合统计数据"| INS
    TRA -->|"追踪调用链路"| INS

    INS -->|告警| ACT[行动 Action]
    INS -->|分析| OPT[优化 Optimization]
```

### 1. 日志 (Logs)

结构化、有级别的日志记录，包含足够的上下文信息。

**关键日志类型：**

| 日志类型 | 内容 | 示例 |
|---------|------|------|
| 调用日志 | 每次 LLM 调用的请求和响应 | prompt, response, token用量 |
| 推理日志 | Agent 的思考过程 | 选用的工具、推理步骤 |
| 错误日志 | 异常和失败信息 | 超时、API错误、解析失败 |
| 审计日志 | 安全相关事件 | 敏感数据访问、权限变更 |

### 2. 指标 (Metrics)

聚合的、可量化的统计数据，用于监控系统健康度和性能趋势。

**核心指标：**

```mermaid
graph TB
    subgraph 指标分类
        PERF[性能指标]
        TOKEN[Token 指标]
        QUAL[质量指标]
        BIZ[业务指标]
    end

    PERF --> P1[响应延迟 P50/P95/P99]
    PERF --> P2[吞吐量 QPS]
    PERF --> P3[成功率]

    TOKEN --> T1[输入 Token 数]
    TOKEN --> T2[输出 Token 数]
    TOKEN --> T3[Token 成本]

    QUAL --> Q1[用户满意度]
    QUAL --> Q2[任务完成率]

    BIZ --> B1[活跃用户数]
    BIZ --> B2[功能使用分布]
```

### 3. 链路追踪 (Traces)

追踪单个请求经过的完整路径，从用户输入到最终输出，跨越多个服务调用。

## 可观测性架构

```mermaid
sequenceDiagram
    participant U as 用户
    participant G as API网关
    participant A as Agent服务
    participant L as LLM
    participant O as 可观测性平台

    U->>G: 发送请求
    G->>A: 转发请求
    Note over G,A: 注入 Trace ID
    A->>O: 记录开始事件

    A->>L: LLM 调用
    Note over A,L: 记录 Token 消耗
    L-->>A: LLM 响应
    A->>O: 记录 Token 用量和延迟

    A->>A: Agent 推理
    A->>O: 记录推理步骤

    A-->>G: 返回结果
    G-->>U: 响应
    A->>O: 记录完成事件
```

## 实现要点

### 结构化日志格式

```json
{
  "timestamp": "2026-07-08T10:30:00.123Z",
  "level": "INFO",
  "trace_id": "trace-abc-123",
  "span_id": "span-456",
  "service": "agent-service",
  "event": "llm_call",
  "data": {
    "model": "gpt-4",
    "prompt_tokens": 150,
    "completion_tokens": 80,
    "latency_ms": 1200
  }
}
```

### 告警规则示例

| 指标 | 条件 | 严重级别 | 行动 |
|------|------|---------|------|
| P99 延迟 | > 10s 持续 5 分钟 | 严重 | 立即排查 |
| 错误率 | > 5% 持续 3 分钟 | 警告 | 检查 API 状态 |
| Token 消耗 | 日环比增长 > 50% | 通知 | 分析原因 |
| 缓存命中率 | < 20% | 通知 | 优化缓存策略 |

## 配套代码

运行以下命令查看可观测性系统的演示：

```bash
PYTHONIOENCODING=utf-8 python code/04-engineering/01-observability.py
```

代码文件实现了：
- 结构化日志记录器
- Token 用量统计
- 请求链路追踪
- 性能指标聚合
- 延迟分布分析