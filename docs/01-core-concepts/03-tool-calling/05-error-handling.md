# 错误处理

> 工具总会失败，优雅地处理失败才是专业系统。

---

## 工具会怎么失败？

工具调用可能在任何环节失败：

```mermaid
flowchart TD
    A[LLM 决定调用工具] --> B{解析参数}
    B -->|参数格式错误| C[参数解析失败]
    B -->|参数正确| D{执行工具}
    D -->|网络错误| E[连接超时]
    D -->|业务错误| F[查询无结果]
    D -->|权限错误| G[无访问权限]
    D -->|限流| H[被限流]
    D -->|成功| I[返回结果]
```

| 错误类型 | 原因 | 频率 |
|:--|:--|:--|
| 参数错误 | LLM 生成的参数格式不对 | 高 |
| 网络超时 | 外部 API 不可用 | 中 |
| 业务错误 | 数据不存在、状态不匹配 | 中 |
| 权限错误 | 工具没有执行权限 | 低 |
| 限流 | 调用频率超限 | 中 |

## 错误处理策略

### 1. 重试 (Retry)

对于临时性错误，重试是最简单的策略：

```python
def execute_with_retry(func, args, max_retries=3, delay=1.0):
    """带重试的工具执行"""
    for attempt in range(max_retries):
        try:
            return func(**args)
        except (TimeoutError, ConnectionError) as e:
            if attempt == max_retries - 1:
                raise  # 最后一次重试失败，向上抛出
            time.sleep(delay * (2 ** attempt))  # 指数退避
```

**适用场景**：网络超时、临时服务不可用。

### 2. 降级 (Fallback)

当主要工具失败时，使用备选方案：

```python
def execute_with_fallback(tool_name: str, args: dict, fallbacks: list[str]):
    """带降级的工具执行"""
    tools_to_try = [tool_name] + fallbacks

    for name in tools_to_try:
        try:
            return registry.execute(name, args)
        except ToolError:
            continue

    raise AllToolsFailed(f"所有工具都失败了: {tools_to_try}")
```

**例子**：
```
search_order → 主数据库查询
  ↓ 失败
search_order_from_cache → 缓存查询
  ↓ 失败
search_order_from_backup → 备份查询
  ↓ 全部失败
返回 "系统暂时无法查询，请稍后再试"
```

### 3. 优雅告知 (Graceful Message)

不要直接把错误抛给用户：

```python
# ❌ 不好的做法
return f"Error: Tool search_order failed with KeyError: 'order_id'"

# ✅ 好的做法
return {
    "success": False,
    "error_type": "not_found",
    "user_message": "未找到该订单，请检查订单号是否正确。",
    "debug_info": {  # 只在调试模式返回
        "tool": "search_order",
        "error": str(e),
        "traceback": traceback.format_exc()
    }
}
```

## 完整的错误处理架构

```python
class ToolErrorHandler:
    """
    工具错误处理器

    策略:
    1. 参数错误 → 通知 LLM 重新生成参数
    2. 临时错误 → 重试（指数退避）
    3. 业务错误 → 降级到备选工具
    4. 未知错误 → 记录日志，返回友好提示
    """

    def __init__(self, registry, max_retries=3, enable_fallback=True):
        self.registry = registry
        self.max_retries = max_retries
        self.enable_fallback = enable_fallback
        self.error_stats = defaultdict(int)  # 错误统计

    def execute(self, tool_name: str, args: dict) -> dict:
        """带完整错误处理的工具执行"""
        errors = []

        for attempt in range(self.max_retries):
            try:
                result = self.registry.execute(tool_name, args)
                return result

            except ParameterError as e:
                # 参数错误，不需要重试，直接返回让 LLM 修正
                return {
                    "success": False,
                    "error_type": "parameter_error",
                    "message": f"参数错误: {e}",
                    "hint": "请检查参数格式后重试"
                }

            except TimeoutError as e:
                errors.append(f"超时(第{attempt+1}次): {e}")
                self.error_stats["timeout"] += 1
                if attempt < self.max_retries - 1:
                    sleep_time = 2 ** attempt  # 指数退避
                    time.sleep(sleep_time)
                    continue

            except PermissionError as e:
                return {
                    "success": False,
                    "error_type": "permission_error",
                    "message": f"权限不足: {e}",
                    "hint": "请联系管理员开通权限"
                }

            except RateLimitError as e:
                return {
                    "success": False,
                    "error_type": "rate_limit",
                    "message": f"调用过于频繁: {e}",
                    "hint": "请稍后再试"
                }

            except BusinessError as e:
                # 业务错误（如查询无结果）
                return {
                    "success": False,
                    "error_type": "business_error",
                    "message": str(e),
                    "hint": e.hint
                }

        # 所有重试都失败
        if self.enable_fallback:
            fallback_result = self._try_fallback(tool_name, args)
            if fallback_result:
                return fallback_result

        return {
            "success": False,
            "error_type": "all_retries_failed",
            "message": f"工具 {tool_name} 执行失败，已重试 {self.max_retries} 次",
            "errors": errors,
            "hint": "系统暂时不可用，请稍后再试"
        }
```

## 让 LLM 理解错误

当工具失败时，错误信息需要让 LLM 能够理解并做出正确反应：

```python
# 好的错误返回格式
tool_result = {
    "success": False,
    "error_type": "not_found",
    "message": "未找到订单 #99999",
    "hint": "请让用户确认订单号是否正确"  # 给 LLM 的提示
}

# LLM 看到这个结果后会生成：
# "抱歉，未找到订单 #99999，请确认订单号是否正确。"
```

## 错误监控

```python
class ErrorMonitor:
    """错误监控和告警"""

    def __init__(self):
        self.errors: list[dict] = []
        self.thresholds = {
            "timeout": 5,      # 5 次超时触发告警
            "rate_limit": 3,   # 3 次限流触发告警
        }

    def record(self, error: dict):
        self.errors.append({
            **error,
            "timestamp": time.time()
        })
        self._check_alerts()

    def _check_alerts(self):
        recent = self.errors[-10:]  # 最近 10 次错误
        for error_type, threshold in self.thresholds.items():
            count = sum(1 for e in recent if e["error_type"] == error_type)
            if count >= threshold:
                self._send_alert(f"错误类型 {error_type} 频繁发生")
```

## 代码示例

运行以下代码观察错误处理的各种策略：

```bash
python code/01-core-concepts/03-tool-calling/04-error-handling.py
```

代码演示了：
1. 重试机制（指数退避）
2. 降级到备选工具
3. 参数错误的处理
4. 业务错误的友好提示
5. 错误统计和监控

## 小结

- 工具可能以多种方式失败，需要分类处理
- 临时错误用重试（指数退避）
- 业务错误用降级（备选工具）
- 参数错误返回给 LLM 重新生成
- 错误信息要结构化的返回给 LLM
- 建立错误监控体系，及时发现系统问题

**下一步**：学习 [安全与权限](06-security.md) —— 如何保护工具不被滥用。
