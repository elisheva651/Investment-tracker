# Investment Tracker Dashboard — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python tool that reads investment data from a Google Sheet and generates an interactive HTML dashboard with charts, launchable via a .bat file.

**Architecture:** Single Python script (`tracker.py`) fetches two CSV tabs from a published Google Sheet, computes per-fund and portfolio-level metrics, then renders a self-contained HTML file with inline CSS (dark theme) and Chart.js charts. A `.bat` launcher runs the script and opens the result in the default browser.

**Tech Stack:** Python 3.6+, `requests` library, `csv` stdlib module, Chart.js (CDN), HTML/CSS/JS

---

## File Map

| File | Responsibility |
|------|----------------|
| `config.example.json` | Template config for new users |
| `config.json` | User's actual config (gitignored) |
| `tracker.py` | Main script: fetch, compute, render |
| `dashboard.html` | Generated output (gitignored) |
| `run.bat` | Windows launcher |
| `requirements.txt` | Python dependencies |
| `.gitignore` | Ignore config.json and dashboard.html |
| `README.md` | Setup + usage instructions |

All files live in: `C:\Users\elisheva.morgenstern\Desktop\elisheva\investment-tracker\`

---

### Task 1: Project Scaffolding

**Files:**
- Create: `config.example.json`
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `run.bat`

- [ ] **Step 1: Create `config.example.json`**

```json
{
    "sheet_id": "YOUR_GOOGLE_SHEET_ID_HERE",
    "currency": "ILS",
    "currency_symbol": "₪"
}
```

- [ ] **Step 2: Create `requirements.txt`**

```
requests
```

- [ ] **Step 3: Create `.gitignore`**

```
config.json
dashboard.html
__pycache__/
*.pyc
.superpowers/
```

- [ ] **Step 4: Create `run.bat`**

```bat
@echo off
cd /d "%~dp0"
python tracker.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Failed to generate dashboard. Check the error above.
    pause
    exit /b 1
)
start "" "dashboard.html"
```

`cd /d "%~dp0"` ensures it works no matter where the .bat is launched from. Error check prevents opening a stale dashboard if the script fails.

- [ ] **Step 5: Install dependency**

Run: `pip install requests`

- [ ] **Step 6: Commit**

```bash
git init
git add config.example.json requirements.txt .gitignore run.bat
git commit -m "chore: project scaffolding — config template, requirements, launcher"
```

---

### Task 2: Data Fetching & Parsing

**Files:**
- Create: `tracker.py` (initial version — fetch + parse only)

- [ ] **Step 1: Create `tracker.py` with config loading and CSV fetching**

```python
import csv
import json
import sys
from datetime import datetime
from io import StringIO
from pathlib import Path

import requests

SCRIPT_DIR = Path(__file__).parent


def load_config():
    config_path = SCRIPT_DIR / "config.json"
    if not config_path.exists():
        print("ERROR: config.json not found.")
        print("Copy config.example.json to config.json and set your Google Sheet ID.")
        sys.exit(1)
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def fetch_sheet_csv(sheet_id, tab_name):
    url = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        f"/gviz/tq?tqx=out:csv&sheet={tab_name}"
    )
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.text


def parse_funds(csv_text):
    reader = csv.DictReader(StringIO(csv_text))
    funds = []
    for row in reader:
        funds.append({
            "provider": row["provider"].strip(),
            "fund_name": row["fund_name"].strip(),
            "type": row["type"].strip(),
        })
    return funds


def parse_transactions(csv_text):
    reader = csv.DictReader(StringIO(csv_text))
    transactions = []
    for row in reader:
        date_str = row["date"].strip()
        if not date_str:
            continue
        tx = {
            "date": date_str,
            "fund_name": row["fund_name"].strip(),
            "type": row["type"].strip(),
            "amount": float(row["amount"].strip()) if row.get("amount", "").strip() else 0,
            "current_value": float(row["current_value"].strip()) if row.get("current_value", "").strip() else 0,
            "notes": row.get("notes", "").strip(),
        }
        transactions.append(tx)
    transactions.sort(key=lambda t: t["date"])
    return transactions
```

- [ ] **Step 2: Create a test config and verify fetching works**

Create `config.json` with a real Google Sheet ID (the user will provide this). For now, add a print-based smoke test at the bottom of `tracker.py`:

```python
if __name__ == "__main__":
    config = load_config()
    sheet_id = config["sheet_id"]

    print(f"Fetching data from Google Sheet: {sheet_id}")

    try:
        funds_csv = fetch_sheet_csv(sheet_id, "Funds")
        transactions_csv = fetch_sheet_csv(sheet_id, "Transactions")
    except requests.RequestException as e:
        print(f"ERROR: Could not fetch Google Sheet: {e}")
        sys.exit(1)

    funds = parse_funds(funds_csv)
    transactions = parse_transactions(transactions_csv)

    print(f"Loaded {len(funds)} funds, {len(transactions)} transactions")
    for f in funds:
        print(f"  - {f['provider']} / {f['fund_name']} ({f['type']})")
```

Run: `python tracker.py`
Expected: Prints fund list from the Google Sheet (or error if sheet not set up yet).

- [ ] **Step 3: Commit**

```bash
git add tracker.py
git commit -m "feat: data fetching — load config, fetch Google Sheet CSVs, parse funds and transactions"
```

---

### Task 3: Metric Calculations

**Files:**
- Modify: `tracker.py` — add `compute_fund_metrics()` and `compute_portfolio_metrics()`

- [ ] **Step 1: Add fund-level metric computation**

Add these functions above the `if __name__` block in `tracker.py`:

```python
def compute_fund_metrics(funds, transactions):
    fund_names = {f["fund_name"] for f in funds}
    metrics = {}

    for fund in funds:
        name = fund["fund_name"]
        fund_txs = [t for t in transactions if t["fund_name"] == name]

        total_deposited = sum(
            t["amount"] for t in fund_txs if t["type"] == "deposit"
        )
        total_withdrawn = sum(
            t["amount"] for t in fund_txs if t["type"] == "withdrawal"
        )
        net_deposited = total_deposited - total_withdrawn

        value_updates = [t for t in fund_txs if t["type"] == "value_update"]
        current_value = value_updates[-1]["current_value"] if value_updates else None
        last_update = value_updates[-1]["date"] if value_updates else None

        if current_value is not None and net_deposited > 0:
            profit = current_value - net_deposited
            return_pct = (profit / net_deposited) * 100
        else:
            profit = None
            return_pct = None

        deposits_by_month = {}
        for t in fund_txs:
            if t["type"] == "deposit":
                month_key = t["date"][:7]  # "YYYY-MM"
                deposits_by_month[month_key] = deposits_by_month.get(month_key, 0) + t["amount"]

        value_history = [
            {"date": t["date"], "value": t["current_value"]}
            for t in fund_txs if t["type"] == "value_update"
        ]

        metrics[name] = {
            "provider": fund["provider"],
            "fund_name": name,
            "type": fund["type"],
            "total_deposited": net_deposited,
            "current_value": current_value,
            "profit": profit,
            "return_pct": return_pct,
            "last_update": last_update,
            "deposits_by_month": deposits_by_month,
            "value_history": value_history,
        }

    # Warn about unmatched transactions
    for t in transactions:
        if t["fund_name"] not in fund_names:
            print(f"WARNING: Transaction for unknown fund '{t['fund_name']}' — skipping")

    return metrics


def compute_portfolio_metrics(fund_metrics):
    funds_with_value = [m for m in fund_metrics.values() if m["current_value"] is not None]
    total_value = sum(m["current_value"] for m in funds_with_value)
    total_deposited = sum(m["total_deposited"] for m in fund_metrics.values())
    total_profit = total_value - total_deposited if total_deposited > 0 else 0
    return_pct = (total_profit / total_deposited * 100) if total_deposited > 0 else 0

    # Group by provider
    providers = {}
    for m in fund_metrics.values():
        prov = m["provider"]
        if prov not in providers:
            providers[prov] = []
        providers[prov].append(m)

    # Cumulative deposit timeline (all funds combined, by month)
    all_months = set()
    for m in fund_metrics.values():
        all_months.update(m["deposits_by_month"].keys())
    all_months = sorted(all_months)

    cumulative_deposited = []
    running = 0
    for month in all_months:
        for m in fund_metrics.values():
            running += m["deposits_by_month"].get(month, 0)
        cumulative_deposited.append({"month": month, "total": running})

    return {
        "total_value": total_value,
        "total_deposited": total_deposited,
        "total_profit": total_profit,
        "return_pct": return_pct,
        "providers": providers,
        "cumulative_deposited": cumulative_deposited,
    }
```

- [ ] **Step 2: Update the `__main__` block to print metrics**

Replace the print loop at the bottom of `tracker.py` with:

```python
if __name__ == "__main__":
    config = load_config()
    sheet_id = config["sheet_id"]
    currency_symbol = config.get("currency_symbol", "₪")

    print(f"Fetching data from Google Sheet...")

    try:
        funds_csv = fetch_sheet_csv(sheet_id, "Funds")
        transactions_csv = fetch_sheet_csv(sheet_id, "Transactions")
    except requests.RequestException as e:
        print(f"ERROR: Could not fetch Google Sheet: {e}")
        sys.exit(1)

    funds = parse_funds(funds_csv)
    transactions = parse_transactions(transactions_csv)
    print(f"Loaded {len(funds)} funds, {len(transactions)} transactions")

    fund_metrics = compute_fund_metrics(funds, transactions)
    portfolio = compute_portfolio_metrics(fund_metrics)

    print(f"\nPortfolio: {currency_symbol}{portfolio['total_value']:,.0f}")
    print(f"Deposited: {currency_symbol}{portfolio['total_deposited']:,.0f}")
    print(f"Profit: {currency_symbol}{portfolio['total_profit']:,.0f} ({portfolio['return_pct']:.1f}%)")
    for provider, provider_funds in portfolio["providers"].items():
        print(f"\n{provider}:")
        for m in provider_funds:
            val = f"{currency_symbol}{m['current_value']:,.0f}" if m["current_value"] else "No value"
            ret = f"{m['return_pct']:+.1f}%" if m["return_pct"] is not None else "N/A"
            print(f"  {m['fund_name']}: {val} ({ret})")
```

Run: `python tracker.py`
Expected: Prints portfolio summary with per-fund metrics.

- [ ] **Step 3: Commit**

```bash
git add tracker.py
git commit -m "feat: metric calculations — per-fund P&L, portfolio totals, provider grouping"
```

---

### Task 4: HTML Dashboard Generation

**Files:**
- Modify: `tracker.py` — add `generate_dashboard()` function

This is the largest task. The function builds a self-contained HTML string with inline CSS, embedded data, and Chart.js charts.

- [ ] **Step 1: Add the `generate_dashboard()` function to `tracker.py`**

Add this function above the `if __name__` block:

```python
def generate_dashboard(portfolio, fund_metrics, config):
    currency_symbol = config.get("currency_symbol", "₪")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    def fmt(value):
        if value is None:
            return "—"
        return f"{currency_symbol}{value:,.0f}"

    def fmt_pct(value):
        if value is None:
            return "N/A"
        sign = "+" if value >= 0 else ""
        return f"{sign}{value:.1f}%"

    def color(value):
        if value is None:
            return "#888"
        return "#4ade80" if value >= 0 else "#f87171"

    # Build provider sections HTML
    provider_sections = ""
    provider_chart_configs = []
    chart_colors = ["#6366f1", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316"]

    for i, (provider, provider_funds) in enumerate(portfolio["providers"].items()):
        fund_rows = ""
        pie_labels = []
        pie_values = []
        pie_colors = []

        for j, m in enumerate(provider_funds):
            val = fmt(m["current_value"])
            ret = fmt_pct(m["return_pct"])
            clr = color(m["return_pct"])
            fund_rows += f"""
                <div style="display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid #333;">
                    <div>
                        <span style="color:#e2e8f0;">{m['fund_name']}</span>
                        <span style="color:#64748b;font-size:12px;margin-left:8px;">{m['type']}</span>
                    </div>
                    <div style="text-align:right;">
                        <span style="color:{clr};font-weight:600;">{val}</span>
                        <span style="color:{clr};font-size:13px;margin-left:8px;">{ret}</span>
                    </div>
                </div>"""

            if m["current_value"] is not None:
                pie_labels.append(m["fund_name"])
                pie_values.append(m["current_value"])
                pie_colors.append(chart_colors[j % len(chart_colors)])

        chart_id = f"pie_{i}"
        provider_chart_configs.append({
            "id": chart_id,
            "labels": pie_labels,
            "values": pie_values,
            "colors": pie_colors,
        })

        prov_total = sum(m["current_value"] for m in provider_funds if m["current_value"])
        provider_sections += f"""
            <div style="flex:1;background:#1e1e2e;border-radius:12px;padding:20px;min-width:300px;">
                <h2 style="color:#e2e8f0;margin:0 0 4px 0;font-size:18px;">{provider}</h2>
                <div style="color:#64748b;font-size:13px;margin-bottom:16px;">Total: {fmt(prov_total)}</div>
                {fund_rows}
                <div style="margin-top:20px;display:flex;justify-content:center;">
                    <canvas id="{chart_id}" width="200" height="200"></canvas>
                </div>
            </div>"""

    # Build value-over-time data: collect all value_update dates, plot total value and total deposited at each date
    all_value_dates = set()
    for m in fund_metrics.values():
        for vh in m["value_history"]:
            all_value_dates.add(vh["date"])
    all_value_dates = sorted(all_value_dates)

    value_over_time_labels = []
    value_over_time_values = []
    deposited_over_time_values = []

    for date in all_value_dates:
        total_val = 0
        total_dep = 0
        for m in fund_metrics.values():
            # Last known value at or before this date
            last_val = None
            for vh in m["value_history"]:
                if vh["date"] <= date:
                    last_val = vh["value"]
            if last_val is not None:
                total_val += last_val

            # Deposits up to this date
            for month, amt in m["deposits_by_month"].items():
                if month <= date[:7]:
                    total_dep += amt

        value_over_time_labels.append(date)
        value_over_time_values.append(total_val)
        deposited_over_time_values.append(total_dep)

    # Build deposit timeline data (monthly, per fund, stacked)
    all_months = set()
    fund_names_ordered = []
    for m in fund_metrics.values():
        fund_names_ordered.append(m["fund_name"])
        all_months.update(m["deposits_by_month"].keys())
    all_months = sorted(all_months)

    deposit_datasets_js = ""
    for idx, name in enumerate(fund_names_ordered):
        m = fund_metrics[name]
        data_points = [m["deposits_by_month"].get(month, 0) for month in all_months]
        c = chart_colors[idx % len(chart_colors)]
        deposit_datasets_js += f"""{{
            label: '{name}',
            data: {data_points},
            backgroundColor: '{c}',
        }},"""

    # Pie chart JS
    pie_charts_js = ""
    for pc in provider_chart_configs:
        pie_charts_js += f"""
        new Chart(document.getElementById('{pc["id"]}'), {{
            type: 'doughnut',
            data: {{
                labels: {json.dumps(pc["labels"])},
                datasets: [{{
                    data: {pc["values"]},
                    backgroundColor: {json.dumps(pc["colors"])},
                    borderWidth: 0,
                }}]
            }},
            options: {{
                responsive: false,
                plugins: {{
                    legend: {{ labels: {{ color: '#94a3b8', font: {{ size: 11 }} }} }}
                }}
            }}
        }});"""

    profit_color = color(portfolio["total_profit"])

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Investment Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ background: #0f0f1a; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; padding: 24px; }}
        .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
        .summary-card {{ background: #1e1e2e; border-radius: 12px; padding: 20px; text-align: center; }}
        .summary-label {{ color: #64748b; font-size: 12px; text-transform: uppercase; letter-spacing: 1px; }}
        .summary-value {{ font-size: 28px; font-weight: 700; margin-top: 8px; }}
        .providers {{ display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }}
        .charts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 24px; }}
        .chart-box {{ background: #1e1e2e; border-radius: 12px; padding: 20px; }}
        .chart-box h3 {{ color: #e2e8f0; font-size: 15px; margin-bottom: 16px; }}
        .footer {{ text-align: center; color: #475569; font-size: 12px; padding: 16px 0; }}
        @media (max-width: 768px) {{
            .summary {{ grid-template-columns: repeat(2, 1fr); }}
            .providers {{ flex-direction: column; }}
            .charts {{ grid-template-columns: 1fr; }}
        }}
    </style>
</head>
<body>
    <h1 style="font-size:24px;margin-bottom:20px;color:#f1f5f9;">Investment Dashboard</h1>

    <div class="summary">
        <div class="summary-card">
            <div class="summary-label">Total Portfolio</div>
            <div class="summary-value" style="color:#f1f5f9;">{fmt(portfolio['total_value'])}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">Total Deposited</div>
            <div class="summary-value" style="color:#f1f5f9;">{fmt(portfolio['total_deposited'])}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">Total Profit</div>
            <div class="summary-value" style="color:{profit_color};">{fmt(portfolio['total_profit'])}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">Return</div>
            <div class="summary-value" style="color:{profit_color};">{fmt_pct(portfolio['return_pct'])}</div>
        </div>
    </div>

    <div class="providers">
        {provider_sections}
    </div>

    <div class="charts">
        <div class="chart-box">
            <h3>Portfolio Value Over Time</h3>
            <canvas id="valueChart"></canvas>
        </div>
        <div class="chart-box">
            <h3>Deposit Timeline</h3>
            <canvas id="depositChart"></canvas>
        </div>
    </div>

    <div class="footer">
        Last updated: {now} &nbsp;|&nbsp; Data from Google Sheets
    </div>

    <script>
        Chart.defaults.color = '#94a3b8';
        Chart.defaults.borderColor = '#1e293b';

        // Pie charts
        {pie_charts_js}

        // Value over time (line chart)
        new Chart(document.getElementById('valueChart'), {{
            type: 'line',
            data: {{
                labels: {json.dumps(value_over_time_labels)},
                datasets: [
                    {{
                        label: 'Portfolio Value',
                        data: {value_over_time_values},
                        borderColor: '#6366f1',
                        backgroundColor: 'rgba(99,102,241,0.1)',
                        fill: true,
                        tension: 0.3,
                    }},
                    {{
                        label: 'Total Deposited',
                        data: {deposited_over_time_values},
                        borderColor: '#64748b',
                        borderDash: [5, 5],
                        fill: false,
                        tension: 0.3,
                    }}
                ]
            }},
            options: {{
                responsive: true,
                plugins: {{ legend: {{ labels: {{ color: '#94a3b8' }} }} }},
                scales: {{
                    x: {{ grid: {{ color: '#1e293b' }} }},
                    y: {{ grid: {{ color: '#1e293b' }} }}
                }}
            }}
        }});

        // Deposit timeline (stacked bar)
        new Chart(document.getElementById('depositChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(all_months)},
                datasets: [{deposit_datasets_js}]
            }},
            options: {{
                responsive: true,
                plugins: {{ legend: {{ labels: {{ color: '#94a3b8' }} }} }},
                scales: {{
                    x: {{ stacked: true, grid: {{ color: '#1e293b' }} }},
                    y: {{ stacked: true, grid: {{ color: '#1e293b' }} }}
                }}
            }}
        }});
    </script>
</body>
</html>"""

    return html
```

- [ ] **Step 2: Update `__main__` to generate and save the HTML file**

Replace the `__main__` block with:

```python
if __name__ == "__main__":
    config = load_config()
    sheet_id = config["sheet_id"]
    currency_symbol = config.get("currency_symbol", "₪")

    print("Fetching data from Google Sheet...")

    try:
        funds_csv = fetch_sheet_csv(sheet_id, "Funds")
        transactions_csv = fetch_sheet_csv(sheet_id, "Transactions")
    except requests.RequestException as e:
        print(f"ERROR: Could not fetch Google Sheet: {e}")
        sys.exit(1)

    funds = parse_funds(funds_csv)
    transactions = parse_transactions(transactions_csv)
    print(f"Loaded {len(funds)} funds, {len(transactions)} transactions")

    fund_metrics = compute_fund_metrics(funds, transactions)
    portfolio = compute_portfolio_metrics(fund_metrics)

    print(f"Portfolio: {currency_symbol}{portfolio['total_value']:,.0f} "
          f"(profit: {currency_symbol}{portfolio['total_profit']:,.0f}, "
          f"{portfolio['return_pct']:.1f}%)")

    html = generate_dashboard(portfolio, fund_metrics, config)
    output_path = SCRIPT_DIR / "dashboard.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Dashboard saved to {output_path}")
```

- [ ] **Step 3: Test end-to-end**

Run: `python tracker.py`
Expected: Prints summary, creates `dashboard.html`. Open it in a browser to verify the dashboard renders with charts.

- [ ] **Step 4: Commit**

```bash
git add tracker.py
git commit -m "feat: HTML dashboard generation — dark theme, Chart.js charts, provider cards"
```

---

### Task 5: Error Handling

**Files:**
- Modify: `tracker.py` — add error-state HTML generation

- [ ] **Step 1: Add error dashboard function**

Add this function above `generate_dashboard()` in `tracker.py`:

```python
def generate_error_dashboard(error_message):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Investment Dashboard — Error</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ background: #0f0f1a; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
               display: flex; align-items: center; justify-content: center; min-height: 100vh; }}
        .error-box {{ background: #1e1e2e; border-radius: 12px; padding: 40px; max-width: 500px; text-align: center; }}
        .error-box h1 {{ color: #f87171; font-size: 20px; margin-bottom: 16px; }}
        .error-box p {{ color: #94a3b8; line-height: 1.6; }}
        .error-box .time {{ color: #475569; font-size: 12px; margin-top: 20px; }}
    </style>
</head>
<body>
    <div class="error-box">
        <h1>Could not load data</h1>
        <p>{error_message}</p>
        <p style="margin-top:12px;">Check your internet connection and that the Google Sheet is shared as "Anyone with the link."</p>
        <div class="time">{now}</div>
    </div>
</body>
</html>"""
```

- [ ] **Step 2: Update `__main__` to use error dashboard on fetch failure**

Replace the `except` block in `__main__`:

```python
    try:
        funds_csv = fetch_sheet_csv(sheet_id, "Funds")
        transactions_csv = fetch_sheet_csv(sheet_id, "Transactions")
    except requests.RequestException as e:
        print(f"ERROR: Could not fetch Google Sheet: {e}")
        html = generate_error_dashboard(str(e))
        output_path = SCRIPT_DIR / "dashboard.html"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Error dashboard saved to {output_path}")
        sys.exit(1)
```

- [ ] **Step 3: Commit**

```bash
git add tracker.py
git commit -m "feat: error handling — show error dashboard when sheet is unreachable"
```

---

### Task 6: README & Config Template

**Files:**
- Create: `README.md`
- Verify: `config.example.json` exists from Task 1

- [ ] **Step 1: Create `README.md`**

```markdown
# Investment Tracker Dashboard

A personal investment tracking tool that reads data from a Google Sheet and generates an interactive HTML dashboard with charts.

Track multiple providers, fund types (pension, provident, investment), deposits, withdrawals, and portfolio performance — all from a simple spreadsheet.

## Quick Start

### 1. Create your Google Sheet

Create a new Google Sheet with **two tabs**:

**Tab: "Funds"**

| provider | fund_name | type |
|----------|-----------|------|
| Phoenix | Pension Fund | pension |
| Meitav | S&P 500 | investment |

**Tab: "Transactions"**

| date | fund_name | type | amount | current_value | notes |
|------|-----------|------|--------|---------------|-------|
| 2024-01-15 | S&P 500 | deposit | 5000 | | Monthly |
| 2024-03-01 | S&P 500 | value_update | | 52300 | Q1 check |

Transaction types: `deposit`, `withdrawal`, `value_update`

### 2. Share the sheet

Click **Share** > **Anyone with the link** > **Viewer**. Copy the sheet ID from the URL:
```
https://docs.google.com/spreadsheets/d/THIS_IS_YOUR_SHEET_ID/edit
```

### 3. Configure

```bash
cp config.example.json config.json
```

Edit `config.json` and paste your sheet ID.

### 4. Install & Run

```bash
pip install -r requirements.txt
```

Double-click `run.bat` (Windows) or run:

```bash
python tracker.py && open dashboard.html  # macOS
python tracker.py && xdg-open dashboard.html  # Linux
```

## How It Works

- You update your Google Sheet whenever you deposit money or check fund values
- Double-click `run.bat` to refresh the dashboard
- The dashboard shows: portfolio summary, per-provider breakdowns with pie charts, value-over-time line chart, and deposit timeline

## Configuration

`config.json`:

```json
{
    "sheet_id": "your-google-sheet-id",
    "currency": "ILS",
    "currency_symbol": "₪"
}
```
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README with setup instructions and Google Sheet format"
```

---

### Task 7: Final Integration Test

- [ ] **Step 1: Create the Google Sheet**

User creates the Google Sheet with Funds and Transactions tabs, adds some sample data, and sets sharing to "Anyone with the link."

- [ ] **Step 2: Set up config**

```bash
cp config.example.json config.json
# Edit config.json with the real sheet ID
```

- [ ] **Step 3: Run the full flow**

Double-click `run.bat` or run:
```bash
python tracker.py
```

Expected: Dashboard opens in browser with real data, charts render, provider cards show correct P&L.

- [ ] **Step 4: Verify all dashboard sections**

Check:
- Summary cards show correct totals
- Provider panels show individual funds with correct values and return %
- Pie charts render allocation per provider
- Line chart shows portfolio value vs deposited over time
- Bar chart shows deposit history by fund
- Green/red colors are correct for profit/loss

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "chore: final integration — verified end-to-end with real data"
```
