# Real-Time Cement Inventory, Reorder & Margin Monitor

An automated **Python + SQLite + GitHub Actions** analytics pipeline built for cement distribution operations. It tracks daily bag dispatches across 5 major cement brands (OPC 43, OPC 53, PPC), monitors supplier cost fluctuations, and flags low-stock SKUs before stockouts occur.

## Live Output
- **Latest Automated Report:** [View Live Report & KPIs](outputs/LATEST_REPORT.md)
- **Live Dashboard:**
  ![Dashboard](outputs/live_inventory_dashboard.png)

## Business Problem Solved
In cement distribution, unmonitored dispatch velocity causes sudden stockouts on fast-moving grades, while unannounced supplier rate hikes silently erode per-bag margins. This pipeline automates daily stock reconciliation and computes **Days of Inventory Remaining (DOI)** using SQL Common Table Expressions (CTEs).

## Tech Stack
- **SQL (SQLite):** Relational schema (`products`, `stock_movements`), CTEs, conditional `CASE` alerting, and margin aggregations.
- **Python (Pandas, Matplotlib, Seaborn):** Automated data ingestion, KPI computation, and visual reporting.
- **GitHub Actions:** Scheduled daily CI/CD execution with automated repository commits.
