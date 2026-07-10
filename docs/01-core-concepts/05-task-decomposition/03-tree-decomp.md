# 方案二: 树状分解 (分层拆分)

## 1. 什么是树状分解

树状分解（Tree Decomposition）是一种**分层拆分**策略，将主任务递归地分解为多个层级的子任务，最终形成一棵**任务树**。

其核心思想是：

- **根节点**：代表最顶层的主任务（Goal）
- **中间节点**：代表不同层级的子任务（Sub-task）
- **叶节点**：代表可直接执行的原子任务（Atomic Task）

每一层的子任务是对父任务的**细化与拆分**，父任务的完成依赖于所有子任务的完成。这种结构与编程中的**分治思想**（Divide and Conquer）高度一致。

```
                      [主任务]
                     /    |    \
                 [子1]  [子2]  [子3]
                 /  \         /  |  \
             [孙1][孙2]   [孙4][孙5][孙6]
```

## 2. 自顶向下：递归分解

树状分解采用**自顶向下（Top-down）** 的分解方式：

1. **定义主任务**：明确最终要达成的目标
2. **第一层分解**：将主任务拆分为若干关键子任务
3. **递归分解**：对每个子任务继续拆分，直到子任务足够小、可被单个步骤执行
4. **停止条件**：子任务的粒度适合直接交给一个 Agent 或一个函数调用完成

分解时需遵循的原则：

| 原则 | 说明 |
|------|------|
| **MECE** | 子任务之间相互独立，不重叠 |
| **可验证** | 每个子任务都有明确的完成标准 |
| **适度粒度** | 不拆分过细（增加协调成本），也不拆分过粗（难以执行） |

## 3. 实现：任务树

任务树的数据结构通常如下：

```python
from typing import List, Optional, Callable

class TaskNode:
    """任务树节点"""

    def __init__(
        self,
        name: str,
        description: str,
        handler: Optional[Callable] = None,
        children: Optional[List["TaskNode"]] = None,
    ):
        self.name = name
        self.description = description
        self.handler = handler  # 叶节点可执行函数
        self.children = children or []
        self.status = "pending"  # pending | running | done | failed
        self.result = None

    def is_leaf(self) -> bool:
        return len(self.children) == 0

    def add_child(self, child: "TaskNode"):
        self.children.append(child)


class TaskTreeExecutor:
    """任务树执行器 — 后序遍历（先子后父）"""

    def __init__(self, root: TaskNode):
        self.root = root

    def execute(self, node: Optional[TaskNode] = None) -> bool:
        node = node or self.root
        print(f"[执行] {node.name}")

        # 先执行所有子任务
        for child in node.children:
            node.status = "running"
            success = self.execute(child)
            if not success:
                node.status = "failed"
                return False

        # 叶节点执行实际逻辑
        if node.is_leaf() and node.handler:
            node.status = "running"
            try:
                node.result = node.handler()
                node.status = "done"
                print(f"[完成] {node.name}")
                return True
            except Exception as e:
                node.status = "failed"
                print(f"[失败] {node.name}: {e}")
                return False

        # 中间节点：所有子任务完成即完成
        node.status = "done"
        return True
```

## 4. 代码参考

### 4.1 简单示例：撰写研究报告

```python
def task_research_report():
    # 1. 定义叶节点处理函数
    def gather_data():
        return {"sources": ["paper1", "paper2"]}

    def analyze():
        return {"insights": ["key_finding_1", "key_finding_2"]}

    def write_intro():
        return "## Introduction\\n..."

    def write_method():
        return "## Method\\n..."

    def write_conclusion():
        return "## Conclusion\\n..."

    def format_report():
        return "# Final Report\\n..."

    # 2. 构建任务树
    root = TaskNode("撰写研究报告", "完成一份完整的研究报告")

    research = TaskNode("研究工作", "收集和分析数据")
    research.add_child(TaskNode("收集数据", "从公开数据源获取", handler=gather_data))
    research.add_child(TaskNode("分析数据", "对数据进行统计分析", handler=analyze))
    root.add_child(research)

    writing = TaskNode("撰写内容", "撰写报告各章节")
    writing.add_child(TaskNode("引言", "撰写引言部分", handler=write_intro))
    writing.add_child(TaskNode("方法", "撰写方法部分", handler=write_method))
    writing.add_child(TaskNode("结论", "撰写结论部分", handler=write_conclusion))
    root.add_child(writing)

    formatting = TaskNode("格式化", "统一排版和格式")
    formatting.add_child(TaskNode("排版报告", "转换为最终格式", handler=format_report))
    root.add_child(formatting)

    # 3. 执行
    executor = TaskTreeExecutor(root)
    executor.execute()
```

### 4.2 Agent 框架中的任务树

在 Agent 系统中，任务树通常配合 LLM 动态生成：

```python
class LLMTaskDecomposer:
    """使用 LLM 动态生成任务树"""

    def __init__(self, llm_client):
        self.llm = llm_client

    def decompose(self, main_task: str, max_depth: int = 3) -> TaskNode:
        """递归调用 LLM 生成任务树"""
        root = TaskNode(main_task, main_task)
        self._build_tree(root, depth=0, max_depth=max_depth)
        return root

    def _build_tree(self, node: TaskNode, depth: int, max_depth: int):
        if depth >= max_depth:
            return  # 达到最大深度，停止分解

        prompt = (
            f"任务: {node.description}\\n"
            f"请将其拆分为 2-4 个更具体的子任务，"
            f"每个子任务用一句话描述。\\n"
            f"当前深度: {depth}/{max_depth}"
        )
        sub_tasks = self.llm.chat(prompt)  # 调用 LLM 获取子任务列表

        for task_desc in sub_tasks:
            child = TaskNode(task_desc[:20], task_desc)
            node.add_child(child)
            self._build_tree(child, depth + 1, max_depth)
```

## 5. 优点

| 优点 | 说明 |
|------|------|
| **结构自然** | 符合人类认知习惯，先想大问题再拆小问题 |
| **子任务可管理** | 每个节点粒度适中，易于理解和执行 |
| **依赖清晰** | 父子关系天然表达了任务间的依赖顺序 |
| **可并行执行** | 同一层的兄弟节点互不依赖时，可并行处理 |
| **进度可视** | 树状结构便于可视化展示整体进度 |
| **容错性好** | 某个分支失败不影响其他分支的执行结果 |

## 6. 缺点

| 缺点 | 说明 |
|------|------|
| **协调开销大** | 层次越多，跨层协调和通信成本越高 |
| **分解质量依赖设计者** | 不好的分解会导致子任务耦合或遗漏 |
| **灵活性不足** | 树结构一旦确定，动态调整成本较高 |
| **过度拆分风险** | 容易拆得过细，导致管理成本超过执行收益 |
| **中间结果传递复杂** | 子任务的结果需要逐层向上合并，路径长 |

## 7. 适用场景

树状分解最适合以下场景：

### 7.1 复杂项目

- **软件开发**：将系统拆分为模块 → 子模块 → 功能点
- **工程建造**：项目 → 阶段 → 工序 → 操作
- **产品设计**：产品 → 功能 → 特性 → 任务

### 7.2 多步骤研究

- **学术研究**：研究问题 → 文献综述 → 实验设计 → 数据分析 → 论文撰写
- **市场调研**：调研目标 → 数据收集 → 数据清洗 → 分析建模 → 报告输出
- **竞品分析**：确定竞品 → 维度定义 → 信息收集 → 对比评估 → 结论输出

### 7.3 组织管理

- **OKR 分解**：公司 OKR → 部门 OKR → 个人 OKR → 具体 Action
- **项目管理**：项目里程碑 → 迭代计划 → 任务分配 → 每日执行

### 7.4 知识体系构建

- **学习路径**：领域 → 模块 → 章节 → 知识点
- **文档体系**：文档集 → 手册 → 章节 → 段落

### 7.5 适用判断矩阵

| 判断条件 | 适合树状分解 | 不适合树状分解 |
|----------|-------------|---------------|
| 任务结构 | 层次分明，可分层 | 扁平或网状结构 |
| 依赖关系 | 父/子单向依赖 | 多向复杂依赖 |
| 任务数量 | 10-100 个节点 | 超过 1000 个节点 |
| 变更频率 | 低（结构稳定） | 高（频繁调整） |
| 团队规模 | 多人协作 | 单人执行 |

## 总结

树状分解是任务分解中最经典、最直观的策略。它通过**自顶向下的递归拆分**，将复杂问题逐步细化为可执行的原子任务。虽然存在协调开销和灵活性不足的问题，但在结构清晰、层次分明的场景中，树状分解依然是**首选方案**。结合 LLM 动态生成任务树的能力，可以进一步降低分解成本，提升 Agent 处理复杂任务的效率。
