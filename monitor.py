import sqlite3
import os
from datetime import datetime, timedelta
import random
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

DB_PATH = "cement_ops.db"
os.makedirs("outputs", exist_ok=True)


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        sku_id TEXT PRIMARY KEY,
        brand TEXT,
        grade TEXT,
        current_stock_bags INTEGER,
        reorder_level_bags INTEGER,
        unit_cost_inr REAL,
        selling_price_inr REAL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS stock_movements (
        movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
        movement_date TEXT,
        sku_id TEXT,
        bags_sold INTEGER,
        bags_received INTEGER,
        unit_cost_inr REAL,
        selling_price_inr REAL,
        FOREIGN KEY (sku_id) REFERENCES products(sku_id)
    )
    """)

    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] == 0:
        initial_products = [
            ("CEM-ULT-53", "UltraTech", "OPC 53", 420, 200, 345.0, 395.0),
            ("CEM-ACC-PPC", "ACC", "PPC", 310, 180, 330.0, 375.0),
            ("CEM-AMB-PPC", "Ambuja", "PPC", 190, 150, 332.0, 378.0),
            ("CEM-SHR-43", "Shree Jung Rodhak", "OPC 43", 260, 140, 320.0, 365.0),
            ("CEM-WON-53", "Wonder Cement", "OPC 53", 145, 120, 338.0, 385.0),
        ]
        cur.executemany(
            "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)", initial_products
        )

        random.seed(42)
        base_date = datetime.now() - timedelta(days=14)
        for day_offset in range(14):
            dt = (base_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")
            for sku, _, _, _, _, cost, price in initial_products:
                sold = random.randint(25, 65)
                received = 150 if day_offset in (4, 10) else 0
                cost_var = cost + random.choice([-2, 0, 0, 3, 5])
                cur.execute(
                    """
                    INSERT INTO stock_movements
                    (movement_date, sku_id, bags_sold, bags_received, unit_cost_inr, selling_price_inr)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (dt, sku, sold, received, cost_var, price),
                )

    conn.commit()
    return conn


def ingest_daily_run(conn):
    """Appends today's live operational snapshot & updates stock levels."""
    today = datetime.now().strftime("%Y-%m-%d")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM stock_movements WHERE movement_date = ?", (today,))
    if cur.fetchone()[0] > 0:
        return

    products = pd.read_sql("SELECT * FROM products", conn)
    for _, row in products.iterrows():
        sold = random.randint(28, 60)
        received = 200 if row["current_stock_bags"] < row["reorder_level_bags"] else 0
        new_cost = round(row["unit_cost_inr"] + random.choice([-1.5, 0.0, 2.5]), 2)
        new_stock = max(0, int(row["current_stock_bags"] - sold + received))

        cur.execute(
            """
            INSERT INTO stock_movements
            (movement_date, sku_id, bags_sold, bags_received, unit_cost_inr, selling_price_inr)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (today, row["sku_id"], sold, received, new_cost, row["selling_price_inr"]),
        )
        cur.execute(
            """
            UPDATE products
            SET current_stock_bags = ?, unit_cost_inr = ?
            WHERE sku_id = ?
            """,
            (new_stock, new_cost, row["sku_id"]),
        )
    conn.commit()


def run_sql_analytics(conn):
    query = """
    WITH velocity AS (
        SELECT
            sku_id,
            ROUND(AVG(bags_sold), 1) AS avg_daily_sales,
            SUM(bags_sold) AS total_bags_sold,
            ROUND(SUM((selling_price_inr - unit_cost_inr) * bags_sold), 2) AS realized_profit_inr
        FROM stock_movements
        GROUP BY sku_id
    )
    SELECT
        p.sku_id,
        p.brand || ' (' || p.grade || ')' AS product_name,
        p.current_stock_bags,
        p.reorder_level_bags,
        v.avg_daily_sales,
        ROUND(p.current_stock_bags / NULLIF(v.avg_daily_sales, 0), 1) AS days_of_inventory,
        ROUND(p.selling_price_inr - p.unit_cost_inr, 2) AS net_margin_per_bag,
        ROUND(((p.selling_price_inr - p.unit_cost_inr) / p.selling_price_inr) * 100, 1) AS margin_pct,
        v.total_bags_sold,
        v.realized_profit_inr,
        CASE
            WHEN p.current_stock_bags <= p.reorder_level_bags THEN 'REORDER NOW'
            WHEN (p.current_stock_bags / NULLIF(v.avg_daily_sales, 0)) <= 4.0 THEN 'WATCHLIST'
            ELSE 'HEALTHY'
        END AS stock_status
    FROM products p
    JOIN velocity v ON p.sku_id = v.sku_id
    ORDER BY days_of_inventory ASC;
    """
    return pd.read_sql(query, conn)


def generate_dashboard(df, conn):
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    colors = [
        "#d9534f" if s == "REORDER NOW" else "#f0ad4e" if s == "WATCHLIST" else "#2e7d32"
        for s in df["stock_status"]
    ]
    axes[0].barh(df["product_name"], df["days_of_inventory"], color=colors)
    axes[0].axvline(4.0, color="#333333", linestyle="--", linewidth=1.2, label="4-Day Safety Buffer")
    axes[0].set_title("Days of Inventory Remaining by Brand", fontweight="bold")
    axes[0].set_xlabel("Days of Stock Left")
    axes[0].legend()

    trend_df = pd.read_sql(
        """
        SELECT movement_date,
               SUM((selling_price_inr - unit_cost_inr) * bags_sold) AS daily_profit
        FROM stock_movements
        GROUP BY movement_date
        ORDER BY movement_date ASC
        """,
        conn,
    )
    axes[1].plot(trend_df["movement_date"], trend_df["daily_profit"], marker="o", color="#1565c0", linewidth=2)
    axes[1].set_title("Daily Net Margin Trend (INR)", fontweight="bold")
    axes[1].set_ylabel("Net Margin (Rs.)")
    axes[1].tick_params(axis="x", rotation=45)

    plt.tight_layout()
    plt.savefig("outputs/live_inventory_dashboard.png", dpi=150)
    plt.close()


def write_status_report(df):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    total_profit = df["realized_profit_inr"].sum()
    total_bags = df["total_bags_sold"].sum()
    alerts = df[df["stock_status"] != "HEALTHY"]

    md = f"""# Live Cement Inventory & Margin Report
**Last Automated Sync:** `{now_str}`

## Executive KPIs
- **Total Bags Dispatched:** {total_bags:,} bags
- **Total Realized Net Margin:** Rs. {total_profit:,.2f}
- **SKUs Requiring Action:** {len(alerts)} of {len(df)}

## Current SKU Status Table
{df.to_markdown(index=False)}

## Visual Dashboard
![Live Inventory Dashboard](live_inventory_dashboard.png)
"""
    with open("outputs/LATEST_REPORT.md", "w", encoding="utf-8") as f:
        f.write(md)


if __name__ == "__main__":
    connection = init_db()
    ingest_daily_run(connection)
    summary_df = run_sql_analytics(connection)
    generate_dashboard(summary_df, connection)
    write_status_report(summary_df)
    print(summary_df.to_string(index=False))
    connection.close()
