#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MCP 协议模拟 - MCP 客户端-服务器交互模型

本模块模拟 MCP (Model Context Protocol) 的核心交互流程，包括：
1. MCP 服务器 - 注册工具、处理请求
2. MCP 客户端 - 发现工具、调用工具
3. 协议消息 - 初始化、工具发现、工具调用、资源读取

所有 LLM 调用均为模拟实现，返回中文文本。
无需 API 密钥即可运行。

用法：
    PYTHONIOENCODING=utf-8 python 03-trends.py
"""

import json
import time
import random
import uuid
from dataclasses import dataclass, field
from typing import Any


# ============================================================
# MCP 协议消息类型
# ============================================================

@dataclass
class MCPMessage:
    """MCP 协议消息（基于 JSON-RPC 2.0）"""
    jsonrpc: str = "2.0"
    id: str = ""
    method: str = ""
    params: dict = field(default_factory=dict)
    result: Any = None
    error: dict = None

    def to_json(self) -> str:
        """序列化为 JSON 字符串"""
        obj = {"jsonrpc": self.jsonrpc, "id": self.id}
        if self.method:
            obj["method"] = self.method
            obj["params"] = self.params
        if self.result is not None:
            obj["result"] = self.result
        if self.error:
            obj["error"] = self.error
        return json.dumps(obj, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "MCPMessage":
        """从 JSON 字符串反序列化"""
        obj = json.loads(json_str)
        return cls(
            jsonrpc=obj.get("jsonrpc", "2.0"),
            id=obj.get("id", ""),
            method=obj.get("method", ""),
            params=obj.get("params", {}),
            result=obj.get("result"),
            error=obj.get("error"),
        )


# ============================================================
# 工具定义（MCP 服务器端的工具描述）
# ============================================================

@dataclass
class MCPTool:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为 MCP 工具描述格式"""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


# ============================================================
# MCP 服务器
# ============================================================

class MCPServer:
    """MCP 服务器：注册工具、处理客户端请求"""

    def __init__(self, name: str, version: str = "1.0.0"):
        self.name = name
        self.version = version
        self.tools: dict[str, MCPTool] = {}
        self.resources: dict[str, str] = {}
        self.request_count = 0

    def register_tool(self, tool: MCPTool) -> None:
        """注册一个工具"""
        self.tools[tool.name] = tool
        print(f"  [服务器 {self.name}] 注册工具: {tool.name} - {tool.description}")

    def register_resource(self, uri: str, content: str) -> None:
        """注册一个资源"""
        self.resources[uri] = content
        print(f"  [服务器 {self.name}] 注册资源: {uri}")

    def handle_request(self, message: MCPMessage) -> MCPMessage:
        """处理客户端请求"""
        self.request_count += 1
        method = message.method
        params = message.params

        print(f"\n  [服务器 {self.name}] 收到请求: {method}")

        if method == "initialize":
            return self._handle_initialize(message)
        elif method == "tools/list":
            return self._handle_list_tools(message)
        elif method == "tools/call":
            return self._handle_call_tool(message, params)
        elif method == "resources/read":
            return self._handle_read_resource(message, params)
        else:
            return MCPMessage(
                id=message.id,
                error={"code": -32601, "message": f"未知方法: {method}"},
            )

    def _handle_initialize(self, message: MCPMessage) -> MCPMessage:
        """处理初始化请求"""
        return MCPMessage(
            id=message.id,
            result={
                "serverName": self.name,
                "serverVersion": self.version,
                "capabilities": {
                    "tools": {},
                    "resources": {},
                },
            },
        )

    def _handle_list_tools(self, message: MCPMessage) -> MCPMessage:
        """处理工具列表请求"""
        return MCPMessage(
            id=message.id,
            result={
                "tools": [tool.to_dict() for tool in self.tools.values()],
            },
        )

    def _handle_call_tool(self, message: MCPMessage, params: dict) -> MCPMessage:
        """处理工具调用请求"""
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name not in self.tools:
            return MCPMessage(
                id=message.id,
                error={"code": -32602, "message": f"未知工具: {tool_name}"},
            )

        # 模拟工具执行
        time.sleep(0.1)
        result = self._execute_tool(tool_name, arguments)

        return MCPMessage(
            id=message.id,
            result={
                "content": [
                    {"type": "text", "text": result}
                ],
            },
        )

    def _handle_read_resource(self, message: MCPMessage, params: dict) -> MCPMessage:
        """处理资源读取请求"""
        uri = params.get("uri", "")
        if uri in self.resources:
            return MCPMessage(
                id=message.id,
                result={
                    "contents": [
                        {"uri": uri, "text": self.resources[uri]}
                    ],
                },
            )
        return MCPMessage(
            id=message.id,
            error={"code": -32602, "message": f"未知资源: {uri}"},
        )

    def _execute_tool(self, tool_name: str, arguments: dict) -> str:
        """模拟执行工具"""
        tools_result = {
            "search_knowledge": (
                f"搜索结果：找到关于「{arguments.get('query', '')}」的相关文档 5 篇。"
            ),
            "query_order": (
                f"订单 {arguments.get('order_id', '未知')} 状态：已发货，"
                f"预计 {random.choice(['明天', '后天', '3天后'])} 到达。"
            ),
            "calculate": (
                f"计算结果：{arguments.get('expression', '')} = {random.randint(1, 99999)}"
            ),
            "translate": (
                f"翻译结果：{arguments.get('text', '')} → "
                f"{'Hello' if '你好' in arguments.get('text', '') else '翻译完成'}"
            ),
        }
        return tools_result.get(
            tool_name,
            f"工具 {tool_name} 执行成功，参数: {arguments}",
        )


# ============================================================
# MCP 客户端
# ============================================================

class MCPClient:
    """MCP 客户端：发现工具、调用工具、与服务器交互"""

    def __init__(self, name: str = "MCPClient"):
        self.name = name
        self.servers: dict[str, MCPServer] = {}
        self.known_tools: dict[str, list] = {}
        self.session_id = str(uuid.uuid4())[:8]

    def connect(self, server: MCPServer) -> bool:
        """连接到 MCP 服务器"""
        print(f"\n[客户端 {self.name}] 正在连接服务器: {server.name}...")

        # 1. 初始化
        init_msg = MCPMessage(
            id=self.session_id,
            method="initialize",
            params={
                "clientName": self.name,
                "clientVersion": "1.0.0",
                "protocolVersion": "2025-03-26",
            },
        )
        response = server.handle_request(init_msg)

        if response.error:
            print(f"  [客户端] 初始化失败: {response.error}")
            return False

        self.servers[server.name] = server
        print(f"  [客户端] 已连接到 {server.name} v{server.version}")
        print(f"  [客户端] 服务器能力: {response.result.get('capabilities', {})}")

        # 2. 发现工具
        self._discover_tools(server)

        return True

    def _discover_tools(self, server: MCPServer) -> None:
        """发现服务器上的工具"""
        list_msg = MCPMessage(
            id=self.session_id,
            method="tools/list",
            params={},
        )
        response = server.handle_request(list_msg)

        if response.error:
            print(f"  [客户端] 工具发现失败: {response.error}")
            return

        tools = response.result.get("tools", [])
        self.known_tools[server.name] = tools
        print(f"  [客户端] 发现 {len(tools)} 个工具:")
        for tool in tools:
            print(f"    - {tool['name']}: {tool['description']}")

    def call_tool(self, server_name: str, tool_name: str, **kwargs) -> str:
        """调用服务器上的工具"""
        if server_name not in self.servers:
            return f"错误：未连接到服务器 {server_name}"

        server = self.servers[server_name]

        # 检查工具是否存在
        tools = self.known_tools.get(server_name, [])
        tool_names = [t["name"] for t in tools]
        if tool_name not in tool_names:
            return f"错误：服务器 {server_name} 上没有工具 {tool_name}"

        # 构造调用请求
        call_msg = MCPMessage(
            id=str(uuid.uuid4())[:8],
            method="tools/call",
            params={
                "name": tool_name,
                "arguments": kwargs,
            },
        )

        print(f"\n  [客户端] 调用工具: {tool_name}")
        print(f"  [客户端] 参数: {kwargs}")

        response = server.handle_request(call_msg)

        if response.error:
            return f"错误：{response.error['message']}"

        content = response.result.get("content", [])
        result = "\n".join(item["text"] for item in content if item["type"] == "text")
        return result

    def read_resource(self, server_name: str, uri: str) -> str:
        """读取服务器上的资源"""
        if server_name not in self.servers:
            return f"错误：未连接到服务器 {server_name}"

        server = self.servers[server_name]

        read_msg = MCPMessage(
            id=str(uuid.uuid4())[:8],
            method="resources/read",
            params={"uri": uri},
        )

        response = server.handle_request(read_msg)

        if response.error:
            return f"错误：{response.error['message']}"

        contents = response.result.get("contents", [])
        return "\n".join(item["text"] for item in contents)


# ============================================================
# 模拟 LLM Agent 使用 MCP
# ============================================================

class MCPAgent:
    """模拟使用 MCP 协议的 LLM Agent"""

    def __init__(self, name: str = "MCPAgent"):
        self.name = name
        self.client = MCPClient(f"{name}_Client")
        self.connected_servers: list[str] = []

    def setup(self, servers: list[MCPServer]) -> None:
        """连接并配置 MCP 服务器"""
        print(f"\n{'='*60}")
        print(f"Agent {self.name} 正在初始化 MCP 连接...")
        print(f"{'='*60}")

        for server in servers:
            if self.client.connect(server):
                self.connected_servers.append(server.name)

        print(f"\n  [Agent] 已连接服务器: {self.connected_servers}")

    def think_and_act(self, task: str) -> str:
        """模拟 Agent 的推理和行动过程"""
        print(f"\n{'='*60}")
        print(f"任务: {task}")
        print(f"{'='*60}")

        print(f"\n  [Agent] 分析任务...")
        time.sleep(0.1)

        # 模拟任务分析
        if "搜索" in task or "知识" in task:
            return self._handle_search_task(task)
        elif "订单" in task:
            return self._handle_order_task(task)
        elif "计算" in task:
            return self._handle_calculate_task(task)
        elif "翻译" in task:
            return self._handle_translate_task(task)
        else:
            return self._handle_general_task(task)

    def _handle_search_task(self, task: str) -> str:
        """处理搜索类任务"""
        print(f"  [Agent] 决定使用 search_knowledge 工具")
        result = self.client.call_tool(
            "知识库服务器", "search_knowledge",
            query=task.replace("搜索", "").replace("知识", "").strip(),
        )
        return f"\n  [最终结果] {result}"

    def _handle_order_task(self, task: str) -> str:
        """处理订单查询任务"""
        print(f"  [Agent] 决定使用 query_order 工具")
        result = self.client.call_tool(
            "业务服务器", "query_order",
            order_id="ORD-2024-0089",
        )
        return f"\n  [最终结果] {result}"

    def _handle_calculate_task(self, task: str) -> str:
        """处理计算任务"""
        print(f"  [Agent] 决定使用 calculate 工具")
        result = self.client.call_tool(
            "业务服务器", "calculate",
            expression="42 * 1024 + 100",
        )
        return f"\n  [最终结果] {result}"

    def _handle_translate_task(self, task: str) -> str:
        """处理翻译任务"""
        print(f"  [Agent] 决定使用 translate 工具")
        result = self.client.call_tool(
            "通用服务器", "translate",
            text="你好，世界！",
            target_lang="en",
        )
        return f"\n  [最终结果] {result}"

    def _handle_general_task(self, task: str) -> str:
        """处理通用任务"""
        print(f"  [Agent] 任务不需要特殊工具，直接响应")
        return f"\n  [最终结果] 收到任务: {task}。已记录待处理。"


# ============================================================
# 主流程演示
# ============================================================

def main():
    print("=" * 60)
    print("MCP 协议模拟演示")
    print("=" * 60)

    # 1. 创建 MCP 服务器
    print("\n[阶段 1] 创建 MCP 服务器\n")

    kb_server = MCPServer("知识库服务器", "2.1.0")
    kb_server.register_tool(MCPTool(
        name="search_knowledge",
        description="搜索知识库，查找相关文档和信息",
        input_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"},
            },
            "required": ["query"],
        },
    ))
    kb_server.register_resource(
        "knowledge://ai-agent/intro",
        "# AI Agent 简介\nAI Agent 是能够自主感知环境、做出决策并执行行动的智能系统。",
    )

    biz_server = MCPServer("业务服务器", "1.5.0")
    biz_server.register_tool(MCPTool(
        name="query_order",
        description="查询订单状态",
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "订单号"},
            },
            "required": ["order_id"],
        },
    ))
    biz_server.register_tool(MCPTool(
        name="calculate",
        description="执行数学计算",
        input_schema={
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "数学表达式"},
            },
            "required": ["expression"],
        },
    ))

    general_server = MCPServer("通用服务器", "1.0.0")
    general_server.register_tool(MCPTool(
        name="translate",
        description="文本翻译",
        input_schema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "待翻译文本"},
                "target_lang": {"type": "string", "description": "目标语言"},
            },
            "required": ["text", "target_lang"],
        },
    ))

    servers = [kb_server, biz_server, general_server]

    # 2. 创建 Agent 并通过 MCP 连接服务器
    print("\n[阶段 2] Agent 初始化与 MCP 连接\n")
    agent = MCPAgent("智能助手")
    agent.setup(servers)

    # 3. 执行任务
    print("\n[阶段 3] 执行任务\n")
    tasks = [
        "搜索 AI Agent 相关知识",
        "查询订单 ORD-2024-0089 的状态",
        "计算 42 乘以 1024 再加 100",
        "将「你好，世界！」翻译成英文",
    ]

    for i, task in enumerate(tasks, 1):
        print(f"\n--- 任务 {i} ---")
        result = agent.think_and_act(task)
        print(result)

    # 4. 输出 MCP 协议交互统计
    print(f"\n{'='*60}")
    print("MCP 协议交互统计")
    print(f"{'='*60}")
    for server in servers:
        print(f"  服务器 [{server.name}]: 处理了 {server.request_count} 个请求")
    print(f"  客户端 [{agent.client.name}]: 连接了 {len(agent.connected_servers)} 个服务器")
    print(f"  已发现工具: {sum(len(v) for v in agent.client.known_tools.values())} 个")

    print(f"\n{'='*60}")
    print("演示完成！以上展示了 MCP 协议的核心交互流程：")
    print("  1. 服务器注册工具和资源")
    print("  2. 客户端连接并发现工具")
    print("  3. Agent 通过 MCP 协议调用工具")
    print("  4. 服务器执行工具并返回结果")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
