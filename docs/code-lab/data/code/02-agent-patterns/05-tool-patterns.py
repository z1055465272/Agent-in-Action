#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工具使用模式 (Tool Pattern) - 工具选择、链式调用、并行调用、条件选择

本示例演示了四种工具使用策略：
  1. 工具选择（Tool Selection）：根据任务从工具集中选择最合适的工具
  2. 工具链（Tool Chaining）：多个工具串联使用，前一个输出作为后一个输入
  3. 并行调用（Parallel Tool Use）：同时调用多个独立工具，合并结果
  4. 条件选择（Conditional Selection）：根据中间结果动态决定下一步工具

运行方式：
  PYTHONIOENCODING=utf-8 python 05-tool-patterns.py
"""

import time
import json
import threading
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 工具定义
# ============================================================

@dataclass
class Tool:
    """工具定义"""
    name: str
    description: str
    category: str  # search / compute / transform / analyze
    fn: callable


# ---- 工具实现 ----

def tool_web_search(query: str) -> str:
    """搜索工具：模拟网络搜索"""
    time.sleep(0.4)
    db = {"北京人口": "北京2025年常住人口约2188.6万", "上海人口": "上海2025年常住人口约2475.8万", "AI 2026": "2026年AI市场规模预计突破8000亿美元"}
    for key, value in db.items():
        if key in query:
            return value
    return f"【搜索结果】关于「{query}」的搜索结果：暂无精确匹配"


def tool_calculator(expression: str) -> str:
    """计算工具：执行数学计算"""
    time.sleep(0.2)
    try:
        safe = expression.replace(" ", "")
        if any(c.isalpha() for c in safe):
            return "【计算错误】表达式包含非法字符"
        return f"【计算结果】{expression} = {eval(safe, {'__builtins__': {}}, {})}"
    except Exception as e:
        return f"【计算错误】{e}"


def tool_text_summarize(text: str) -> str:
    """总结工具：对文本进行摘要"""
    time.sleep(0.3)
    if len(text) < 20:
        return f"【摘要结果】{text}"
    return f"【摘要结果】{text[:30]}...（已省略{len(text)-30}字）"


def tool_compare(a: str, b: str) -> str:
    """比较工具：比较两个实体"""
    time.sleep(0.3)
    return f"【比较结果】{a} vs {b}：两者各有优势，具体取决于比较维度"


def tool_translate(text: str, target_lang: str = "中文") -> str:
    """翻译工具：模拟文本翻译"""
    time.sleep(0.3)
    translations = {"hello": "你好", "world": "世界", "artificial intelligence": "人工智能", "machine learning": "机器学习"}
    return f"【翻译结果】{translations.get(text.lower(), f'[{text} 的{target_lang}翻译]')}"


def tool_format_report(title: str, content: str) -> str:
    """报告工具：格式化输出报告"""
    time.sleep(0.2)
    return f"═══════════════════════\n  {title}\n═══════════════════════\n\n{content}\n\n───────────────────────\n  报告生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n═══════════════════════"


AVAILABLE_TOOLS = [
    Tool("web_search", "搜索互联网信息", "search", tool_web_search),
    Tool("calculator", "执行数学计算", "compute", tool_calculator),
    Tool("text_summarize", "对长文本进行摘要", "transform", tool_text_summarize),
    Tool("compare", "比较两个实体的异同", "analyze", tool_compare),
    Tool("translate", "将文本翻译成目标语言", "transform", tool_translate),
    Tool("format_report", "生成格式化报告", "transform", tool_format_report),
]
TOOL_MAP = {t.name: t for t in AVAILABLE_TOOLS}


# ============================================================
# 策略 1: 工具选择 (Tool Selection)
# ============================================================

def strategy_tool_selection(task: str) -> str:
    """策略1：工具选择 - 从工具集中选择最合适的工具完成任务"""
    print(f"\n{'='*60}\n[策略1] 工具选择\n任务: {task}\n{'='*60}")
    print("\n[分析] 分析任务需求...")
    time.sleep(0.3)
    import re
    selected_tool = None
    params = {}
    if "搜索" in task or "查找" in task or "查询" in task:
        selected_tool = TOOL_MAP["web_search"]
        params = {"query": task}
    elif "计算" in task or "+" in task or "-" in task or "*" in task or "/" in task:
        selected_tool = TOOL_MAP["calculator"]
        expr_match = re.search(r'[\d+\-*/().\s]+', task)
        params = {"expression": expr_match.group().strip() if expr_match else task}
    elif "翻译" in task:
        selected_tool = TOOL_MAP["translate"]
        params = {"text": task.replace("翻译", "").replace("成中文", "").strip()}
    elif "比较" in task or "对比" in task:
        selected_tool = TOOL_MAP["compare"]
        params = {"a": "实体A", "b": "实体B"}
    elif "总结" in task or "摘要" in task:
        selected_tool = TOOL_MAP["text_summarize"]
        params = {"text": task}
    else:
        selected_tool = TOOL_MAP["web_search"]
        params = {"query": task}
    print(f"\n[选择] 选中工具: {selected_tool.name}")
    print(f"  - 参数: {json.dumps(params, ensure_ascii=False)}")
    print(f"\n[执行] 调用工具...")
    result = selected_tool.fn(**params)
    print(f"\n[结果] {result}")
    print(f"\n[决策依据] 工具 {selected_tool.name} 与任务需求匹配度最高")
    return result


# ============================================================
# 策略 2: 工具链 (Tool Chaining)
# ============================================================

def strategy_tool_chaining(task: str) -> str:
    """策略2：工具链 - 多个工具串联使用，前一个输出作为后一个的输入"""
    print(f"\n{'='*60}\n[策略2] 工具链式调用\n任务: {task}\n{'='*60}")
    chain_steps = []
    print(f"\n--- 步骤1: 搜索数据 ---")
    search_result = TOOL_MAP["web_search"].fn(query=task)
    print(f"  {search_result}")
    chain_steps.append(("web_search", search_result))
    print(f"\n--- 步骤2: 摘要总结 ---")
    summary = TOOL_MAP["text_summarize"].fn(text=search_result)
    print(f"  {summary}")
    chain_steps.append(("text_summarize", summary))
    print(f"\n--- 步骤3: 生成报告 ---")
    report = TOOL_MAP["format_report"].fn(title=f"报告：{task[:20]}", content=f"原始数据: {search_result}\n摘要: {summary}")
    chain_steps.append(("format_report", report))
    print(f"\n[链式流程]")
    for i, (tool_name, output) in enumerate(chain_steps, 1):
        print(f"  步骤{i}: {tool_name}")
    print(f"  总步骤: {len(chain_steps)}")
    return report


# ============================================================
# 策略 3: 并行调用 (Parallel Tool Use)
# ============================================================

def strategy_parallel_tools(task: str) -> str:
    """策略3：并行调用 - 同时调用多个独立工具，合并结果"""
    print(f"\n{'='*60}\n[策略3] 并行工具调用\n任务: {task}\n{'='*60}")
    parallel_tasks = []
    if "北京" in task and "上海" in task:
        parallel_tasks = [("web_search", {"query": "北京人口"}), ("web_search", {"query": "上海人口"}), ("web_search", {"query": "GDP 北京"}), ("web_search", {"query": "GDP 上海"})]
    elif "人口" in task:
        parallel_tasks = [("web_search", {"query": "北京人口"}), ("web_search", {"query": "上海人口"}), ("web_search", {"query": "深圳人口"})]
    elif "计算" in task:
        parallel_tasks = [("calculator", {"expression": "2188.6 + 2475.8"}), ("calculator", {"expression": "2475.8 - 2188.6"})]
    else:
        parallel_tasks = [("web_search", {"query": task}), ("translate", {"text": "hello world", "target_lang": "中文"})]
    print(f"\n[调度] 准备 {len(parallel_tasks)} 个并行任务:")
    for tool_name, params in parallel_tasks:
        print(f"  - {tool_name}({json.dumps(params, ensure_ascii=False)})")
    print(f"\n[执行] 并行执行中...")
    start_time = time.time()
    results = [None] * len(parallel_tasks)
    def execute_task(idx: int, tool_name: str, params: dict):
        tool = TOOL_MAP.get(tool_name)
        if tool:
            results[idx] = tool.fn(**params)
    threads = []
    for i, (tool_name, params) in enumerate(parallel_tasks):
        t = threading.Thread(target=execute_task, args=(i, tool_name, params))
        threads.append(t)
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - start_time
    print(f"\n[结果] 并行执行完成 (耗时: {elapsed:.2f}s)")
    for i, (tool_name, params) in enumerate(parallel_tasks):
        print(f"  {i+1}. {tool_name}: {results[i]}")
    merged = "\n".join([f"- {r}" for r in results if r])
    serial_time = sum(0.4 for _ in parallel_tasks)
    print(f"\n[性能对比] 并行: {elapsed:.2f}s, 串行(估计): {serial_time:.2f}s, 加速比: {serial_time/elapsed:.1f}x")
    return merged


# ============================================================
# 策略 4: 条件选择 (Conditional Selection)
# ============================================================

def strategy_conditional_selection(task: str) -> str:
    """策略4：条件选择 - 根据中间结果动态决定下一步工具"""
    print(f"\n{'='*60}\n[策略4] 条件选择\n任务: {task}\n{'='*60}")
    print(f"\n--- 第一步: 搜索初始信息 ---")
    search_result = TOOL_MAP["web_search"].fn(query=task)
    print(f"  {search_result}")
    print(f"\n--- 第二步: 条件判断 ---")
    time.sleep(0.2)
    if "暂无精确匹配" in search_result:
        print(f"  [决策] 搜索结果不理想，扩大搜索范围")
        final_result = TOOL_MAP["web_search"].fn(query=f"{task} 最新数据")
    elif "万亿" in search_result or "亿" in search_result:
        print(f"  [决策] 发现数值数据，执行计算分析")
        final_result = f"{search_result}\n{TOOL_MAP['calculator'].fn(expression='2475.8 - 2188.6')}"
    elif "AI" in search_result or "人工智能" in search_result:
        print(f"  [决策] 发现AI相关结果，进行翻译")
        final_result = f"{search_result}\n{TOOL_MAP['translate'].fn(text='artificial intelligence')}"
    else:
        print(f"  [决策] 信息充足，直接生成报告")
        final_result = TOOL_MAP["format_report"].fn(title=f"查询报告: {task[:15]}", content=search_result)
    print(f"\n[决策路径] web_search -> 条件分支 -> 最终结果")
    return final_result


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：运行四种工具使用策略的示例"""
    print("=" * 60)
    print("  工具使用模式 - 四种策略演示")
    print("=" * 60)
    strategy_tool_selection("查询北京人口数据")
    strategy_tool_chaining("北京和上海的城市数据")
    strategy_parallel_tools("比较北京和上海的人口数据")
    strategy_conditional_selection("AI 2026 发展数据")
    print("\n\n四种工具使用策略演示完成。")


if __name__ == "__main__":
    main()
