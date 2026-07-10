#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
自定义 Agent 框架 - 可扩展核心与插件架构

本模块演示了一个简单的 Agent 框架设计，包括：
1. 核心抽象基类 - Agent、工具、记忆的接口定义
2. 插件系统 - 通过 Hook 机制实现非侵入式扩展
3. 配置驱动 - 从字典/文件加载配置
4. 模拟 LLM 调用 - 返回中文响应

所有 LLM 调用均为模拟实现，返回中文文本。
无需 API 密钥即可运行。

用法：
    PYTHONIOENCODING=utf-8 python 02-custom-framework.py
"""

import json
import time
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


# ============================================================
# 模拟 LLM 调用
# ============================================================

def mock_llm_call(prompt: str, system_prompt: str = "") -> str:
    """模拟 LLM 调用，返回中文响应"""
    time.sleep(0.1)

    if "搜索" in prompt or "查找" in prompt:
        return '我需要使用搜索工具来查找信息。\n工具调用: search(query="AI Agent 最新发展")'
    elif "计算" in prompt or "数学" in prompt:
        return '我需要使用计算器工具。\n工具调用: calculator(expression="42 * 1024")'
    elif "天气" in prompt:
        return '我需要查询天气信息。\n工具调用: get_weather(city="北京")'
    else:
        return "您好！我是智能 Agent，请问有什么可以帮助您的？"


def mock_tool_call(tool_name: str, **kwargs) -> str:
    """模拟工具调用执行"""
    time.sleep(0.05)

    tools = {
        "search": f"搜索结果：关于「{kwargs.get('query', '')}」找到 10 条相关结果。",
        "calculator": f"计算结果：{kwargs.get('expression', '')} = {random.randint(100, 100000)}",
        "get_weather": f"天气信息：{kwargs.get('city', '')} 今日晴，25-32°C，空气质量良好。",
    }

    return tools.get(tool_name, f"工具 {tool_name} 执行成功。")


# ============================================================
# 核心抽象基类
# ============================================================

class BaseTool(ABC):
    """工具的抽象基类"""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """执行工具逻辑"""

    def to_dict(self) -> dict:
        """返回工具描述（用于 LLM 函数调用）"""
        return {
            "name": self.name,
            "description": self.description,
        }


class BaseMemory(ABC):
    """记忆模块的抽象基类"""

    @abstractmethod
    def add(self, role: str, content: str) -> None:
        """添加一条消息"""

    @abstractmethod
    def get_context(self, max_tokens: int = 2000) -> list:
        """获取对话上下文"""

    @abstractmethod
    def clear(self) -> None:
        """清空记忆"""


class BasePlugin(ABC):
    """插件基类"""

    def __init__(self, name: str):
        self.name = name
        self.config: dict = {}

    @abstractmethod
    def on_load(self, config: dict) -> None:
        """插件被加载时调用"""

    @abstractmethod
    def on_unload(self) -> None:
        """插件被卸载时调用"""

    def before_tool_call(self, tool_name: str, args: dict) -> dict:
        """在工具调用前执行，可以修改参数"""
        return args

    def after_tool_call(self, tool_name: str, result: str) -> str:
        """在工具调用后执行，可以修改结果"""
        return result

    def before_agent_run(self, user_input: str) -> str:
        """在 Agent 运行前执行"""
        return user_input

    def after_agent_run(self, response: str) -> str:
        """在 Agent 运行后执行"""
        return response


# ============================================================
# 具体实现
# ============================================================

class SearchTool(BaseTool):
    """搜索工具"""

    def __init__(self):
        super().__init__(
            name="search",
            description="搜索互联网信息，获取最新的知识和数据",
        )

    def execute(self, **kwargs) -> str:
        query = kwargs.get("query", "")
        return mock_tool_call("search", query=query)


class CalculatorTool(BaseTool):
    """计算器工具"""

    def __init__(self):
        super().__init__(
            name="calculator",
            description="执行数学计算，支持加减乘除和括号运算",
        )

    def execute(self, **kwargs) -> str:
        expression = kwargs.get("expression", "")
        return mock_tool_call("calculator", expression=expression)


class WeatherTool(BaseTool):
    """天气查询工具"""

    def __init__(self):
        super().__init__(
            name="get_weather",
            description="查询指定城市的天气信息",
        )

    def execute(self, **kwargs) -> str:
        city = kwargs.get("city", "")
        return mock_tool_call("get_weather", city=city)


class SimpleMemory(BaseMemory):
    """简单的对话记忆实现"""

    def __init__(self, max_history: int = 10):
        self.messages: list[dict] = []
        self.max_history = max_history

    def add(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})
        if len(self.messages) > self.max_history:
            self.messages.pop(0)

    def get_context(self, max_tokens: int = 2000) -> list:
        return self.messages[-self.max_history:]

    def clear(self) -> None:
        self.messages = []


# ============================================================
# 插件实现
# ============================================================

class LoggingPlugin(BasePlugin):
    """日志插件：记录所有 Agent 行为"""

    def __init__(self):
        super().__init__("logging")

    def on_load(self, config: dict) -> None:
        self.config = config
        level = config.get("level", "INFO")
        print(f"  [插件] 日志插件已加载，日志级别: {level}")

    def on_unload(self) -> None:
        print(f"  [插件] 日志插件已卸载")

    def before_tool_call(self, tool_name: str, args: dict) -> dict:
        print(f"  [日志] 即将调用工具: {tool_name}, 参数: {args}")
        return args

    def after_tool_call(self, tool_name: str, result: str) -> str:
        print(f"  [日志] 工具调用完成: {tool_name}, 结果长度: {len(result)}")
        return result


class RateLimiterPlugin(BasePlugin):
    """限流插件：限制工具调用频率"""

    def __init__(self):
        super().__init__("rate_limiter")
        self.call_count = 0
        self.max_calls = 0
        self.window_seconds = 0
        self.start_time = 0.0

    def on_load(self, config: dict) -> None:
        self.config = config
        self.max_calls = config.get("max_calls", 10)
        self.window_seconds = config.get("window_seconds", 60)
        self.start_time = time.time()
        print(f"  [插件] 限流插件已加载，限制: {self.max_calls} 次/{self.window_seconds}秒")

    def on_unload(self) -> None:
        print(f"  [插件] 限流插件已卸载")

    def before_tool_call(self, tool_name: str, args: dict) -> dict:
        self.call_count += 1
        elapsed = time.time() - self.start_time
        if elapsed < self.window_seconds and self.call_count > self.max_calls:
            print(f"  [限流] 警告：已达到调用上限 ({self.max_calls}次/{self.window_seconds}秒)")
        return args


# ============================================================
# Agent 引擎
# ============================================================

@dataclass
class AgentConfig:
    """Agent 配置"""
    name: str = "SimpleAgent"
    system_prompt: str = "你是一个智能助手，可以使用各种工具来帮助用户解决问题。"
    max_iterations: int = 3
    tools: list = field(default_factory=list)
    plugins: list = field(default_factory=list)


class Agent:
    """Agent 引擎：协调 LLM、工具、记忆和插件"""

    def __init__(self, config: AgentConfig):
        self.config = config
        self.memory = SimpleMemory()
        self.tool_registry: dict[str, BaseTool] = {}
        self.plugins: list[BasePlugin] = []

        # 注册工具
        for tool in config.tools:
            self.tool_registry[tool.name] = tool

        # 加载插件
        for plugin in config.plugins:
            plugin.on_load(plugin.config if hasattr(plugin, 'config') else {})
            self.plugins.append(plugin)

        print(f"\n[Agent] {config.name} 初始化完成")
        print(f"[Agent] 已注册工具: {list(self.tool_registry.keys())}")
        print(f"[Agent] 已加载插件: {[p.name for p in self.plugins]}")

    def run(self, user_input: str) -> str:
        """处理用户输入并返回响应"""
        print(f"\n[用户] {user_input}\n")

        # 插件：before_agent_run hook
        for plugin in self.plugins:
            user_input = plugin.before_agent_run(user_input)

        # 添加到记忆
        self.memory.add("user", user_input)

        # 获取上下文
        context = self.memory.get_context()

        # 构建系统提示
        tool_descriptions = "\n".join(
            f"- {t.name}: {t.description}"
            for t in self.config.tools
        )
        system_prompt = (
            f"{self.config.system_prompt}\n"
            f"可用工具：\n{tool_descriptions}\n"
            f"当需要使用工具时，返回格式：工具调用: tool_name(param=value)"
        )

        # 模拟 LLM 推理
        llm_response = mock_llm_call(user_input, system_prompt)
        print(f"[LLM] {llm_response}\n")

        # 检测是否需要工具调用
        if "工具调用:" in llm_response:
            for line in llm_response.split("\n"):
                if "工具调用:" in line:
                    # 解析工具调用
                    tool_part = line.split("工具调用:")[1].strip()
                    tool_name = tool_part.split("(")[0].strip()
                    params_str = tool_part.split("(")[1].rstrip(")")

                    # 解析参数
                    params = {}
                    if "=" in params_str:
                        key, value = params_str.split("=", 1)
                        params[key.strip()] = value.strip().strip('"').strip("'")

                    # 执行工具（带插件 hooks）
                    if tool_name in self.tool_registry:
                        for plugin in self.plugins:
                            params = plugin.before_tool_call(tool_name, params)

                        print(f"[执行] 调用工具: {tool_name}, 参数: {params}")
                        result = self.tool_registry[tool_name].execute(**params)
                        print(f"[结果] {result}\n")

                        for plugin in self.plugins:
                            result = plugin.after_tool_call(tool_name, result)

                        # 将结果添加到记忆
                        self.memory.add("tool", f"{tool_name}: {result}")

                        final_response = f"工具 {tool_name} 返回结果：{result}"
                    else:
                        final_response = f"错误：未知工具 {tool_name}"
        else:
            final_response = llm_response

        # 添加到记忆
        self.memory.add("assistant", final_response)

        # 插件：after_agent_run hook
        for plugin in self.plugins:
            final_response = plugin.after_agent_run(final_response)

        return final_response

    def shutdown(self) -> None:
        """关闭 Agent，卸载插件"""
        print(f"\n[Agent] 正在关闭...")
        for plugin in self.plugins:
            plugin.on_unload()
        self.memory.clear()
        print("[Agent] 已关闭")


# ============================================================
# 主流程演示
# ============================================================

def main():
    print("=" * 60)
    print("自定义 Agent 框架演示")
    print("=" * 60)

    # 创建配置
    config = AgentConfig(
        name="客服助手",
        system_prompt="你是一个专业的客服 Agent，可以使用工具查询信息和执行计算。",
        max_iterations=3,
        tools=[
            SearchTool(),
            CalculatorTool(),
            WeatherTool(),
        ],
        plugins=[
            LoggingPlugin(),
            RateLimiterPlugin(),
        ],
    )

    # 初始化 Agent
    agent = Agent(config)

    # 运行示例对话
    test_inputs = [
        "帮我搜索一下 AI Agent 的最新发展",
        "计算 42 乘以 1024 的结果",
        "查询北京的天气",
    ]

    for i, user_input in enumerate(test_inputs, 1):
        print(f"\n--- 对话 {i} ---")
        response = agent.run(user_input)
        print(f"[Agent] {response}")

    # 关闭 Agent
    agent.shutdown()

    # 展示框架架构信息
    print("\n" + "=" * 60)
    print("框架架构总结")
    print("=" * 60)
    print("""
核心抽象:
  - BaseTool: 工具基类，定义 execute() 接口
  - BaseMemory: 记忆基类，定义 add()/get_context()/clear() 接口
  - BasePlugin: 插件基类，定义生命周期 Hook

插件 Hook 点:
  - before_agent_run: Agent 运行前
  - after_agent_run: Agent 运行后
  - before_tool_call: 工具调用前（可修改参数）
  - after_tool_call: 工具调用后（可修改结果）

配置驱动:
  - AgentConfig: 统一配置管理
  - 工具和插件通过配置注入
    """)
    print("=" * 60)


if __name__ == "__main__":
    main()
