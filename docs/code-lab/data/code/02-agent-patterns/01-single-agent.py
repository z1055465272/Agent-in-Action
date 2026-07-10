#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单智能体模式 (Single Agent Pattern) - ReAct 实现

本示例演示了最基础的 Agent 设计模式：ReAct（Reasoning + Acting）循环。
一个 Agent 独立完成"思考-行动-观察"的循环，直到任务完成。

核心流程：
  1. Thought（思考）：分析当前状态，决定下一步行动
  2. Action（行动）：选择并执行工具
  3. Observation（观察）：获取行动结果
  4. 循环直到任务完成或达到最大迭代次数

运行方式：
  PYTHONIOENCODING=utf-8 python 01-single-agent.py
"""

import time
import json
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 工具定义
# ============================================================

@dataclass
class Tool:
    """工具的定义，包含名称、描述和执行函数"""
    name: str
    description: str
    parameters: dict
    fn: callable


def tool_search(query: str) -> str:
    """模拟搜索引擎"""
    time.sleep(0.3)  # 模拟网络延迟
    results = {
        "北京人口": "北京市常住人口约 2188.6 万人（2025年数据）",
        "上海人口": "上海市常住人口约 2475.8 万人（2025年数据）",
        "中国人口": "中国总人口约 14.1 亿人（2025年数据）",
    }
    # 简单关键词匹配
    for key, value in results.items():
        if key in query:
            return value
    return f"搜索 '{query}' 的结果：未找到精确匹配，建议您补充更多关键词。"


def tool_calculator(expression: str) -> str:
    """模拟计算器"""
    time.sleep(0.2)
    try:
        # 安全计算：仅支持基本运算
        safe_expr = expression.replace(" ", "")
        if any(c in safe_expr for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            return "错误：表达式中包含非法字符"
        result = eval(safe_expr, {"__builtins__": {}}, {})
        return f"{expression} = {result}"
    except Exception as e:
        return f"计算错误：{e}"


def tool_get_weather(city: str, date: str = "今天") -> str:
    """模拟天气查询"""
    time.sleep(0.3)
    weather_data = {
        "北京": {"今天": "晴，22-30°C，空气质量：良", "明天": "多云，20-28°C"},
        "上海": {"今天": "小雨，25-29°C，空气质量：优", "明天": "阴，24-30°C"},
        "深圳": {"今天": "雷阵雨，26-32°C，空气质量：优"},
    }
    city_data = weather_data.get(city, {})
    if not city_data:
        return f"暂未收录 {city} 的天气数据"
    result = city_data.get(date, f"暂未收录 {city} {date} 的天气数据")
    return f"{city}{date}天气：{result}"


def tool_get_time(timezone: str = "Asia/Shanghai") -> str:
    """模拟获取当前时间"""
    now = time.localtime()
    time_str = time.strftime("%Y-%m-%d %H:%M:%S", now)
    return f"当前时间（{timezone}）：{time_str}"


# 可用工具列表
AVAILABLE_TOOLS = [
    Tool("search", "搜索互联网信息，获取最新知识", {"query": "搜索关键词"}, tool_search),
    Tool("calculator", "执行数学计算", {"expression": "数学表达式，如 1+2"}, tool_calculator),
    Tool("get_weather", "查询指定城市的天气预报", {"city": "城市名", "date": "日期（可选）"}, tool_get_weather),
    Tool("get_time", "获取当前日期和时间", {"timezone": "时区（可选）"}, tool_get_time),
]


# ============================================================
# 模拟 LLM 调用
# ============================================================

def simulate_llm_think(state: dict, tools: list) -> str:
    """模拟 LLM 的思考过程，根据当前状态决定下一步行动"""
    user_input = state.get("user_input", "")
    history = state.get("history", [])
    step = state.get("step", 0)

    if "天气" in user_input and "北京" in user_input and not any("天气" in h for h in history):
        return "用户想查询北京的天气。我应当调用 get_weather 工具获取北京今天的天气信息。"
    elif "天气" in user_input and "上海" in user_input and not any("天气" in h for h in history):
        return "用户想查询上海的天气。我应当调用 get_weather 工具获取上海今天的天气信息。"
    elif "人口" in user_input and "北京" in user_input and not any("人口" in h for h in history):
        return "用户想查询北京的人口数据。我应当调用 search 工具搜索北京人口信息。"
    elif "人口" in user_input and "上海" in user_input and not any("人口" in h for h in history):
        return "用户想查询上海的人口数据。我应当调用 search 工具搜索上海人口信息。"
    elif "计算" in user_input or "+" in user_input or "-" in user_input or "*" in user_input or "/" in user_input:
        return "用户需要进行数学计算。我应当调用 calculator 工具执行计算。"
    elif "时间" in user_input or "日期" in user_input:
        return "用户想查询当前时间。我应当调用 get_time 工具。"
    elif "比较" in user_input or "对比" in user_input or "哪个" in user_input:
        return "用户需要比较两个数据。我需要先获取所有相关数据，然后进行比较。"
    else:
        return "用户的问题比较综合。我需要综合分析已有信息，给出完整的回答。"


def simulate_llm_action(thought: str, tools: list) -> dict:
    """模拟 LLM 根据思考结果选择工具并生成参数"""
    for tool in tools:
        if tool.name == "get_weather" and "天气" in thought:
            for city in ["北京", "上海", "深圳"]:
                if city in thought:
                    return {"tool": "get_weather", "params": {"city": city}}
            return {"tool": "get_weather", "params": {"city": "未知城市"}}
        if tool.name == "search" and "搜索" in thought:
            for query in ["北京人口", "上海人口"]:
                if query in thought:
                    return {"tool": "search", "params": {"query": query}}
            return {"tool": "search", "params": {"query": "中国人口"}}
        if tool.name == "calculator" and "计算" in thought:
            return {"tool": "calculator", "params": {"expression": "2188.6 + 2475.8"}}
        if tool.name == "get_time" and ("时间" in thought or "日期" in thought):
            return {"tool": "get_time", "params": {}}
    return {"tool": None, "params": {}}


def simulate_llm_final_answer(state: dict) -> str:
    """模拟 LLM 生成最终回答，汇总所有观察结果"""
    history = state.get("history", [])
    user_input = state.get("user_input", "")

    weather_info = [h for h in history if "天气" in h]
    pop_info = [h for h in history if "人口" in h]
    calc_info = [h for h in history if "=" in h]
    time_info = [h for h in history if "时间" in h]

    parts = []
    if weather_info:
        parts.append("\n".join(weather_info))
    if pop_info:
        parts.append("\n".join(pop_info))
    if calc_info:
        parts.append("\n".join(calc_info))
    if time_info:
        parts.append("\n".join(time_info))

    if parts:
        answer = "根据查询结果：\n\n" + "\n\n".join(parts)
        if "比较" in user_input or "对比" in user_input or "哪个" in user_input:
            if "北京" in user_input and "上海" in user_input:
                answer += "\n\n对比结论：上海的人口（2475.8万）多于北京（2188.6万），上海比北京多约287.2万人。"
    else:
        answer = f"关于「{user_input}」的问题，已为您查询到相关信息。如需更详细的解答，请补充您的具体需求。"
    return answer


# ============================================================
# Agent 核心实现
# ============================================================

@dataclass
class AgentState:
    """Agent 的状态"""
    user_input: str
    history: list = field(default_factory=list)
    step: int = 0
    done: bool = False
    max_steps: int = 5


class ReActAgent:
    """ReAct 模式的 Agent 实现"""

    def __init__(self, tools: list):
        self.tools = tools
        self.tool_map = {t.name: t for t in tools}

    def execute_tool(self, action: dict) -> str:
        """执行工具调用，返回观察结果"""
        tool_name = action.get("tool")
        params = action.get("params", {})
        if tool_name is None:
            return "没有选择任何工具，请重新思考"
        tool = self.tool_map.get(tool_name)
        if not tool:
            return f"错误：工具 '{tool_name}' 不存在"
        print(f"    ▶ 调用工具: {tool_name}({json.dumps(params, ensure_ascii=False)})")
        result = tool.fn(**params)
        print(f"    ◀ 工具返回: {result}")
        return result

    def run(self, user_input: str) -> str:
        """运行 Agent 的主循环：Think -> Act -> Observe，循环直到完成"""
        state = AgentState(user_input=user_input)
        print(f"\n{'='*60}")
        print(f"用户: {user_input}")
        print(f"{'='*60}\n")

        while not state.done and state.step < state.max_steps:
            state.step += 1
            print(f"[第 {state.step} 步]")
            thought = simulate_llm_think(
                {"user_input": state.user_input, "history": state.history, "step": state.step}, self.tools
            )
            print(f"  Thought: {thought}")
            action = simulate_llm_action(thought, self.tools)
            if action["tool"] is not None:
                observation = self.execute_tool(action)
                state.history.append(observation)
            else:
                state.done = True
                break
            if len(state.history) >= 3 or state.step >= state.max_steps:
                state.done = True
            print()

        print(f"\n[生成最终回答]")
        final_answer = simulate_llm_final_answer({"user_input": state.user_input, "history": state.history})
        print(f"\n{'='*60}\nAgent: {final_answer}\n{'='*60}")
        print(f"\n--- 运行摘要 ---")
        print(f"总步数: {state.step}")
        print(f"工具调用次数: {len(state.history)}")
        return final_answer


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：运行示例，展示 ReAct 模式"""
    print("=" * 60)
    print("  ReAct 单智能体模式演示")
    print("=" * 60)
    agent = ReActAgent(AVAILABLE_TOOLS)
    print("\n\n>>> 示例 1: 天气查询")
    agent.run("北京今天天气怎么样？")
    print("\n\n>>> 示例 2: 人口查询与比较")
    agent.run("北京和上海哪个城市人口更多？")
    print("\n\n所有示例运行完成。")


if __name__ == "__main__":
    main()
