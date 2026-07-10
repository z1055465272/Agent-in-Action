# 部署运维 (Deployment)

## 概述

将 Agent 从开发环境部署到生产环境需要经过深思熟虑的架构设计。高可用、弹性伸缩、持续集成/持续部署（CI/CD）和监控告警是生产化部署的关键要素。

## 部署架构

```mermaid
graph TB
    subgraph 客户端层
        WEB[Web 应用]
        MOB[移动端]
        API[第三方 API]
    end

    subgraph 接入层
        LB[负载均衡器<br/>Load Balancer]
        CDN[内容分发<br/>CDN]
        WAF[Web 应用防火墙]
    end

    subgraph 服务层
        AG1[Agent 实例 1]
        AG2[Agent 实例 2]
        AG3[Agent 实例 N]
    end

    subgraph 基础设施
        CACHE[缓存<br/>Redis]
        QUEUE[消息队列<br/>RabbitMQ]
        DB[(数据库<br/>PostgreSQL)]
    end

    subgraph AI 层
        LLM_GW[LLM 网关]
        VEC[(向量数据库)]
        MODEL[模型服务]
    end

    WEB --> LB
    MOB --> CDN --> LB
    API --> WAF --> LB

    LB --> AG1
    LB --> AG2
    LB --> AG3

    AG1 --> CACHE
    AG2 --> QUEUE
    AG3 --> DB

    AG1 --> LLM_GW
    AG2 --> VEC
    AG3 --> MODEL
```

## API 服务封装

```mermaid
sequenceDiagram
    participant C as 客户端
    participant G as API 网关
    participant A as Agent 服务
    participant L as LLM
    participant T as 工具服务

    C->>G: POST /api/agent/chat
    G->>G: 认证 + 限流
    G->>A: 转发请求

    A->>A: 会话管理
    A->>L: LLM 调用
    L-->>A: 生成回复

    A->>T: 工具调用（如需）
    T-->>A: 工具结果

    A->>L: 继续推理
    L-->>A: 最终回复

    A-->>G: 响应
    G-->>C: 200 OK
```

**API 端点设计：**

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/v1/chat | 对话接口 |
| GET | /api/v1/conversations | 获取会话列表 |
| GET | /api/v1/conversations/{id} | 获取会话详情 |
| DELETE | /api/v1/conversations/{id} | 删除会话 |
| POST | /api/v1/feedback | 提交反馈 |
| GET | /api/v1/metrics | 获取指标（管理用） |
| GET | /api/v1/health | 健康检查 |

## 容器化部署

```yaml
# docker-compose.yml 示例
version: "3.8"
services:
  agent:
    image: agent-service:latest
    ports:
      - "8080:8080"
    environment:
      - LLM_API_KEY=${LLM_API_KEY}
      - REDIS_URL=redis://redis:6379
    depends_on:
      - redis
      - postgres
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 512M
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_DB=agent
      - POSTGRES_PASSWORD=${DB_PASSWORD}
```

## 弹性伸缩策略

```mermaid
flowchart TD
    A[监控指标采集] --> B{CPU > 70%?}
    B -->|是| C{检查扩缩容条件}
    B -->|否| D{CPU < 30%?}

    C --> E[扩容: 增加实例]
    D --> F[缩容: 减少实例]

    E --> G[等待冷却期 60s]
    F --> G

    G --> A

    subgraph 扩容触发条件
        H[CPU > 70% 持续 5 分钟]
        I[QPS > 100 持续 3 分钟]
        J[P99 延迟 > 5s 持续 3 分钟]
    end

    subgraph 缩容触发条件
        K[CPU < 30% 持续 15 分钟]
        L[QPS < 30 持续 10 分钟]
    end
```

## CI/CD 流水线

```mermaid
flowchart LR
    A[代码提交] --> B[代码检查]
    B --> C[单元测试]
    C --> D[集成测试]
    D --> E[评估测试]
    E --> F{质量门禁}
    F -->|通过| G[构建镜像]
    F -->|失败| H[通知团队]
    G --> I[部署到预发布]
    I --> J[冒烟测试]
    J --> K[部署到生产]
    K --> L[健康检查]
```

## 监控与告警

| 指标 | 告警阈值 | 严重级别 | 处理方式 |
|------|---------|---------|---------|
| 服务不可用 | 连续 3 次健康检查失败 | 严重 | 自动重启 + 通知 |
| P99 延迟 | > 10s | 严重 | 扩容 + 排查 |
| 错误率 | > 5% | 警告 | 检查日志 |
| LLM 配额 | 剩余 < 20% | 警告 | 申请扩容 |
| 磁盘使用 | > 85% | 警告 | 清理或扩容 |

## 配套代码

运行以下命令查看部署系统的模拟演示：

```bash
PYTHONIOENCODING=utf-8 python code/04-engineering/05-deployment.py
```

代码文件实现了：
- HTTP API 服务模拟
- 负载均衡器
- 服务实例管理
- 弹性伸缩策略
- 健康检查与监控