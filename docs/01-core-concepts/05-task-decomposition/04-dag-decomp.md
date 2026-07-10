# 方案三: DAG 分解 (有向无环图)

## 1. 什么是 DAG 分解

DAG（Directed Acyclic Graph，有向无环图）分解是一种**以依赖关系为核心**的任务拆分策略。它不再假设任务必须顺序执行或严格分层，而是将子任务建模为图中的节点，将任务间的依赖关系建模为有向边，最终形成一个**有向无环图**。

**核心思想**：任务之间存在"先决条件"关系——某些任务必须在其他任务完成后才能开始，但**没有依赖关系的任务可以并行执行**。

```
     [数据采集] ──→ [数据清洗] ──→ [特征工程] ──→ [模型训练]
          │                                              │
          │                                              │
          └──→ [标签生成] ────────────────→ [模型评估] ←─┘
                                               │
                                               ↓
                                          [报告生成]
```

在上图中：
- `数据采集` 是起点，没有前置依赖
- `数据清洗` 依赖 `数据采集` 完成
- `标签生成` 也依赖 `数据采集`，所以它可以与 `数据清洗` **并行执行**
- `特征工程` 依赖 `数据清洗`
- `模型训练` 同时依赖 `特征工程` 和 `标签生成`
- `模型评估` 依赖 `模型训练`
- `报告生成` 依赖 `模型评估`

## 2. 为什么需要 DAG：当线性/树状分解不够用

### 2.1 线性分解的局限

线性分解要求任务严格串行：A → B → C → D。但现实中的复杂任务往往存在**部分并行**的可能：

```
# 线性分解（低效）
爬取网页A → 爬取网页B → 解析A → 解析B → 合并结果

# DAG 分解（高效）
爬取网页A ──→ 解析A ──┐
                       ├──→ 合并结果
爬取网页B ──→ 解析B ──┘
```

### 2.2 树状分解的局限

树状分解假设父子层级关系，但实际任务中**依赖关系可能跨越层级和分支**：

```
# 树状分解的假设：子任务只依赖父任务
          [主任务]
         /        \
   [数据获取]    [模型训练]
    /      \         |
[爬虫A]  [爬虫B]  [训练]    ← 训练依赖爬虫A和B的结果，但树结构无法表达跨分支依赖

# DAG 分解的表达力：依赖可以任意连接
[爬虫A] ──→ [训练] ←── [爬虫B]
  │                    │
  └──→ [合并] ←───────┘
```

### 2.3 DAG 的核心优势

| 维度 | 线性分解 | 树状分解 | DAG 分解 |
|------|---------|---------|---------|
| 执行顺序 | 严格串行 | 父子串行，兄弟可并行 | 按拓扑序执行，无依赖则并行 |
| 依赖表达 | 隐式（前后步骤） | 隐式（父子层级） | 显式（有向边） |
| 并行度 | 无 | 同层兄弟节点 | 任意无依赖节点 |
| 灵活性 | 低 | 中 | 高 |
| 复杂度 | 低 | 中 | 高 |

## 3. 实现：依赖图与拓扑排序

### 3.1 数据结构

DAG 的核心数据结构包含**节点**和**边**两个部分：

```python
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Set
from enum import Enum
import queue


class TaskStatus(Enum):
    PENDING = "pending"
    READY = "ready"      # 所有前置依赖已完成，可执行
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


@dataclass
class TaskNode:
    """DAG 中的任务节点"""
    task_id: str
    description: str
    handler: Optional[callable] = None
    dependencies: List[str] = field(default_factory=list)  # 前置任务 ID 列表
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_dependency(self, task_id: str):
        self.dependencies.append(task_id)
```

### 3.2 任务图容器

```python
class TaskGraph:
    """管理任务 DAG 的容器"""

    def __init__(self):
        self.nodes: Dict[str, TaskNode] = {}
        self._adjacency: Dict[str, List[str]] = {}  # 正向邻接表
        self._in_degree: Dict[str, int] = {}         # 入度表

    def add_node(self, node: TaskNode) -> "TaskGraph":
        """添加节点"""
        self.nodes[node.task_id] = node
        self._adjacency[node.task_id] = []
        self._in_degree[node.task_id] = 0
        return self

    def add_edge(self, from_id: str, to_id: str) -> "TaskGraph":
        """
        添加依赖边: from -> to 表示 to 依赖 from
        即 from 必须先执行，to 才能开始
        """
        if from_id not in self.nodes or to_id not in self.nodes:
            raise ValueError(f"节点不存在: {from_id} -> {to_id}")

        # 检测是否会形成环（DFS）
        if self._would_create_cycle(from_id, to_id):
            raise ValueError(f"添加边 {from_id} -> {to_id} 会形成环！")

        self._adjacency[from_id].append(to_id)
        self._in_degree[to_id] += 1
        return self

    def _would_create_cycle(self, from_id: str, to_id: str) -> bool:
        """检测从 to_id 出发是否能到达 from_id（即是否会形成环）"""
        visited: Set[str] = set()
        stack: List[str] = [to_id]

        while stack:
            current = stack.pop()
            if current == from_id:
                return True
            if current in visited:
                continue
            visited.add(current)
            stack.extend(self._adjacency.get(current, []))

        return False

    def topological_sort(self) -> List[str]:
        """
        拓扑排序，返回任务 ID 列表（按执行顺序）
        使用 Kahn 算法
        """
        in_degree = dict(self._in_degree)
        ready = queue.Queue()

        # 入度为 0 的节点先入队
        for task_id, degree in in_degree.items():
            if degree == 0:
                ready.put(task_id)

        result: List[str] = []

        while not ready.empty():
            task_id = ready.get()
            result.append(task_id)

            for neighbor in self._adjacency[task_id]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    ready.put(neighbor)

        if len(result) != len(self.nodes):
            raise ValueError("图中存在环，无法进行拓扑排序！")

        return result

    def get_ready_tasks(self, completed: Set[str]) -> List[str]:
        """
        获取当前可执行的任务：
        所有前置依赖已完成，且自身尚未执行的任务
        """
        ready = []
        for task_id, node in self.nodes.items():
            if node.status in (TaskStatus.SUCCESS, TaskStatus.RUNNING):
                continue
            if node.status == TaskStatus.FAILED:
                continue
            # 检查所有前置依赖是否已完成
            all_done = all(
                dep in completed
                for dep in node.dependencies
            )
            if all_done:
                ready.append(task_id)
        return ready
```

### 3.3 环检测

DAG 的核心约束是**无环**。添加边时必须检测是否会导致环：

```python
# 环检测示例
graph = TaskGraph()

graph.add_node(TaskNode("A", "任务A"))
graph.add_node(TaskNode("B", "任务B"))
graph.add_node(TaskNode("C", "任务C"))

graph.add_edge("A", "B")  # A -> B
graph.add_edge("B", "C")  # B -> C

# 尝试添加 C -> A 会形成 A -> B -> C -> A 的环
try:
    graph.add_edge("C", "A")
except ValueError as e:
    print(e)  # 输出: 添加边 C -> A 会形成环！
```

## 4. 并行执行引擎

### 4.1 使用线程池并行执行就绪任务

```python
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Set, Callable


class DAGExecutor:
    """DAG 并行执行引擎"""

    def __init__(
        self,
        graph: TaskGraph,
        max_workers: int = 4,
        on_task_complete: Optional[Callable] = None,
    ):
        self.graph = graph
        self.max_workers = max_workers
        self.on_task_complete = on_task_complete
        self.completed: Set[str] = set()
        self.failed: Set[str] = set()
        self._lock = threading.Lock()

    def execute(self) -> Dict[str, Any]:
        """
        执行整个 DAG：
        1. 拓扑排序确定总顺序
        2. 就绪队列驱动执行
        3. 并行执行无依赖的任务
        """
        # 先验证拓扑排序（确保无环）
        topo_order = self.graph.topological_sort()
        print(f"拓扑序: {topo_order}")

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            while len(self.completed) + len(self.failed) < len(self.graph.nodes):
                # 获取当前可执行的任务
                with self._lock:
                    ready_tasks = self.graph.get_ready_tasks(self.completed)

                if not ready_tasks:
                    # 没有就绪任务但还有任务未完成，说明有死锁或所有剩余任务被阻塞
                    pending = [
                        tid for tid in self.graph.nodes
                        if tid not in self.completed and tid not in self.failed
                    ]
                    if pending:
                        print(f"死锁检测: 剩余任务 {pending} 无法就绪")
                    break

                # 提交就绪任务到线程池
                futures = {}
                for task_id in ready_tasks:
                    node = self.graph.nodes[task_id]
                    node.status = TaskStatus.READY
                    future = executor.submit(self._execute_task, task_id)
                    futures[future] = task_id

                # 等待本轮提交的任务完成
                for future in as_completed(futures):
                    task_id = futures[future]
                    try:
                        future.result()
                        with self._lock:
                            self.completed.add(task_id)
                        if self.on_task_complete:
                            self.on_task_complete(task_id, True)
                    except Exception as e:
                        with self._lock:
                            self.failed.add(task_id)
                        if self.on_task_complete:
                            self.on_task_complete(task_id, False)

        # 汇总结果
        results = {}
        for task_id, node in self.graph.nodes.items():
            results[task_id] = {
                "status": node.status.value,
                "result": node.result,
                "error": node.error,
            }
        return results

    def _execute_task(self, task_id: str):
        """执行单个任务"""
        node = self.graph.nodes[task_id]
        node.status = TaskStatus.RUNNING
        print(f"[开始] {task_id}: {node.description}")

        try:
            if node.handler:
                node.result = node.handler()
            node.status = TaskStatus.SUCCESS
            print(f"[完成] {task_id}: {node.description}")
        except Exception as e:
            node.status = TaskStatus.FAILED
            node.error = str(e)
            print(f"[失败] {task_id}: {node.description} - {e}")
            raise
```

### 4.2 完整示例

```python
import time

def build_example_graph() -> TaskGraph:
    """构建一个网页抓取与分析的 DAG 示例"""
    graph = TaskGraph()

    # 1. 定义任务处理函数
    def crawl_site_a():
        time.sleep(1)
        return {"url": "site_a", "html": "<html>A</html>"}

    def crawl_site_b():
        time.sleep(1)
        return {"url": "site_b", "html": "<html>B</html>"}

    def parse_a(html_data: dict):
        time.sleep(0.5)
        return {"source": "A", "title": "Page A Title"}

    def parse_b(html_data: dict):
        time.sleep(0.5)
        return {"source": "B", "title": "Page B Title"}

    def merge(data_a: dict, data_b: dict):
        time.sleep(0.3)
        return {
            "merged": True,
            "pages": [data_a, data_b],
            "total": 2,
        }

    def generate_report(merged_data: dict):
        time.sleep(0.5)
        return f"Report: found {merged_data['total']} pages"

    # 2. 创建节点（注意：handler 暂时不绑定有依赖的参数）
    a = TaskNode("crawl_A", "爬取网站 A", handler=crawl_site_a)
    b = TaskNode("crawl_B", "爬取网站 B", handler=crawl_site_b)
    p_a = TaskNode("parse_A", "解析 A 的 HTML")
    p_b = TaskNode("parse_B", "解析 B 的 HTML")
    m = TaskNode("merge", "合并解析结果")
    r = TaskNode("report", "生成报告")

    # 3. 添加到图
    graph.add_node(a).add_node(b).add_node(p_a).add_node(p_b).add_node(m).add_node(r)

    # 4. 建立依赖关系
    graph.add_edge("crawl_A", "parse_A")  # 解析 A 依赖爬取 A
    graph.add_edge("crawl_B", "parse_B")  # 解析 B 依赖爬取 B
    graph.add_edge("parse_A", "merge")    # 合并依赖解析 A
    graph.add_edge("parse_B", "merge")    # 合并依赖解析 B
    graph.add_edge("merge", "report")     # 报告依赖合并

    return graph


# 执行
graph = build_example_graph()
executor = DAGExecutor(graph, max_workers=4)
results = executor.execute()

print("\n执行结果:")
for task_id, info in results.items():
    status = info["status"]
    icon = "✓" if status == "success" else "✗"
    print(f"  {icon} {task_id}: {status}")
```

执行过程示意：

```
时间轴 →
┌──────────┐   ┌──────────┐
│ crawl_A  │   │ crawl_B  │    ← 并行执行（无依赖）
└─────┬────┘   └─────┬────┘
      │              │
      ↓              ↓
┌──────────┐   ┌──────────┐
│ parse_A  │   │ parse_B  │    ← 并行执行（依赖各自爬取完成）
└─────┬────┘   └─────┬────┘
      │              │
      └──────┬───────┘
             ↓
       ┌─────────┐
       │  merge  │            ← 等待两个解析都完成
       └────┬────┘
            ↓
       ┌──────────┐
       │  report  │            ← 串行
       └──────────┘
```

## 5. 并行执行原理

### 5.1 就绪队列驱动

DAG 的执行不是简单地按拓扑排序顺序逐个执行，而是**事件驱动**的：

```
1. 初始状态: 入度为 0 的节点进入就绪队列
2. 从就绪队列取出所有节点 → 并行执行
3. 节点完成后，更新其后继节点的入度
4. 入度变为 0 的节点进入就绪队列
5. 重复 2-4，直到所有节点执行完毕
```

### 5.2 并行度控制

通过 `max_workers` 参数控制最大并行度：

```python
# 串行执行（等效于线性分解）
executor = DAGExecutor(graph, max_workers=1)

# 完全并行（有多少 CPU 用多少）
import os
executor = DAGExecutor(graph, max_workers=os.cpu_count())

# 限制并行度（避免资源耗尽）
executor = DAGExecutor(graph, max_workers=4)
```

### 5.3 关键路径

DAG 中耗时最长的路径称为**关键路径**（Critical Path），它决定了整个任务的完成时间：

```
任务:       A(2s) → B(1s) → C(3s) → D(1s)
并行任务:   E(2s) ──────→ F(1s) ──→ G(2s)

关键路径: A → B → C → D = 2+1+3+1 = 7s
总时间:   7s（受关键路径限制，非关键路径的并行任务在等待中完成）
```

优化关键路径是 DAG 调度优化的核心目标。

## 6. 优势

| 优势 | 说明 |
|------|------|
| **最优并行度** | 任意两个无依赖关系的任务都可以并行执行，理论上达到最大并行度 |
| **依赖关系清晰** | 显式的有向边让依赖关系一目了然，不存在隐式依赖或跨层级依赖 |
| **拓扑有序** | 通过拓扑排序确保执行顺序正确，不会出现"先执行后置任务"的错误 |
| **环检测** | 构建阶段即可检测循环依赖，避免运行时死锁 |
| **容错性好** | 某个任务失败后，仅影响依赖它的下游任务，不阻塞无关任务 |
| **进度可预测** | 关键路径分析可准确预估整个任务的完成时间 |
| **易于增量构建** | 可以动态向图中添加新节点和边（只要不破坏无环性） |

## 7. 劣势

| 劣势 | 说明 |
|------|------|
| **实现复杂** | 需要管理图的构建、拓扑排序、环检测、就绪队列、线程池等 |
| **调试困难** | 并行执行导致日志交错，问题定位比线性/树状分解困难 |
| **死锁风险** | 依赖关系设计不当可能导致所有任务互相等待（虽然 DAG 无环，但运行时资源竞争可能导致活锁） |
| **资源竞争** | 并行任务可能竞争同一资源（数据库连接、文件锁等），需要额外的同步机制 |
| **拆分成** | 构建高质量的 DAG 需要对任务领域有深入理解，拆分不当会导致并行度不足 |
| **动态调整困难** | 运行时动态修改 DAG 结构比线性/树状分解复杂得多 |
| **状态管理复杂** | 每个节点的状态、中间结果、错误信息都需要精细管理 |

## 8. 适用场景

### 8.1 数据处理流水线

```python
# ETL 任务 DAG
etl_graph = TaskGraph()
etl_graph.add_node(TaskNode("extract_orders", "抽取订单数据", handler=extract_orders))
etl_graph.add_node(TaskNode("extract_users", "抽取用户数据", handler=extract_users))
etl_graph.add_node(TaskNode("extract_products", "抽取产品数据", handler=extract_products))
etl_graph.add_node(TaskNode("clean_orders", "清洗订单数据"))
etl_graph.add_node(TaskNode("clean_users", "清洗用户数据"))
etl_graph.add_node(TaskNode("clean_products", "清洗产品数据"))
etl_graph.add_node(TaskNode("join_order_user", "关联订单和用户"))
etl_graph.add_node(TaskNode("join_order_product", "关联订单和产品"))
etl_graph.add_node(TaskNode("load_to_dw", "加载到数据仓库"))

etl_graph.add_edge("extract_orders", "clean_orders")
etl_graph.add_edge("extract_users", "clean_users")
etl_graph.add_edge("extract_products", "clean_products")
etl_graph.add_edge("clean_orders", "join_order_user")
etl_graph.add_edge("clean_users", "join_order_user")
etl_graph.add_edge("clean_orders", "join_order_product")
etl_graph.add_edge("clean_products", "join_order_product")
etl_graph.add_edge("join_order_user", "load_to_dw")
etl_graph.add_edge("join_order_product", "load_to_dw")
```

### 8.2 CI/CD 流水线

- 代码检查（lint、type check、security scan）可并行
- 单元测试在各检查通过后并行执行
- 集成测试依赖所有单元测试通过
- 构建和部署依赖测试全部通过

### 8.3 多 Agent 协作

```python
# 多个 Agent 协作完成任务
research_agent = TaskNode("research", "研究 Agent：收集资料")
write_agent = TaskNode("write", "写作 Agent：撰写初稿")
review_agent = TaskNode("review", "审阅 Agent：检查质量")
illustrate_agent = TaskNode("illustrate", "插图 Agent：生成图表")
format_agent = TaskNode("format", "排版 Agent：最终格式化")

research_agent.add_dependency([])
write_agent.add_dependency(["research"])
illustrate_agent.add_dependency(["research"])  # 写作和插图可并行
review_agent.add_dependency(["write"])
format_agent.add_dependency(["review", "illustrate"])
```

### 8.4 大规模并行计算

- MapReduce 模式的多个 Map 任务可完全并行
- Shuffle 阶段依赖所有 Map 完成
- Reduce 阶段依赖 Shuffle 完成

### 8.5 适用判断矩阵

| 判断条件 | 适合 DAG 分解 | 不适合 DAG 分解 |
|----------|-------------|----------------|
| 任务数量 | 10-1000+ 个节点 | 少于 5 个节点 |
| 依赖关系 | 多对多复杂依赖 | 简单线性或树状依赖 |
| 并行需求 | 高（需充分利用并行资源） | 低（串行即可） |
| 变更频率 | 低到中（结构相对稳定） | 高（频繁修改依赖关系） |
| 团队能力 | 有分布式/并行编程经验 | 初级开发团队 |

## 9. 与其他方案的对比

| 维度 | 线性分解 | 树状分解 | DAG 分解 |
|------|---------|---------|---------|
| 并行能力 | 无 | 同层兄弟 | 任意无依赖节点 |
| 依赖表达 | 隐式（顺序） | 隐式（父子） | 显式（有向边） |
| 实现复杂度 | 低 | 中 | 高 |
| 调试难度 | 低 | 中 | 高 |
| 灵活性 | 低 | 中 | 高 |
| 扩展性 | 差 | 中 | 好 |
| 适合任务数 | <10 | 10-100 | 10-1000+ |
| 关键路径分析 | 不适用 | 部分适用 | 完全适用 |

## 总结

DAG 分解是任务拆解中**表达能力最强**的方案。它通过有向无环图显式建模任务间的依赖关系，结合拓扑排序和并行执行引擎，实现了理论上的最优并行度。

DAG 的核心价值在于：
1. **依赖显式化**：将隐式的"顺序"和"层级"关系转化为显式的有向边，消除了歧义
2. **并行最大化**：自动识别可并行执行的任务，不浪费任何并行机会
3. **调度最优化**：通过关键路径分析，可以精确预估完成时间和识别瓶颈

然而，DAG 分解的**实现复杂度**也是三种方案中最高的。它适合任务数量较多（10个以上）、依赖关系复杂、对执行效率有较高要求的场景。对于简单的 3-5 个步骤的任务，线性分解或树状分解可能是更务实的选择。

> **何时选择 DAG 分解**：当你的任务之间存在"某些事情必须在另一些事情之后做，但又不要求所有事情都串行"的复杂依赖关系时，DAG 分解就是最优解。典型的标志是：你能画出任务之间的依赖关系图，且图中存在多条路径可以并行推进。
