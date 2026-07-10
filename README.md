# Agent In Action

> AI Agent 企业级落地实践指南 —— 从原理到代码，从概念到生产。

## 这是什么？

这是一个专注于 **AI Agent 企业级落地实践** 的知识站点。不同于泛泛的概念介绍，这里每篇文章都配有**可运行的 Python 代码**，让你不仅能理解原理，还能亲手运行、调试、观察效果。

## 内容体系

```
🧠 核心概念     →  上下文管理 / 工具调用 / 记忆管理 / 任务拆分
🤖 Agent 模式   →  单 Agent / 多 Agent 协作 / 编排模式
🏢 企业实践     →  文档问答 / 代码助手 / 客服系统 / 数据分析
⚙️ 工程化       →  可观测性 / 评估 / 成本优化 / 安全 / 部署
🚀 进阶         →  微调 / 自定义框架 / 前沿模式
```

## 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/yourname/agent-in-action.git
cd agent-in-action

# 2. 安装依赖
pip install -e ".[dev,code]"

# 3. 启动本地站点
mkdocs serve

# 4. 浏览器打开 http://localhost:8000
```

## 运行代码示例

```bash
# 每个章节都有对应的可运行代码
python code/01-core-concepts/02-context-management/01-basic-concat.py
python code/01-core-concepts/02-context-management/02-sliding-window.py
```

## 项目结构

```
agent-in-action/
├── docs/                    # Markdown 源文件
│   ├── 01-core-concepts/    # 核心概念
│   ├── 02-agent-patterns/   # Agent 模式
│   ├── 03-enterprise-practice/  # 企业实践
│   ├── 04-engineering/      # 工程化
│   └── 05-advanced/         # 进阶
├── code/                    # 可运行的 Python 代码
├── notebooks/               # Jupyter Notebooks
├── mkdocs.yml               # 站点配置
└── pyproject.toml            # 项目依赖
```

## License

MIT
