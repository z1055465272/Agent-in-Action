# 05-01 Agent 微调

> 让通用大模型成为你的专属 Agent 大脑。

---

## 为什么需要微调？

虽然 Prompt 工程和 In-Context Learning 已经能解决很多问题，但在以下场景中，微调（Fine-tuning）是必不可少的：

| 场景 | Prompt 工程 | 微调 |
|------|------------|------|
| 遵循复杂指令格式 | 有时不稳定 | 稳定可靠 |
| 领域术语理解 | 需要大量示例 | 自然掌握 |
| 输出格式一致性 | 偶尔偏离 | 高度一致 |
| 推理效率 | 长 Prompt 增加开销 | 更短的 Prompt 即可 |
| 工具调用模式 | 容易出错 | 精准调用 |

### 微调的三种主要策略

```mermaid
flowchart LR
    subgraph 全量微调["Full Fine-tuning"]
        A1["更新所有参数"]
        A2["需要大量资源"]
        A3["效果最好"]
    end

    subgraph 部分微调["Partial Fine-tuning"]
        B1["更新部分层"]
        B2["资源适中"]
        B3["效果较好"]
    end

    subgraph 高效微调["PEFT / LoRA"]
        C1["插入低秩矩阵"]
        C2["资源需求低"]
        C3["效果不错"]
    end

    A1 -->|"成本高"| B1
    B1 -->|"更高效"| C1

    style 全量微调 fill:#fce4ec,stroke:#e53935
    style 部分微调 fill:#fff3e0,stroke:#f57c00
    style 高效微调 fill:#e8f5e9,stroke:#388e3c
```

---

## 数据准备：微调的生命线

### 数据格式

微调数据通常采用 **对话格式**（Chat Format），每条数据包含多轮对话：

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服 Agent……"},
    {"role": "user", "content": "我的订单还没到"},
    {"role": "assistant", "content": "请提供您的订单号……", "tool_calls": [...]},
    {"role": "tool", "content": "查询结果……"}
  ]
}
```

### 数据生成流程

```mermaid
flowchart TB
    A["原始数据\n（文档 / 日志 / 知识库）"] --> B["数据清洗"]
    B --> C["模板化\n（构建对话模板）"]
    C --> D["LLM 辅助生成\n（使用强模型生成数据）"]
    D --> E["人工校验\n（质量把关）"]
    E --> F{"质量达标？"}
    F -->|"是"| G["格式转换\n（统一为 Chat Format）"]
    F -->|"否"| C
    G --> H["数据集划分\n（训练 / 验证 / 测试）"]
    H --> I["保存为 JSONL"]
```

### 数据质量检查清单

- [ ] **多样性**：覆盖各种对话场景和边界情况
- [ ] **正确性**：工具调用参数格式正确
- [ ] **一致性**：同一意图的表达方式统一
- [ ] **平衡性**：各类样本数量均衡
- [ ] **无泄漏**：验证集和测试集不与训练集重叠
- [ ] **长度控制**：对话轮数和 token 长度在合理范围内

---

## LoRA：高效微调的首选

### LoRA 原理

LoRA（Low-Rank Adaptation）的核心思想是：**在预训练模型的权重矩阵旁插入低秩分解矩阵**，训练时只更新这些低秩矩阵，而冻结原始权重。

```
原始权重 W (d × k)  →  W + BA
                        B (d × r), A (r × k)
                        其中 r << min(d, k)
```

### LoRA 配置关键参数

| 参数 | 说明 | 推荐值 |
|------|------|--------|
| `r` | 秩的大小，控制参数量 | 8 ~ 64 |
| `alpha` | 缩放因子，控制更新幅度 | 16 ~ 128 |
| `dropout` | 防止过拟合 | 0.05 ~ 0.1 |
| `target_modules` | 应用 LoRA 的模块 | q_proj, v_proj 等 |

### LoRA 的优点

1. **显存友好**：训练参数量仅为原始模型的 0.1%~1%
2. **快速切换**：多个 LoRA 适配器可以热切换，适用于多任务场景
3. **不损失推理速度**：推理时可以将 LoRA 权重合并到原始权重中
4. **易于分发**：LoRA 权重文件很小（几 MB 到几十 MB）

---

## 微调评估

### 评估维度

```mermaid
flowchart LR
    subgraph 自动评估["Automated"]
        A1["Loss 曲线"]
        A2["准确率"]
        A3["BLEU / ROUGE"]
    end

    subgraph 人工评估["Human"]
        B1["A/B 测试"]
        B2["对话流畅度"]
        B3["任务完成率"]
    end

    subgraph 专项评估["Specialized"]
        C1["工具调用准确率"]
        C2["指令遵循率"]
        C3["幻觉率"]
    end

    A1 & A2 & A3 --> D["综合评分"]
    B1 & B2 & B3 --> D
    C1 & C2 & C3 --> D

    style 自动评估 fill:#e3f2fd,stroke:#1565c0
    style 人工评估 fill:#f3e5f5,stroke:#7b1fa2
    style 专项评估 fill:#fff8e1,stroke:#f9a825
```

### 常见陷阱

1. **过拟合到数据格式**：模型学会了对话模板但没学会真正的任务
2. **灾难性遗忘**：微调后失去了通用能力
3. **数据泄露**：评估数据与训练数据重叠，导致虚高的评估指标
4. **评估指标误导**：自动指标高不代表实际效果好

---

## 微调完整流程

```mermaid
flowchart TB
    A["业务需求分析"] --> B["数据收集与清洗"]
    B --> C["数据生成与增强"]
    C --> D["数据集划分"]
    D --> E["基础模型选型"]
    E --> F["LoRA 配置"]
    F --> G["训练"]
    G --> H{"评估达标？"}
    H -->|"是"| I["合并权重"]
    H -->|"否"| J["分析失败原因"]
    J --> B
    I --> K["部署到生产"]
    K --> L["持续监控与迭代"]

    style A fill:#e8f5e9,stroke:#388e3c
    style I fill:#fff3e0,stroke:#f57c00
    style K fill:#e1f5fe,stroke:#0288d1
```

---

## 总结

- **微调不是万能的**，在 Prompt 工程能解决问题时优先使用 Prompt
- **数据质量 > 数据数量**，100 条高质量数据胜过 10000 条噪声数据
- **LoRA 是目前性价比最高的选择**，兼顾效果与资源消耗
- **评估要全面**，结合自动评估与人工评估，关注实际任务表现

---

*上一节：[首页](index.md) | 下一节：[自定义 Agent 框架](02-custom-framework.md)*
