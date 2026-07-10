"""
工具调用 - 方案三：多工具编排
==============================
让多个工具协同工作，完成复杂任务。

演示三种编排模式:
  1. 顺序执行: 工具 A 的输出是工具 B 的输入
  2. 并行执行: 多个工具同时执行
  3. 条件执行: 根据工具结果决定分支

运行方式:
  python 03-multi-tool-orch.py
"""

import json
import time
import asyncio
from enum import Enum


# ============================================================
# 工具函数
# ============================================================

def search_order(order_id: str) -> dict:
    """查询订单信息"""
    orders = {
        "#12345": {
            "status": "shipped",
            "tracking_id": "SF123456",
            "customer_email": "customer@example.com",
            "product": "无线蓝牙耳机",
        },
        "#67890": {
            "status": "processing",
            "tracking_id": None,
            "customer_email": "customer@example.com",
            "product": "机械键盘",
        },
    }
    time.sleep(0.3)  # 模拟网络延迟
    return orders.get(order_id, {"error": f"未找到订单 {order_id}"})


def get_tracking(tracking_id: str) -> dict:
    """获取物流信息"""
    tracking_data = {
        "SF123456": {
            "location": "北京分拣中心",
            "status": "运输中",
            "eta": "2026-07-10",
            "history": [
                {"time": "2026-07-08 10:00", "event": "已揽收"},
                {"time": "2026-07-08 15:00", "event": "到达北京分拣中心"},
            ],
        },
        "SF789012": {
            "location": "上海分拣中心",
            "status": "已签收",
            "eta": "2026-07-09",
            "history": [
                {"time": "2026-07-07 09:00", "event": "已揽收"},
                {"time": "2026-07-08 12:00", "event": "已签收"},
            ],
        },
    }
    time.sleep(0.3)
    return tracking_data.get(tracking_id, {"error": f"未找到物流信息 {tracking_id}"})


def send_email(to: str, subject: str, body: str) -> dict:
    """发送邮件"""
    time.sleep(0.2)
    print(f"  📧 [模拟] 发送邮件到 {to}")
    print(f"     主题: {subject}")
    print(f"     内容: {body}")
    return {"sent": True, "message_id": f"msg_{hash(to + subject) % 10000:04d}"}


def get_weather(city: str) -> dict:
    """获取天气信息"""
    data = {
        "北京": {"temp": 22, "condition": "晴", "humidity": 45},
        "上海": {"temp": 26, "condition": "多云", "humidity": 65},
        "广州": {"temp": 30, "condition": "阵雨", "humidity": 80},
    }
    time.sleep(0.3)
    return data.get(city, {"error": f"未找到城市 {city}"})


def get_stock_price(symbol: str) -> dict:
    """获取股票价格"""
    stocks = {
        "AAPL": {"price": 198.50, "change": "+1.2%"},
        "GOOGL": {"price": 175.30, "change": "-0.5%"},
        "BABA": {"price": 88.60, "change": "+2.1%"},
    }
    time.sleep(0.3)
    return stocks.get(symbol.upper(), {"error": f"未找到股票 {symbol}"})


# ============================================================
# 工具注册表
# ============================================================

TOOL_REGISTRY = {
    "search_order": search_order,
    "get_tracking": get_tracking,
    "send_email": send_email,
    "get_weather": get_weather,
    "get_stock_price": get_stock_price,
}


def execute_tool(name: str, args: dict) -> dict:
    """执行工具"""
    if name not in TOOL_REGISTRY:
        return {"success": False, "error": f"未知工具: {name}"}
    try:
        result = TOOL_REGISTRY[name](**args)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# 1. 顺序执行编排
# ============================================================

def sequential_orchestration(order_id: str):
    """
    顺序编排: search_order → get_tracking → send_email

    场景: 查询订单物流，如果已发货则通知客户
    """
    print(f"\n  ▶️  顺序编排: 查询 {order_id} 的物流并通知客户")
    print(f"     链: search_order → get_tracking → send_email")

    # Step 1: 查询订单
    print(f"\n     Step 1: search_order({order_id})")
    order_result = execute_tool("search_order", {"order_id": order_id})
    if not order_result["success"]:
        print(f"     ❌ 失败: {order_result['error']}")
        return
    order = order_result["result"]
    print(f"     ✅ 订单状态: {order['status']}, 物流单号: {order.get('tracking_id', '无')}")

    if order.get("status") != "shipped":
        print(f"     ⏭️  订单未发货，跳过物流查询")
        return

    # Step 2: 查询物流
    tracking_id = order["tracking_id"]
    print(f"\n     Step 2: get_tracking({tracking_id})")
    tracking_result = execute_tool("get_tracking", {"tracking_id": tracking_id})
    if not tracking_result["success"]:
        print(f"     ❌ 失败: {tracking_result['error']}")
        return
    tracking = tracking_result["result"]
    print(f"     ✅ 当前位置: {tracking['location']}, 预计: {tracking['eta']}")

    # Step 3: 发送通知
    print(f"\n     Step 3: send_email(to='{order['customer_email']}', subject='物流通知')")
    email_body = f"您的订单 {order_id} 已到达 {tracking['location']}，预计 {tracking['eta']} 送达。"
    email_result = execute_tool("send_email", {
        "to": order["customer_email"],
        "subject": f"订单 {order_id} 物流通知",
        "body": email_body,
    })
    if email_result["success"]:
        print(f"     ✅ 邮件已发送 (ID: {email_result['result']['message_id']})")

    print(f"\n  ✅ 顺序编排完成: 查询 → 物流 → 通知")


# ============================================================
# 2. 并行执行编排
# ============================================================

def parallel_orchestration(city: str, stock_symbol: str):
    """
    并行编排: get_weather + get_stock_price 同时执行

    场景: 同时查询天气和股票信息，汇总结果
    """
    print(f"\n  ▶️  并行编排: 同时查询 {city} 天气和 {stock_symbol} 股票")
    print(f"     并行: get_weather || get_stock_price")

    start = time.time()

    # 同步方式模拟并行 (实际用 asyncio)
    print(f"\n     同时发起两个请求...")

    # 实际异步执行
    async def run_parallel():
        async def task1():
            print(f"     [线程1] 查询 {city} 天气...")
            result = get_weather(city)
            print(f"     [线程1] ✅ 完成")
            return ("weather", result)

        async def task2():
            print(f"     [线程2] 查询 {stock_symbol} 股票...")
            result = get_stock_price(stock_symbol)
            print(f"     [线程2] ✅ 完成")
            return ("stock", result)

        tasks = [task1(), task2()]
        results = await asyncio.gather(*tasks)
        return dict(results)

    results = asyncio.run(run_parallel())
    elapsed = time.time() - start

    print(f"\n     并行耗时: {elapsed:.2f}s (顺序需约 0.6s)")
    print(f"\n     📊 汇总结果:")

    weather = results.get("weather", {})
    stock = results.get("stock", {})

    if "temp" in weather:
        print(f"     🌤️  {city}天气: {weather['temp']}°C, {weather['condition']}")
    if "price" in stock:
        print(f"     📈 {stock_symbol}: ${stock['price']} ({stock['change']})")

    print(f"\n  ✅ 并行编排完成")


# ============================================================
# 3. 条件执行编排
# ============================================================

def conditional_orchestration(order_id: str):
    """
    条件编排: 根据订单状态走不同分支

    场景: 查询订单状态 → 已发货则查物流，未发货则升级处理
    """
    print(f"\n  ▶️  条件编排: 查询 {order_id} 并决定下一步")
    print(f"     条件: search_order → {status == 'shipped'? get_tracking : escalate}")

    # Step 1: 查询订单
    print(f"\n     Step 1: search_order({order_id})")
    order_result = execute_tool("search_order", {"order_id": order_id})
    if not order_result["success"]:
        print(f"     ❌ 失败: {order_result['error']}")
        return
    order = order_result["result"]
    print(f"     ✅ 订单状态: {order['status']}")

    # Step 2: 条件分支
    if order["status"] == "shipped":
        print(f"\n     → 条件: 已发货, 执行物流查询")
        tracking_result = execute_tool("get_tracking", {"tracking_id": order["tracking_id"]})
        if tracking_result["success"]:
            t = tracking_result["result"]
            print(f"     ✅ 物流: {t['location']}, 预计 {t['eta']} 送达")

    elif order["status"] == "processing":
        print(f"\n     → 条件: 处理中, 执行升级处理")
        print(f"     ⚡ [模拟] 发送加急请求...")
        email_result = execute_tool("send_email", {
            "to": "warehouse@company.com",
            "subject": f"订单 {order_id} 加急处理",
            "body": f"客户订单 {order_id} 需要加急处理，请优先安排发货。",
        })
        if email_result["success"]:
            print(f"     ✅ 加急请求已发送")

    else:
        print(f"\n     → 条件: 未知状态, 转人工处理")

    print(f"\n  ✅ 条件编排完成")


# ============================================================
# 4. LLM 驱动的编排（模拟）
# ============================================================

def llm_driven_orchestration(user_input: str, max_steps: int = 5):
    """
    模拟 LLM 驱动的编排 —— LLM 自主决定调用哪些工具、什么顺序
    """
    print(f"\n  ▶️  LLM 驱动编排: '{user_input}'")
    print(f"     LLM 自主决定工具调用顺序")

    messages = [{"role": "user", "content": user_input}]
    step = 0

    while step < max_steps:
        step += 1
        print(f"\n     [步骤 {step}] LLM 分析上下文...")

        # 模拟 LLM 决策
        context = "\n".join(m["content"] for m in messages if "content" in m)

        if "订单" in context and "物流" in context and "通知" in context:
            if not any("search_order" in str(m) for m in messages):
                print(f"     🤖 LLM 决定: 调用 search_order 查询订单")
                result = execute_tool("search_order", {"order_id": "#12345"})
                messages.append({"role": "tool", "content": json.dumps(result)})
                if result["success"] and result["result"].get("tracking_id"):
                    print(f"     ✅ 获取到物流单号: {result['result']['tracking_id']}")
                continue

            if not any("get_tracking" in str(m) for m in messages):
                print(f"     🤖 LLM 决定: 调用 get_tracking 查询物流")
                result = execute_tool("get_tracking", {"tracking_id": "SF123456"})
                messages.append({"role": "tool", "content": json.dumps(result)})
                if result["success"]:
                    print(f"     ✅ 物流信息: {result['result']['location']}")
                continue

            if not any("send_email" in str(m) for m in messages):
                print(f"     🤖 LLM 决定: 调用 send_email 通知客户")
                result = execute_tool("send_email", {
                    "to": "customer@example.com",
                    "subject": "物流通知",
                    "body": "您的订单已到达北京分拣中心",
                })
                messages.append({"role": "tool", "content": json.dumps(result)})
                if result["success"]:
                    print(f"     ✅ 通知已发送")
                print(f"\n     🤖 LLM 生成最终回复: \"已为您查询了订单的物流信息并发送了通知邮件。\"")
                return

        else:
            print(f"     🤖 LLM 决定: 直接回复（不需要工具）")
            break

    print(f"\n  ✅ LLM 驱动编排完成")


# ============================================================
# 5. 步骤限制和循环检测
# ============================================================

class StepLimiter:
    """步骤限制器和循环检测"""

    def __init__(self, max_steps: int = 10):
        self.max_steps = max_steps
        self.steps = 0
        self.call_history: list[tuple[str, str]] = []

    def can_continue(self) -> bool:
        self.steps += 1
        if self.steps > self.max_steps:
            print(f"     ⚠️  超过最大步骤限制 ({self.max_steps})")
            return False
        return True

    def is_looping(self, tool_name: str, args_key: str) -> bool:
        """检测是否在循环调用同一个工具"""
        self.call_history.append((tool_name, args_key))
        recent = self.call_history[-6:]
        same_count = sum(1 for c in recent if c[0] == tool_name and c[1] == args_key)
        if same_count >= 3:
            print(f"     ⚠️  检测到循环: {tool_name} 被重复调用 {same_count} 次")
            return True
        return False


# ============================================================
# 运行演示
# ============================================================

def main():
    print("=" * 70)
    print("  工具调用 —— 方案三：多工具编排")
    print("=" * 70)

    print("""
三种基本编排模式:
  1. 顺序执行: A → B → C (有依赖链)
  2. 并行执行: A || B || C (互不依赖)
  3. 条件执行: if/else 分支
""")

    # 1. 顺序编排
    print(f"\n{'━' * 70}")
    print("📋 场景一: 顺序编排 —— 订单物流查询并通知客户")
    print(f"{'━' * 70}")
    sequential_orchestration("#12345")

    # 2. 并行编排
    print(f"\n{'━' * 70}")
    print("📋 场景二: 并行编排 —— 同时查询天气和股票")
    print(f"{'━' * 70}")
    parallel_orchestration("北京", "AAPL")

    # 3. 条件编排
    print(f"\n{'━' * 70}")
    print("📋 场景三: 条件编排 —— 根据订单状态走不同分支")
    print(f"{'━' * 70}")
    conditional_orchestration("#67890")

    # 4. LLM 驱动编排
    print(f"\n{'━' * 70}")
    print("📋 场景四: LLM 驱动编排")
    print(f"{'━' * 70}")
    llm_driven_orchestration("帮我查一下订单 #12345 的物流，然后通知客户")

    # 5. 步骤限制
    print(f"\n{'━' * 70}")
    print("📋 场景五: 步骤限制和循环检测")
    print(f"{'━' * 70}")
    limiter = StepLimiter(max_steps=5)
    for i in range(7):
        if not limiter.can_continue():
            break
        if limiter.is_looping("search_order", "#12345"):
            print(f"     [步骤 {i+1}] ⛔ 中断循环")
            break
        print(f"     [步骤 {i+1}] ✅ 正常执行")

    # 总结
    print(f"\n{'━' * 70}")
    print("  运行总结")
    print(f"{'━' * 70}")
    print("""
多工具编排的三种基本模式:

  1. 顺序执行:
     一个工具的输出作为下一个工具的输入
     适用: 数据处理管道、有依赖链的任务

  2. 并行执行:
     多个工具同时执行，互不依赖
     适用: 信息聚合、仪表盘、多维度查询

  3. 条件执行:
     根据工具结果决定下一步
     适用: 业务流程、状态机、决策树

  + LLM 驱动编排: LLM 自主决定调用顺序
  + 步骤限制器: 防止 Agent 无限循环

✅ 多个工具协同完成复杂任务
✅ LLM 自主决定调用逻辑
✅ 保护机制防止无限循环
""")
    print(f"💡 下一步: 运行 04-error-handling.py 学习错误处理")


if __name__ == "__main__":
    main()
