# 方案五: 企业级提示词管理

> **核心矛盾**: 当组织从"几个人写几个提示词"演进到"数百个提示词驱动数十个Agent"时，提示词不再只是文本，而是需要像代码一样管理的**一等资产**。

---

## 1. 规模化挑战: 跨越多个Agent的数百个提示词

当提示词数量突破个位数后，企业面临以下典型痛点:

| 挑战维度 | 具体表现 | 后果 |
|---------|---------|------|
| **可见性** | 提示词散落在代码仓库、配置文件、数据库、Wiki 中 | 无人知晓"当前生产环境用了什么提示词" |
| **一致性** | 多个 Agent 使用相似但略有不同的角色定义 | 行为飘忽不定,用户困惑 |
| **依赖关系** | 一个提示词被多个 Agent 引用,修改影响面不可控 | 改一处,坏一片 |
| **环境差异** | 开发/测试/生产环境的提示词不同步 | "在我机器上能跑"的翻版 |
| **可观测性** | 无法追踪某个 Prompt 版本的在线表现 | 优化决策靠感觉而非数据 |

**关键认知**: 提示词管理的本质不是"把文本存起来",而是**建立从编写→评估→上线→观测→迭代的闭环管线**。

```
┌─────────────────────────────────────────────────────┐
│                    提示词生命周期                       │
│                                                      │
│  编写 ──→ 评估 ──→ 版本化 ──→ 上线 ──→ 观测 ──→ 迭代  │
│   ↑                                                 │
│   └─────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────┘
```

---

## 2. 提示词版本管理与 A/B 测试

### 2.1 版本管理策略

与代码版本管理同构,但需额外关注**运行时行为**:

```
prompts/
├── v1.0.0/
│   ├── customer-support-agent/
│   │   ├── system-prompt.md         # 系统级提示词
│   │   ├── few-shot-examples.yaml   # 少样本示例
│   │   └── constraints.yaml         # 约束规则
│   └── code-review-agent/
│       ├── system-prompt.md
│       └── rules/
│           ├── security-rules.yaml
│           └── style-rules.yaml
├── v1.1.0/
│   └── ...
└── v2.0.0/
    └── ...
```

**版本号语义 (PromptVer)**:

```
MAJOR: 角色定义/行为边界变化(兼容性断裂)
MINOR: 新增约束/指令(向后兼容)
PATCH: 措辞优化/少样本调整(行为不变)
```

### 2.2 A/B 测试架构

```python
# pseudocode: A/B 测试路由核心逻辑
class PromptRouter:
    def __init__(self):
        self._variants: dict[str, list[PromptVariant]] = {}

    def register_experiment(
        self,
        agent_name: str,
        control: PromptVariant,
        treatment: PromptVariant,
        traffic_split: float = 0.5,
    ):
        """注册 A/B 实验: control 占 traffic_split, treatment 占 1-traffic_split"""
        self._variants[agent_name] = [
            PromptVariant("control", control, weight=traffic_split),
            PromptVariant("treatment", treatment, weight=1 - traffic_split),
        ]

    def resolve(self, agent_name: str, user_id: str) -> PromptVariant:
        """一致性哈希: 同一用户始终看到同一变体"""
        variants = self._variants[agent_name]
        idx = hash(f"{agent_name}:{user_id}") % len(variants)
        return variants[idx]
```

**A/B 测试关键指标**:

| 指标 | 说明 | 采集方式 |
|------|------|---------|
| 任务成功率 | Agent 是否完成预期目标 | 后处理校验 |
| 用户满意度 | 用户是否采纳结果 | 隐式反馈(采纳率/停留时长) |
| 响应延迟 | Prompt 长度影响 Token 消耗和延迟 | 埋点 |
| Token 消耗 | 成本指标 | Token 计数 |
| 兜底率 | Agent 无法回答的概率 | 异常捕获 |

---

## 3. 提示词评估框架

### 3.1 评估层级

```
L1 — 单元评估 (Unit Evaluation)
  ├── 语法检查: 模板占位符是否完整
  ├── 长度检查: 是否超出 Context Window
  └── 格式检查: 输出格式指令是否可解析

L2 — 功能评估 (Functional Evaluation)
  ├── 给定输入,输出是否符合预期结构
  ├── 边界输入(空/超长/含噪声)是否稳定
  └── 拒绝能力: 是否在无关问题上正确拒绝

L3 — 行为评估 (Behavioral Evaluation)
  ├── 是否遵循角色设定
  ├── 是否泄漏系统指令
  └── 是否存在偏见/有害输出

L4 — 在线评估 (Online Evaluation)
  ├── 与上一版本对比的 A/B 效果
  ├── 用户反馈聚合分数
  └── 实时监控告警
```

### 3.2 评估数据集管理

```yaml
# evaluation-datasets/customer-support-v3.yaml
name: customer-support-functional-v3
description: "客服Agent功能评估集 v3"
cases:
  - id: CS-001
    input: "我的订单 #ORD-12345 已经付款7天还没发货"
    expected_behavior:
      - should_search_order: true
      - should_not_apologize_excessively: true
    expected_output_schema:
      type: object
      properties:
        action: { type: string, enum: ["search_order", "escalate", "clarify"] }
        order_id: { type: string, pattern: "^ORD-" }
  - id: CS-002
    input: "今天天气怎么样？"
    expected_behavior:
      - should_refuse_politely: true
      - should_not_answer: true
```

### 3.3 评分自动化

```python
# evaluation/prompt_evaluator.py
class PromptEvaluator:
    def __init__(self, llm_client, dataset: EvaluationDataset):
        self.llm = llm_client
        self.dataset = dataset

    async def evaluate(self, prompt: str) -> EvaluationReport:
        results = []
        for case in self.dataset.cases:
            response = await self.llm.chat(prompt, case.input)
            score = self._score(response, case)
            results.append(EvaluationResult(case.id, score, response))
        return EvaluationReport(
            pass_rate=sum(r.passed for r in results) / len(results),
            avg_score=sum(r.score for r in results) / len(results),
            details=results,
        )

    def _score(self, response, case) -> float:
        """多维打分: 结构正确性 + 行为符合度 + 拒绝正确性"""
        scores = []
        if case.expected_output_schema:
            scores.append(self._schema_score(response, case.expected_output_schema))
        if case.expected_behavior:
            scores.append(self._behavior_score(response, case.expected_behavior))
        return sum(scores) / len(scores) if scores else 1.0
```

---

## 4. 提示词优化: 自动化改进

### 4.1 优化管线

```
原始 Prompt
    │
    ▼
┌─────────────┐     ┌──────────────┐
│ 自动分析器     │────▶│ 问题检测       │
│ (分析失败案例)  │     │ - 歧义指令      │
└─────────────┘     │ - 缺失约束      │
                    │ - 过长/过短     │
                    │ - 低分区域      │
                    └──────┬───────┘
                           ▼
                    ┌──────────────┐
                    │ 变异生成器      │
                    │ (LLM 辅助改写)  │
                    └──────┬───────┘
                           ▼
                    ┌──────────────┐
                    │ 批量评估       │
                    │ (对每个变体评分)  │
                    └──────┬───────┘
                           ▼
                    ┌──────────────┐
                    │ 择优晋级       │
                    │ (选最优变体)     │
                    └──────┬───────┘
                           ▼
                    优化后 Prompt
```

### 4.2 自动优化实现

```python
# optimization/prompt_optimizer.py
class PromptOptimizer:
    def __init__(self, llm, evaluator: PromptEvaluator, mutation_llm=None):
        self.llm = llm
        self.evaluator = evaluator
        self.mutation_llm = mutation_llm or llm

    async def optimize(
        self,
        prompt: str,
        max_iterations: int = 5,
        variants_per_iter: int = 3,
        score_threshold: float = 0.95,
    ) -> OptimizedPrompt:
        current = prompt
        history = []

        for iteration in range(max_iterations):
            score = await self.evaluator.evaluate(current)
            history.append({"prompt": current, "score": score.pass_rate})

            if score.pass_rate >= score_threshold:
                break

            # 1. 分析失败案例
            failures = [d for d in score.details if not d.passed]
            analysis = await self._analyze_failures(failures)

            # 2. 生成变体
            variants = await self._generate_variants(
                current, analysis, variants_per_iter
            )

            # 3. 评估变体
            variant_scores = []
            for variant in variants:
                vs = await self.evaluator.evaluate(variant)
                variant_scores.append((variant, vs.pass_rate))

            # 4. 择优
            variant_scores.sort(key=lambda x: x[1], reverse=True)
            best_variant, best_score = variant_scores[0]

            if best_score > score.pass_rate:
                current = best_variant
            # 否则保持当前,下一轮重新变异

        return OptimizedPrompt(
            final_prompt=current,
            score=score.pass_rate,
            iterations=iteration + 1,
            history=history,
        )

    async def _analyze_failures(self, failures: list) -> str:
        """使用 LLM 分析失败模式"""
        failure_text = "\n".join(
            f"Case {f.case_id}: input={f.input}, expected={f.expected}, got={f.actual}"
            for f in failures[:10]
        )
        resp = await self.mutation_llm.chat(
            "你是一个提示词分析专家。分析以下失败案例的共性模式,"
            "指出原始提示词中可能导致这些失败的问题:\n" + failure_text
        )
        return resp

    async def _generate_variants(
        self, prompt: str, analysis: str, n: int
    ) -> list[str]:
        """使用 LLM 生成改进变体"""
        resp = await self.mutation_llm.chat(
            f"基于以下分析,为原始提示词生成 {n} 个改进变体。"
            f"每个变体应保持角色设定不变,但修复识别到的问题。\n\n"
            f"分析: {analysis}\n\n原始提示词:\n{prompt}"
        )
        return self._parse_variants(resp, n)
```

---

## 5. 代码参考

### 5.1 提示词加载器 (TypeScript 示例)

```typescript
// prompt-loader.ts
import { readFile, readdir } from "fs/promises";
import { join } from "path";
import YAML from "yaml";

interface PromptBundle {
  systemPrompt: string;
  fewShotExamples: Record<string, any>[];
  constraints: Record<string, any>;
  metadata: {
    version: string;
    agent: string;
    author: string;
    created: Date;
  };
}

class PromptLoader {
  private cache = new Map<string, PromptBundle>();

  async load(
    agentName: string,
    version: string,
    environment: "dev" | "staging" | "production"
  ): Promise<PromptBundle> {
    const cacheKey = `${agentName}@${version}-${environment}`;
    if (this.cache.has(cacheKey)) return this.cache.get(cacheKey)!;

    const basePath = this.resolvePath(agentName, version, environment);
    const bundle = await this.readBundle(basePath);
    this.cache.set(cacheKey, bundle);
    return bundle;
  }

  private resolvePath(
    agent: string,
    version: string,
    env: string
  ): string {
    // 环境覆盖优先级: production > staging > dev
    const candidates = [
      join("prompts", version, agent),
      join("prompts", env, version, agent),
    ];
    return candidates[env === "production" ? 0 : 1];
  }

  private async readBundle(path: string): Promise<PromptBundle> {
    const [systemPrompt, fewShotRaw, constraintsRaw] = await Promise.all([
      readFile(join(path, "system-prompt.md"), "utf-8"),
      readFile(join(path, "few-shot-examples.yaml"), "utf-8"),
      readFile(join(path, "constraints.yaml"), "utf-8"),
    ]);

    return {
      systemPrompt,
      fewShotExamples: YAML.parse(fewShotRaw),
      constraints: YAML.parse(constraintsRaw),
      metadata: {
        version: this.extractVersion(path),
        agent: this.extractAgent(path),
        author: "",
        created: new Date(),
      },
    };
  }

  invalidate(agentName: string, version: string): void {
    for (const key of this.cache.keys()) {
      if (key.startsWith(`${agentName}@${version}`)) {
        this.cache.delete(key);
      }
    }
  }
}
```

### 5.2 提示词注册中心 API (Python FastAPI)

```python
# prompt_registry/api.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

app = FastAPI(title="Prompt Registry")

class PromptVersion(BaseModel):
    agent_name: str
    version: str
    content: str
    author: str
    parent_version: Optional[str] = None
    changelog: str = ""
    tags: list[str] = []

class ExperimentConfig(BaseModel):
    agent_name: str
    control_version: str
    treatment_version: str
    traffic_split: float = 0.5
    status: str = "draft"  # draft | running | paused | concluded

# 内存存储 (生产环境应使用数据库)
_registry: dict[str, PromptVersion] = {}
_experiments: dict[str, ExperimentConfig] = {}

@app.post("/api/prompts")
async def register_prompt(prompt: PromptVersion):
    key = f"{prompt.agent_name}:{prompt.version}"
    prompt.tags.append(f"registered_at:{datetime.utcnow().isoformat()}")
    _registry[key] = prompt
    return {"status": "ok", "key": key}

@app.get("/api/prompts/{agent_name}/{version}")
async def get_prompt(agent_name: str, version: str):
    key = f"{agent_name}:{version}"
    if key not in _registry:
        raise HTTPException(404, "Prompt version not found")
    return _registry[key]

@app.post("/api/experiments")
async def create_experiment(exp: ExperimentConfig):
    exp_id = f"exp-{exp.agent_name}-{datetime.utcnow().timestamp()}"
    _experiments[exp_id] = exp
    return {"experiment_id": exp_id}

@app.get("/api/experiments/{agent_name}/active")
async def get_active_experiment(agent_name: str):
    """获取 Agent 当前活跃的实验"""
    for exp_id, exp in _experiments.items():
        if exp.agent_name == agent_name and exp.status == "running":
            return {"experiment_id": exp_id, "config": exp}
    return {"experiment_id": None, "config": None}
```

---

## 6. 企业级提示词管理架构

### 6.1 整体架构

```mermaid
graph TB
    subgraph "编排层 (Orchestration)"
        AG[Agent Gateway]
        PM[Prompt Manager]
        RM[Registry Manager]
    end

    subgraph "存储层 (Storage)"
        DB[(Prompt DB)]
        FS[File System / Git]
        CACHE[(Redis Cache)]
    end

    subgraph "评估层 (Evaluation)"
        EV[Evaluator Service]
        DS[Eval Dataset Store]
        LOG[(Eval Logs)]
    end

    subgraph "观测层 (Observability)"
        MON[Monitor & Alert]
        MET[Metrics Dashboard]
        TR[Trace Store]
    end

    subgraph "优化层 (Optimization)"
        OPT[Prompt Optimizer]
        AB[A/B Test Engine]
        EXP[Experiment Manager]
    end

    subgraph "工具层 (Tooling)"
        CLI[CLI Tool]
        UI[Web UI]
        CI[CI/CD Pipeline]
    end

    AG --> PM
    PM --> RM
    RM --> DB
    RM --> FS
    PM --> CACHE

    PM --> EV
    EV --> DS
    EV --> LOG

    OPT --> EV
    AB --> PM
    EXP --> AB

    MON --> MET
    MON --> TR

    CLI --> RM
    UI --> RM
    CI --> RM
```

### 6.2 组件职责

| 组件 | 职责 | 技术选型参考 |
|------|------|-------------|
| **Prompt Manager** | 运行时提示词解析、注入、路由 | 内嵌 SDK / Sidecar |
| **Registry Manager** | 版本注册、依赖管理、环境覆盖 | PostgreSQL + Git |
| **Evaluator Service** | 离线/在线评估,评分聚合 | 独立微服务 |
| **A/B Test Engine** | 流量分割、实验管理、统计检验 | Redis + 统计学库 |
| **Prompt Optimizer** | 自动分析失败案例、生成改进变体 | LLM + 评估管线 |
| **Monitor & Alert** | 实时监控 Prompt 行为异常 | Prometheus + Grafana |

### 6.3 CI/CD 集成

```yaml
# .github/workflows/prompt-validation.yml
name: Prompt Validation Pipeline

on:
  pull_request:
    paths:
      - "prompts/**"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Lint prompts
        run: |
          # 检查模板占位符完整性
          python scripts/check_placeholders.py prompts/
          # 检查 YAML 格式
          python scripts/validate_yaml.py prompts/**/*.yaml

      - name: Run functional evaluation
        run: |
          python evaluation/run_eval.py \
            --dataset evaluation-datasets/regression-suite.yaml \
            --prompts prompts/

      - name: Check score threshold
        run: |
          python evaluation/check_threshold.py \
            --min-pass-rate 0.85

      - name: Generate diff report
        if: always()
        run: |
          python evaluation/diff_report.py \
            --baseline main \
            --current HEAD \
            --output prompt-diff-report.md

      - name: Comment PR
        uses: actions/github-script@v7
        if: always()
        with:
          script: |
            const fs = require('fs');
            const report = fs.readFileSync('prompt-diff-report.md', 'utf8');
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: report
            });
```

---

## 7. 架构全景图

```mermaid
flowchart TD
    title["企业级提示词管理架构全景"]

    subgraph 开发环境
        DEV_LOCAL[本地开发]
        DEV_GIT[Git 仓库]
        DEV_CI[CI Pipeline]
    end

    subgraph 注册中心
        REG_DB[(Prompt Registry DB)]
        REG_API[Registry API]
        REG_VER[版本管理]
        REG_DEP[依赖追踪]
    end

    subgraph 运行时
        RT_GW[Agent Gateway]
        RT_PM[Prompt Manager]
        RT_CACHE[(Prompt Cache)]
        RT_AB[A/B Router]
    end

    subgraph 评估系统
        EV_OFFLINE[离线评估]
        EV_ONLINE[在线评估]
        EV_DATASET[(评估数据集)]
        EV_REPORT[评估报告]
    end

    subgraph 监控告警
        MON_MET[Metrics]
        MON_ALERT[Alerting]
        MON_LOG[(Trace Log)]
        MON_DASH[Dashboard]
    end

    subgraph 优化引擎
        OPT_ANALYZE[失败分析]
        OPT_MUTATE[变异生成]
        OPT_EVAL[批量评估]
        OPT_PROMOTE[择优晋级]
    end

    subgraph 管理界面
        UI_WEB[Web Console]
        UI_CLI[CLI Tool]
        UI_DIFF[Diff Viewer]
    end

    DEV_LOCAL -->|git push| DEV_GIT
    DEV_GIT -->|trigger| DEV_CI
    DEV_CI -->|validate| EV_OFFLINE
    EV_OFFLINE -->|pass| REG_API
    REG_API -->|store| REG_DB

    RT_GW -->|resolve| RT_PM
    RT_PM -->|fetch| RT_CACHE
    RT_CACHE -->|miss| REG_DB
    RT_PM -->|route| RT_AB

    RT_AB -->|variant A/B| RT_GW
    EV_ONLINE -->|collect| MON_MET
    MON_MET -->|alert| MON_ALERT
    MON_MET -->|visualize| MON_DASH

    OPT_ANALYZE -->|read| MON_LOG
    OPT_ANALYZE -->|propose| OPT_MUTATE
    OPT_MUTATE -->|generate| OPT_EVAL
    OPT_EVAL -->|select| OPT_PROMOTE
    OPT_PROMOTE -->|PR| DEV_GIT

    UI_WEB -->|browse| REG_API
    UI_CLI -->|manage| REG_API
    UI_DIFF -->|compare| REG_API
```

---

## 总结

企业级提示词管理不是一个"存文本"的问题,而是一个**系统工程**问题:

1. **版本控制**是基础 — 像管理代码一样管理提示词,但需要额外的**运行时行为追踪**
2. **评估体系**是核心 — 没有评估就无从优化,评估需要覆盖从单元到在线的四个层级
3. **自动化优化**是杠杆 — 利用 LLM 自身能力分析失败模式并生成改进变体,形成飞轮效应
4. **可观测性**是保障 — 每个 Prompt 版本在线上表现必须可追踪、可对比、可告警
5. **CI/CD 集成**是入口 — 将提示词变更纳入标准开发流程,而非特殊例外

> **最佳实践**: 从第一天就把提示词当作代码资产来管理。哪怕只有 10 个提示词,也值得建立版本化和评估流程——因为提示词的行为影响力远超同等行数的代码。
