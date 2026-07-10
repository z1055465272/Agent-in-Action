#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业级代码助手 - 上下文管理与代码补全
========================================

本模块演示了代码助手的两大核心功能：
1. 代码补全：根据上下文自动补全代码
2. 代码对话：解释代码、修复 Bug、重构建议

运行方式：
    PYTHONIOENCODING=utf-8 python 02-code-assistant.py

无需 API Key，使用模拟的 LLM 调用。
"""

import json
import time
from typing import List, Dict, Any, Optional, Callable


def simulate_code_completion(context_before: str, context_after: str = "") -> str:
    """模拟代码补全模型的补全结果。"""
    print("[代码补全模型] 正在生成补全...")

    if "def calculate" in context_before:
        return (
            '    """计算销售额数据。"""\n'
            "    total = sum(data.values())\n"
            "    average = total / len(data) if data else 0\n"
            "    return {\n"
            '        "total": total,\n'
            '        "average": average,\n'
            '        "count": len(data),\n'
            '        "max": max(data.values()) if data else 0,\n'
            '        "min": min(data.values()) if data else 0,\n'
            "    }"
        )
    elif "def process" in context_before:
        return (
            '    """处理用户输入数据。"""\n'
            "    cleaned = [item.strip() for item in data if item]\n"
            "\n"
            "    validated = []\n"
            "    for item in cleaned:\n"
            "        if len(item) > 0:\n"
            "            validated.append(item)\n"
            "\n"
            "    return validated"
        )
    elif "class " in context_before:
        return (
            '    """初始化类实例。"""\n'
            "    self.name = name\n"
            "    self.value = 0\n"
            "    self.items = []\n"
            "    self.created_at = datetime.now()\n"
            "    self.updated_at = datetime.now()"
        )
    else:
        return "    # TODO: 实现具体逻辑\n" "    pass"


def simulate_code_explanation(code: str) -> str:
    """模拟代码解释功能。"""
    print("[代码对话模型] 正在生成解释...")

    if "calculate_sales" in code:
        return (
            "### 代码解释：calculate_sales 函数\n\n"
            "这个函数的功能是**计算销售额数据**，具体步骤如下：\n\n"
            "1. **计算总和**：`sum(data.values())` 对所有销售额求和\n"
            "2. **计算平均值**：`total / len(data)` 计算平均销售额，注意处理空数据\n"
            "3. **返回统计结果**：以字典形式返回总计、平均值、计数、最大值和最小值\n\n"
            "> 建议：当数据量较大时，可以考虑使用 NumPy 优化性能。"
        )
    elif "requests.get" in code:
        return (
            "### 代码解释：HTTP 请求\n\n"
            "这段代码向 API 发送 GET 请求并处理响应：\n\n"
            "1. **发送请求**：使用 `requests.get` 调用外部 API\n"
            "2. **状态检查**：`raise_for_status()` 确保请求成功\n"
            "3. **解析响应**：将 JSON 响应转换为 Python 字典\n\n"
            "> 注意：建议添加超时设置和重试机制。"
        )
    else:
        return (
            "### 代码解释\n\n"
            "这段代码的功能是：\n\n"
            "1. 定义了一个函数/类\n"
            "2. 包含数据处理逻辑\n"
            "3. 返回处理结果\n\n"
            "> 如需更详细的解释，请提供更多上下文。"
        )


class ContextWindow:
    """上下文窗口，管理对话历史和代码上下文。"""

    def __init__(self, max_tokens: int = 4096):
        self.max_tokens = max_tokens
        self.messages: List[Dict[str, str]] = []
        self.current_file: Optional[str] = None
        self.current_file_content: str = ""
        self.related_files: Dict[str, str] = {}
        self.token_count: int = 0

    def set_current_file(self, filepath: str, content: str):
        self.current_file = filepath
        self.current_file_content = content

    def add_related_file(self, filepath: str, content: str):
        self.related_files[filepath] = content

    def add_message(self, role: str, content: str):
        self.messages.append({"role": role, "content": content})
        estimated_tokens = sum(
            len(msg["content"]) * (2 if any("一" <= c <= "鿿" for c in msg["content"]) else 1)
            for msg in self.messages
        )
        self.token_count = estimated_tokens
        while self.token_count > self.max_tokens and len(self.messages) > 1:
            removed = self.messages.pop(0)
            self.token_count -= len(removed["content"])

    def get_context_summary(self) -> str:
        parts = []
        if self.current_file:
            parts.append(f"当前文件: {self.current_file}")
        if self.related_files:
            parts.append(f"相关文件: {', '.join(self.related_files.keys())}")
        parts.append(f"对话轮次: {len(self.messages)}")
        parts.append(f"Token 估计: {self.token_count}/{self.max_tokens}")
        return " | ".join(parts)

    def build_prompt(self, cursor_before: str, cursor_after: str = "") -> str:
        prompt_parts = []
        prompt_parts.append("你是一个专业的代码助手。请根据上下文提供准确、高效的代码。")
        if self.current_file:
            prompt_parts.append(f"\n当前文件: {self.current_file}")
        if self.related_files:
            prompt_parts.append("\n相关文件:")
            for path, content in self.related_files.items():
                prompt_parts.append(f"\n--- {path} ---\n{content[:500]}")
        if self.messages:
            prompt_parts.append("\n对话历史:")
            for msg in self.messages[-6:]:
                prompt_parts.append(f"\n[{msg['role']}]\n{msg['content'][:200]}")
        prompt_parts.append("\n--- 光标位置代码 ---")
        if cursor_before:
            prompt_parts.append(f"\n光标前:\n{cursor_before}")
        if cursor_after:
            prompt_parts.append(f"\n光标后:\n{cursor_after}")
        prompt_parts.append("\n请补全光标处的代码：")
        return "\n".join(prompt_parts)


class CompletionEngine:
    """代码补全引擎，管理补全请求的生命周期。"""

    def __init__(self):
        self.context = ContextWindow(max_tokens=4096)
        self.completion_cache: Dict[str, str] = {}

    def update_context(self, filepath: str, content: str):
        self.context.set_current_file(filepath, content)

    def get_completion(self, cursor_before: str, cursor_after: str = "") -> List[str]:
        cache_key = f"{cursor_before[-100:]}|{cursor_after[:100]}"
        if cache_key in self.completion_cache:
            print("[补全引擎] 命中缓存")
            return [self.completion_cache[cache_key]]
        print(f"[补全引擎] 收到补全请求")
        print(f"  上下文: {self.context.get_context_summary()}")
        print(f"  光标前: {cursor_before[-60:]}...")
        time.sleep(0.5)
        completion = simulate_code_completion(cursor_before, cursor_after)
        self.completion_cache[cache_key] = completion
        return [completion, completion, completion]

    def select_completion(self, index: int):
        print(f"[补全引擎] 用户选择了第 {index+1} 个补全建议")


class ChatEngine:
    """代码对话引擎，处理解释、修复、重构等对话任务。"""

    def __init__(self):
        self.context = ContextWindow(max_tokens=8192)

    def explain_code(self, code: str) -> str:
        self.context.add_message("user", f"请解释以下代码：\n```\n{code}\n```")
        explanation = simulate_code_explanation(code)
        self.context.add_message("assistant", explanation)
        return explanation

    def fix_bug(self, code: str, error_msg: str) -> str:
        self.context.add_message("user", f"以下代码有 Bug：\n```\n{code}\n```\n错误信息：{error_msg}")
        print("[对话引擎] 正在分析 Bug...")
        fix = (
            "### Bug 分析与修复\n\n"
            f"**问题定位**：{error_msg}\n\n"
            "**修复方案**：\n"
            "1. 添加空值检查\n"
            "2. 使用 try-except 捕获异常\n"
            "3. 增加日志记录\n\n"
            "**修复后的代码**：\n"
            "```python\n"
            "def safe_process(data):\n"
            '    """安全处理数据，包含异常处理。"""\n'
            "    try:\n"
            "        if not data:\n"
            "            return []\n"
            "        result = [item.strip() for item in data if item]\n"
            "        return result\n"
            "    except Exception as e:\n"
            "        print(f'处理数据时出错: {e}')\n"
            "        return []\n"
            "```"
        )
        self.context.add_message("assistant", fix)
        return fix

    def refactor_code(self, code: str, target: str) -> str:
        self.context.add_message("user", f"请重构以下代码，{target}：\n```\n{code}\n```")
        print("[对话引擎] 正在生成重构方案...")
        suggestion = (
            "### 重构建议\n\n"
            "**当前问题**：\n"
            "- 代码重复度高\n"
            "- 职责不够单一\n"
            "- 缺少类型注解\n\n"
            "**重构方案**：\n\n"
            "```python\n"
            "from typing import List, Dict, Optional\n"
            "from dataclasses import dataclass\n"
            "\n"
            "@dataclass\n"
            "class SalesData:\n"
            '    """销售数据模型。"""\n'
            "    total: float\n"
            "    average: float\n"
            "    count: int\n"
            "    max_value: float\n"
            "    min_value: float\n"
            "\n"
            "def calculate_sales(data: Dict[str, float]) -> Optional[SalesData]:\n"
            '    """计算销售额统计信息。\n'
            "\n"
            "    Args:\n"
            "        data: 销售额数据字典\n"
            "\n"
            "    Returns:\n"
            "        统计结果，数据为空时返回 None\n"
            '    """\n'
            "    if not data:\n"
            "        return None\n"
            "    values = list(data.values())\n"
            "    return SalesData(\n"
            "        total=sum(values),\n"
            "        average=sum(values) / len(values),\n"
            "        count=len(values),\n"
            "        max_value=max(values),\n"
            "        min_value=min(values),\n"
            "    )\n"
            "```\n\n"
            "**改进点**：\n"
            "1. 使用 dataclass 封装返回结果\n"
            "2. 添加类型注解提高可读性\n"
            "3. 处理空数据边界情况\n"
            "4. 添加完整的文档字符串"
        )
        self.context.add_message("assistant", suggestion)
        return suggestion


class SecurityFilter:
    """安全过滤器，检测和过滤敏感信息。"""

    SENSITIVE_PATTERNS = ["sk-", "AKIA", "-----BEGIN RSA PRIVATE KEY-----", "password", "secret", "token"]

    @classmethod
    def check_input(cls, text: str) -> bool:
        for pattern in cls.SENSITIVE_PATTERNS:
            if pattern.lower() in text.lower():
                print(f"[安全过滤器] 检测到敏感信息: {pattern}")
                return False
        return True

    @classmethod
    def sanitize_output(cls, text: str) -> str:
        for pattern in cls.SENSITIVE_PATTERNS:
            text = text.replace(pattern, "[已过滤]")
        return text


class CodeAssistant:
    """代码助手主类，整合补全和对话功能。"""

    def __init__(self):
        self.completion_engine = CompletionEngine()
        self.chat_engine = ChatEngine()
        self.security = SecurityFilter()

    def complete(self, filepath: str, cursor_before: str, cursor_after: str = "") -> List[str]:
        if not self.security.check_input(cursor_before):
            return ["[安全警告] 输入包含敏感信息，已拒绝补全"]
        self.completion_engine.update_context(filepath, cursor_before)
        completions = self.completion_engine.get_completion(cursor_before, cursor_after)
        return [self.security.sanitize_output(c) for c in completions]

    def chat(self, action: str, **kwargs) -> str:
        if action == "explain":
            return self.chat_engine.explain_code(kwargs.get("code", ""))
        elif action == "fix":
            return self.chat_engine.fix_bug(kwargs.get("code", ""), kwargs.get("error", ""))
        elif action == "refactor":
            return self.chat_engine.refactor_code(kwargs.get("code", ""), kwargs.get("target", ""))
        else:
            return f"不支持的操作: {action}"


def main():
    """主函数：演示代码助手的核心功能。"""
    assistant = CodeAssistant()

    print("=" * 60)
    print("  企业级代码助手演示")
    print("=" * 60)

    # 场景 1: 代码补全
    print("\n" + "=" * 60)
    print("  【场景 1】代码补全")
    print("=" * 60)
    code_context = (
        "from typing import Dict, List, Optional\n\n"
        "def calculate_sales(data: Dict[str, float]):\n"
        '    """计算销售额数据。"""\n'
    )
    print(f"\n[用户输入]\n{code_context}")
    print("[光标位置] --> 等待补全...")
    completions = assistant.complete(filepath="sales.py", cursor_before=code_context)
    print(f"\n[补全建议 #{1}]\n{completions[0]}")

    # 场景 2: 代码解释
    print("\n" + "=" * 60)
    print("  【场景 2】代码解释")
    print("=" * 60)
    code_to_explain = (
        "def calculate_sales(data):\n"
        "    total = sum(data.values())\n"
        "    avg = total / len(data)\n"
        "    return {'total': total, 'avg': avg}"
    )
    print(f"\n[用户] 请解释以下代码：\n{code_to_explain}")
    explanation = assistant.chat("explain", code=code_to_explain)
    print(f"\n[助手]\n{explanation}")

    # 场景 3: Bug 修复
    print("\n" + "=" * 60)
    print("  【场景 3】Bug 修复")
    print("=" * 60)
    buggy_code = "def divide(a, b):\n" "    return a / b"
    print(f"\n[用户] 这段代码有 Bug：\n{buggy_code}\n错误：division by zero")
    fix = assistant.chat("fix", code=buggy_code, error="division by zero")
    print(f"\n[助手]\n{fix}")

    # 场景 4: 重构建议
    print("\n" + "=" * 60)
    print("  【场景 4】代码重构")
    print("=" * 60)
    messy_code = (
        "def process(data):\n"
        "    r = []\n"
        "    for i in data:\n"
        "        if i != None and i != '':\n"
        "            r.append(i.strip())\n"
        "    return r"
    )
    print(f"\n[用户] 请重构这段代码，提高可读性：\n{messy_code}")
    refactor = assistant.chat("refactor", code=messy_code, target="提高可读性")
    print(f"\n[助手]\n{refactor}")

    print("\n" + "=" * 60)
    print("  演示结束")
    print("=" * 60)


if __name__ == "__main__":
    main()
