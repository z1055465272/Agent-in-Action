#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据分析 Agent - NL2SQL 与数据可视化
========================================

本模块演示了数据分析 Agent 的核心流程：
1. NL2SQL：自然语言转 SQL
2. SQL 执行与安全检查
3. 结果格式化与解释
4. 可视化建议

运行方式：
    PYTHONIOENCODING=utf-8 python 04-data-analysis.py

无需 API Key，使用模拟的 LLM 调用。
"""

import json
import re
import random
import time
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime, timedelta


# ============================================================
# 模拟数据库
# ============================================================

class MockDatabase:
    """模拟数据库，存储示例数据。"""

    def __init__(self):
        # 订单表
        self.tables = {
            "orders": {
                "columns": [
                    ("id", "BIGINT", "主键"),
                    ("user_id", "BIGINT", "用户 ID"),
                    ("product_name", "VARCHAR(100)", "产品名称"),
                    ("category", "VARCHAR(50)", "产品类别"),
                    ("amount", "DECIMAL(10,2)", "订单金额"),
                    ("status", "VARCHAR(20)", "订单状态"),
                    ("created_at", "DATETIME", "创建时间"),
                ],
                "data": self._generate_orders(),
            },
            "users": {
                "columns": [
                    ("id", "BIGINT", "用户 ID"),
                    ("name", "VARCHAR(50)", "用户姓名"),
                    ("city", "VARCHAR(50)", "所在城市"),
                    ("age", "INT", "年龄"),
                    ("vip_level", "VARCHAR(20)", "VIP 等级"),
                    ("registered_at", "DATETIME", "注册时间"),
                ],
                "data": self._generate_users(),
            },
        }

    def _generate_orders(self) -> List[Dict]:
        """生成模拟订单数据。"""
        products = [
            ("iPhone 15 Pro", "电子产品"),
            ("MacBook Air", "电子产品"),
            ("AirPods Pro", "电子产品"),
            ("运动鞋", "服装"),
            ("羽绒服", "服装"),
            ("休闲裤", "服装"),
            ("有机蔬菜", "食品"),
            ("进口水果", "食品"),
            ("坚果礼盒", "食品"),
            ("台灯", "家居"),
            ("收纳箱", "家居"),
            ("抱枕", "家居"),
        ]
        statuses = ["pending", "paid", "shipped", "completed", "cancelled"]

        orders = []
        base_date = datetime(2024, 1, 1)

        for i in range(1, 101):
            product_name, category = products[i % len(products)]
            days_offset = random.randint(0, 60)
            created_at = base_date + timedelta(days=days_offset)

            orders.append({
                "id": i,
                "user_id": random.randint(1001, 1020),
                "product_name": product_name,
                "category": category,
                "amount": round(random.uniform(10, 9999), 2),
                "status": random.choice(statuses),
                "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            })

        # 排序
        orders.sort(key=lambda x: x["id"])
        return orders

    def _generate_users(self) -> List[Dict]:
        """生成模拟用户数据。"""
        cities = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京"]
        levels = ["普通", "黄金", "铂金", "钻石"]

        users = []
        for i in range(1001, 1021):
            days_offset = random.randint(-365, -30)
            registered_at = datetime(2024, 1, 1) + timedelta(days=days_offset)

            users.append({
                "id": i,
                "name": f"用户{i}",
                "city": random.choice(cities),
                "age": random.randint(18, 60),
                "vip_level": random.choice(levels),
                "registered_at": registered_at.strftime("%Y-%m-%d %H:%M:%S"),
            })

        return users

    def get_schema(self) -> str:
        """获取数据库 Schema 信息。"""
        parts = []
        for table_name, table_info in self.tables.items():
            parts.append(f"表名: {table_name}")
            parts.append("字段:")
            for col_name, col_type, col_desc in table_info["columns"]:
                parts.append(f"  - {col_name} ({col_type}, {col_desc})")
            parts.append("")
        return "\n".join(parts)

    def execute(self, sql: str) -> Dict:
        """模拟 SQL 执行（简化实现）。

        实际项目中使用数据库驱动执行 SQL，
        这里通过解析 SQL 的关键信息返回模拟结果。

        Args:
            sql: SQL 语句

        Returns:
            执行结果
        """
        print(f"[数据库] 执行 SQL: {sql[:80]}...")
        time.sleep(0.3)  # 模拟查询延迟

        # 简单的 SQL 解析执行
        sql_upper = sql.upper()

        # 安全检查：只允许 SELECT
        if not sql_upper.strip().startswith("SELECT"):
            return {"error": "只允许 SELECT 查询"}

        # 检查是否包含聚合函数
        has_aggregation = any(
            func in sql_upper
            for func in ["SUM(", "COUNT(", "AVG(", "MAX(", "MIN("]
        )

        if has_aggregation:
            return self._execute_aggregation(sql)
        else:
            return self._execute_select(sql)

    def _execute_select(self, sql: str) -> Dict:
        """执行 SELECT 查询。"""
        # 简单模拟：返回 orders 表的前 5 条
        limit = 5
        data = self.tables["orders"]["data"][:limit]

        return {
            "columns": ["id", "product_name", "category", "amount", "status", "created_at"],
            "rows": [
                [d["id"], d["product_name"], d["category"], d["amount"], d["status"], d["created_at"]]
                for d in data
            ],
            "row_count": len(data),
            "execution_time": f"{random.uniform(0.01, 0.1):.3f}s",
        }

    def _execute_aggregation(self, sql: str) -> Dict:
        """执行聚合查询。"""
        # 模拟聚合结果
        data = self.tables["orders"]["data"]

        # 按类别分组
        category_groups: Dict[str, List[Dict]] = {}
        for d in data:
            cat = d["category"]
            if cat not in category_groups:
                category_groups[cat] = []
            category_groups[cat].append(d)

        rows = []
        for category, items in category_groups.items():
            amounts = [item["amount"] for item in items]
            rows.append([
                category,
                len(items),
                round(sum(amounts), 2),
                round(sum(amounts) / len(amounts), 2),
                round(min(amounts), 2),
                round(max(amounts), 2),
            ])

        return {
            "columns": ["category", "order_count", "total_amount", "avg_amount", "min_amount", "max_amount"],
            "rows": rows,
            "row_count": len(rows),
            "execution_time": f"{random.uniform(0.05, 0.3):.3f}s",
        }


# ============================================================
# 模拟 NL2SQL 模型
# ============================================================

def simulate_nl2sql(natural_query: str, schema: str) -> str:
    """模拟 NL2SQL 模型，将自然语言转换为 SQL。

    实际项目中会调用 GPT-4 等模型，
    这里基于关键词匹配生成对应的 SQL。

    Args:
        natural_query: 自然语言查询
        schema: 数据库 Schema 信息

    Returns:
        生成的 SQL 语句
    """
    print(f"[NL2SQL] 转换查询: {natural_query}")

    query_lower = natural_query.lower()

    # 基于关键词匹配生成 SQL
    if "各产品类别" in query_lower or "按类别" in query_lower:
        if "销售额" in query_lower or "金额" in query_lower or "销售" in query_lower:
            sql = (
                "SELECT category AS '产品类别', "
                "COUNT(*) AS '订单数', "
                "SUM(amount) AS '总销售额', "
                "AVG(amount) AS '平均金额' "
                "FROM orders "
                "GROUP BY category "
                "ORDER BY SUM(amount) DESC"
            )
        else:
            sql = (
                "SELECT category AS '产品类别', COUNT(*) AS '订单数' "
                "FROM orders "
                "GROUP BY category "
                "ORDER BY COUNT(*) DESC"
            )

    elif "上个月" in query_lower or "上月" in query_lower:
        sql = (
            "SELECT category AS '产品类别', "
            "SUM(amount) AS '总销售额' "
            "FROM orders "
            "WHERE created_at >= '2023-12-01' AND created_at < '2024-01-01' "
            "GROUP BY category "
            "ORDER BY SUM(amount) DESC"
        )

    elif "销售额" in query_lower or "总金额" in query_lower or "总收入" in query_lower:
        sql = (
            "SELECT SUM(amount) AS '总销售额', "
            "COUNT(*) AS '总订单数', "
            "AVG(amount) AS '平均订单金额' "
            "FROM orders "
            "WHERE status != 'cancelled'"
        )

    elif "订单" in query_lower:
        if "状态" in query_lower:
            sql = (
                "SELECT status AS '订单状态', COUNT(*) AS '订单数' "
                "FROM orders "
                "GROUP BY status "
                "ORDER BY COUNT(*) DESC"
            )
        else:
            sql = (
                "SELECT id, product_name, amount, status, created_at "
                "FROM orders "
                "ORDER BY created_at DESC "
                "LIMIT 10"
            )

    elif "用户" in query_lower:
        if "城市" in query_lower:
            sql = (
                "SELECT city AS '城市', COUNT(*) AS '用户数' "
                "FROM users "
                "GROUP BY city "
                "ORDER BY COUNT(*) DESC"
            )
        else:
            sql = (
                "SELECT name, city, age, vip_level "
                "FROM users "
                "ORDER BY id"
            )

    else:
        # 默认查询
        sql = (
            "SELECT category AS '产品类别', "
            "COUNT(*) AS '订单数', "
            "SUM(amount) AS '总销售额' "
            "FROM orders "
            "GROUP BY category "
            "ORDER BY SUM(amount) DESC"
        )

    print(f"[NL2SQL] 生成 SQL: {sql}")
    return sql


# ============================================================
# 结果解释与可视化
# ============================================================

def simulate_result_explanation(query: str, result: Dict) -> str:
    """模拟 LLM 对查询结果的解释。

    Args:
        query: 用户原始查询
        result: 查询结果

    Returns:
        自然语言解释
    """
    print("[结果解释] 正在生成解释...")

    if "error" in result:
        return f"查询执行出错：{result['error']}"

    columns = result.get("columns", [])
    rows = result.get("rows", [])

    if not rows:
        return "查询结果为空，没有找到匹配的数据。"

    # 根据查询内容生成解释
    if "总销售额" in str(columns):
        total = rows[0][1] if len(rows) > 0 else 0
        count = rows[0][2] if len(rows[0]) > 2 else 0
        return (
            f"**查询结果分析**\n\n"
            f"根据数据查询，总销售额为 **¥{total:,.2f}**，"
            f"共 {count} 笔订单，平均订单金额为 ¥{total/count if count else 0:,.2f}。\n\n"
            f"数据已按产品类别分组，可进一步查看各类别详细数据。"
        )

    elif "产品类别" in str(columns):
        parts = ["**各产品类别销售数据**：\n"]
        for i, row in enumerate(rows, 1):
            category = row[0]
            details = []
            for j, col in enumerate(columns):
                if j == 0:
                    continue
                val = row[j]
                if isinstance(val, (int, float)):
                    details.append(f"{col}: {val:,.2f}" if isinstance(val, float) else f"{col}: {val}")
                else:
                    details.append(f"{col}: {val}")
            parts.append(f"{i}. **{category}**：{'，'.join(details)}")

        parts.append(f"\n共查询到 {len(rows)} 个类别，总记录数：{result.get('row_count', 0)} 条。")
        return "\n".join(parts)

    else:
        # 通用解释
        return (
            f"**查询结果**\n\n"
            f"共返回 {result.get('row_count', 0)} 条记录，"
            f"耗时 {result.get('execution_time', 'N/A')}。\n"
            f"列信息：{'、'.join(columns)}"
        )


def suggest_visualization(result: Dict) -> str:
    """根据查询结果推荐可视化图表类型。

    Args:
        result: 查询结果

    Returns:
        图表建议
    """
    columns = result.get("columns", [])
    rows = result.get("rows", [])

    if not rows:
        return "数据为空，无需可视化。"

    # 判断是否有类别和数值列
    has_category = any("类别" in col or "状态" in col or "城市" in col for col in columns)
    has_numeric = any(isinstance(row[-1], (int, float)) for row in rows)

    if has_category and has_numeric:
        return (
            "**推荐可视化**：柱状图\n\n"
            "X 轴：类别名称\n"
            "Y 轴：数值指标\n"
            "适用场景：各类别数据对比"
        )
    elif len(rows) <= 5 and has_numeric:
        return (
            "**推荐可视化**：饼图\n\n"
            "显示各类别占比，直观展示分布情况"
        )
    else:
        return (
            "**推荐可视化**：表格展示\n\n"
            "数据维度较多，表格展示最为清晰"
        )


# ============================================================
# 数据分析 Agent 主类
# ============================================================

class DataAnalysisAgent:
    """数据分析 Agent 主类。"""

    def __init__(self):
        self.database = MockDatabase()
        self.conversation_history: List[Dict] = []

    def query(self, natural_query: str) -> Dict:
        """执行一次完整的数据分析查询。

        Args:
            natural_query: 自然语言查询

        Returns:
            包含 SQL、结果、解释和可视化建议的字典
        """
        print(f"\n{'='*60}")
        print(f"  用户查询: {natural_query}")
        print(f"{'='*60}")

        # 记录历史
        self.conversation_history.append({"role": "user", "content": natural_query})

        # 1. NL2SQL
        schema = self.database.get_schema()
        sql = simulate_nl2sql(natural_query, schema)

        # 2. 执行 SQL
        result = self.database.execute(sql)

        # 3. 结果解释
        explanation = simulate_result_explanation(natural_query, result)

        # 4. 可视化建议
        viz = suggest_visualization(result)

        response = {
            "sql": sql,
            "result": result,
            "explanation": explanation,
            "visualization": viz,
        }

        self.conversation_history.append({"role": "assistant", "content": str(response)})

        return response

    def interactive_query(self, natural_query: str) -> None:
        """交互式查询，打印格式化结果。"""
        response = self.query(natural_query)

        print(f"\n[生成的 SQL]\n{response['sql']}")

        print(f"\n[查询结果]")
        result = response["result"]
        if "error" in result:
            print(f"  错误: {result['error']}")
        else:
            columns = result.get("columns", [])
            rows = result.get("rows", [])
            print(f"  列: {columns}")
            print(f"  行数: {result.get('row_count', 0)}")
            print(f"  耗时: {result.get('execution_time', 'N/A')}")
            for row in rows[:5]:  # 只显示前 5 行
                print(f"  {row}")

        print(f"\n[数据解读]\n{response['explanation']}")

        print(f"\n[可视化建议]\n{response['visualization']}")


# ============================================================
# 安全过滤器
# ============================================================

class SQLSecurityFilter:
    """SQL 安全过滤器。"""

    @staticmethod
    def validate(sql: str) -> bool:
        """验证 SQL 语句是否安全。

        Args:
            sql: SQL 语句

        Returns:
            True 表示通过安全检查
        """
        sql_upper = sql.upper().strip()

        # 只允许 SELECT
        if not sql_upper.startswith("SELECT"):
            print(f"[安全过滤器] 拒绝: 非 SELECT 语句")
            return False

        # 禁止危险操作
        dangerous_keywords = [
            "DROP", "DELETE", "UPDATE", "INSERT", "ALTER",
            "CREATE", "TRUNCATE", "EXEC", "EXECUTE",
        ]
        for keyword in dangerous_keywords:
            if keyword in sql_upper and keyword not in ("SELECT",):
                print(f"[安全过滤器] 拒绝: 包含危险关键词 {keyword}")
                return False

        # 禁止系统表
        system_tables = [
            "INFORMATION_SCHEMA", "MYSQL.", "PG_", "SYSTEM.",
        ]
        for table in system_tables:
            if table in sql_upper:
                print(f"[安全过滤器] 拒绝: 访问系统表")
                return False

        print("[安全过滤器] 通过")
        return True


# ============================================================
# 主程序
# ============================================================

def main():
    """主函数：演示数据分析 Agent 的完整流程。"""

    agent = DataAnalysisAgent()
    security = SQLSecurityFilter()

    print("=" * 60)
    print("  数据分析 Agent 演示")
    print("=" * 60)

    print(f"\n[数据库 Schema]")
    print(agent.database.get_schema())

    # 测试查询列表
    test_queries = [
        "查询各产品类别的销售额",
        "查询总销售额和订单数",
        "查询最近的订单",
        "查询各城市的用户数",
    ]

    for i, query in enumerate(test_queries, 1):
        print(f"\n\n{'='*60}")
        print(f"  查询 #{i}")
        print(f"{'='*60}")

        agent.interactive_query(query)

    print(f"\n\n{'='*60}")
    print("  安全过滤器测试")
    print(f"{'='*60}")

    test_sqls = [
        "SELECT * FROM orders",
        "DROP TABLE orders",
        "DELETE FROM orders WHERE id = 1",
        "SELECT * FROM information_schema.tables",
    ]

    for sql in test_sqls:
        result = "通过" if security.validate(sql) else "拒绝"
        print(f"  [{result}] {sql}")

    print(f"\n{'='*60}")
    print("  演示结束")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
