import csv
import json
import re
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


def fetch_sheet_csv(sheet_id):
    url = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        f"/gviz/tq?tqx=out:csv&gid=0"
    )
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.text


def parse_date(date_str):
    """Parse dates in D/M/YYYY, D.M.YYYY, or YYYY-MM-DD format to YYYY-MM-DD."""
    date_str = date_str.strip()
    if not date_str:
        return None
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_sheet(csv_text):
    """Parse the single-sheet layout with funds on the left and transactions on the right."""
    reader = csv.reader(StringIO(csv_text))
    header = next(reader)

    funds = []
    transactions = []

    for row in reader:
        # Left side: columns A-F (Provider, fund name, type, current value, notes, update date)
        provider = row[0].strip() if len(row) > 0 else ""
        fund_name = row[1].strip() if len(row) > 1 else ""
        fund_type = row[2].strip() if len(row) > 2 else ""
        current_value_str = row[3].strip() if len(row) > 3 else ""
        notes = row[4].strip() if len(row) > 4 else ""
        update_date_str = row[5].strip() if len(row) > 5 else ""

        if provider and fund_name:
            current_value = float(current_value_str) if current_value_str else None
            update_date = parse_date(update_date_str)
            funds.append({
                "provider": provider,
                "fund_name": fund_name,
                "type": fund_type,
                "current_value": current_value,
                "update_date": update_date,
                "notes": notes,
            })

        # Right side: columns K-N (date, fund name, type, amount) — index 10-13
        tx_date_str = row[10].strip() if len(row) > 10 else ""
        tx_fund_name = row[11].strip() if len(row) > 11 else ""
        tx_type = row[12].strip() if len(row) > 12 else ""
        tx_amount_str = row[13].strip() if len(row) > 13 else ""

        if tx_date_str and tx_fund_name:
            tx_date = parse_date(tx_date_str)
            tx_amount = float(tx_amount_str) if tx_amount_str else 0
            if tx_date:
                transactions.append({
                    "date": tx_date,
                    "fund_name": tx_fund_name,
                    "type": tx_type if tx_type else "deposit",
                    "amount": tx_amount,
                })

    transactions.sort(key=lambda t: t["date"])
    return funds, transactions


def resolve_split_funds(funds, transactions):
    """Distribute transactions for parent fund names across child funds.

    If a transaction references 'provident' but the funds table has
    'provident major' and 'provident minor', split the transaction
    proportionally by current value.
    """
    fund_names = {f["fund_name"] for f in funds}
    resolved = []

    for t in transactions:
        if t["fund_name"] in fund_names:
            resolved.append(t)
            continue

        # Find funds whose name starts with the transaction's fund name
        parent = t["fund_name"]
        children = [f for f in funds if f["fund_name"].startswith(parent) and f["fund_name"] != parent]

        if not children:
            resolved.append(t)  # will be caught as unknown later
            continue

        # Split proportionally by current value
        total_val = sum(f["current_value"] for f in children if f["current_value"])
        if total_val == 0:
            resolved.append(t)
            continue

        for child in children:
            if child["current_value"] is None:
                continue
            ratio = child["current_value"] / total_val
            resolved.append({
                **t,
                "fund_name": child["fund_name"],
                "amount": round(t["amount"] * ratio, 2),
            })

    resolved.sort(key=lambda t: t["date"])
    return resolved


def compute_fund_metrics(funds, transactions):
    transactions = resolve_split_funds(funds, transactions)
    fund_names = {f["fund_name"] for f in funds}
    metrics = {}

    for fund in funds:
        name = fund["fund_name"]
        fund_txs = [t for t in transactions if t["fund_name"] == name]

        total_deposited = sum(
            t["amount"] for t in fund_txs if t["type"] != "withdrawal"
        )
        total_withdrawn = sum(
            t["amount"] for t in fund_txs if t["type"] == "withdrawal"
        )
        net_deposited = total_deposited - total_withdrawn

        current_value = fund["current_value"]
        last_update = fund["update_date"]

        if current_value is not None and net_deposited > 0:
            profit = current_value - net_deposited
            return_pct = (profit / net_deposited) * 100
        else:
            profit = None
            return_pct = None

        deposits_by_month = {}
        for t in fund_txs:
            if t["type"] != "withdrawal":
                month_key = t["date"][:7]  # "YYYY-MM"
                deposits_by_month[month_key] = deposits_by_month.get(month_key, 0) + t["amount"]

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
            dep_info = f" (deposited: {fmt(m['total_deposited'])})" if m["total_deposited"] > 0 else ""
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

    # Build deposit timeline data (monthly, per fund) as JSON for JS filtering
    all_months = set()
    funds_with_deposits = []
    for m in fund_metrics.values():
        if m["deposits_by_month"]:
            funds_with_deposits.append(m["fund_name"])
            all_months.update(m["deposits_by_month"].keys())
    all_months = sorted(all_months)

    # Full deposit data for JS-side year/type filtering
    deposit_data = {}
    all_types = set()
    for idx, name in enumerate(funds_with_deposits):
        m = fund_metrics[name]
        deposit_data[name] = {
            "color": chart_colors[idx % len(chart_colors)],
            "by_month": m["deposits_by_month"],
            "type": m["type"],
        }
        all_types.add(m["type"])
    all_years = sorted({m[:4] for m in all_months}) if all_months else []
    all_types = sorted(all_types)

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

    # Deposit chart with year filter
    deposit_chart_html = ""
    deposit_chart_js = ""
    if all_months:
        year_buttons = ""
        for y in all_years:
            year_buttons += '<button class="filter-btn" data-filter="year" data-value="' + y + '">' + y + '</button>'

        type_buttons = ""
        for t in all_types:
            type_buttons += '<button class="filter-btn active" data-filter="type" data-value="' + t + '">' + t + '</button>'

        deposit_chart_html = f"""
        <div class="chart-box">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:16px;">
                <h3 style="margin:0;">Deposit Timeline</h3>
                <div style="display:flex;gap:12px;flex-wrap:wrap;">
                    <div class="filter-group">
                        <button class="filter-btn active" data-filter="year" data-value="all">All</button>
                        {year_buttons}
                    </div>
                    <div class="filter-group" style="border-left:1px solid #333;padding-left:12px;">
                        {type_buttons}
                    </div>
                </div>
            </div>
            <canvas id="depositChart"></canvas>
        </div>"""
        deposit_chart_js = f"""
        var depositData = {json.dumps(deposit_data)};
        var allMonths = {json.dumps(all_months)};
        var depositChart = null;
        var selectedYear = 'all';
        var selectedTypes = new Set({json.dumps(all_types)});

        document.querySelectorAll('.filter-btn').forEach(function(btn) {{
            btn.addEventListener('click', function() {{
                var filter = this.dataset.filter;
                var value = this.dataset.value;

                if (filter === 'year') {{
                    document.querySelectorAll('.filter-btn[data-filter="year"]').forEach(b => b.classList.remove('active'));
                    this.classList.add('active');
                    selectedYear = value;
                }} else {{
                    this.classList.toggle('active');
                    if (selectedTypes.has(value)) {{
                        selectedTypes.delete(value);
                    }} else {{
                        selectedTypes.add(value);
                    }}
                }}
                renderDepositChart();
            }});
        }});

        function renderDepositChart() {{
            var months = selectedYear === 'all' ? allMonths : allMonths.filter(m => m.startsWith(selectedYear));
            var datasets = [];
            for (var name in depositData) {{
                var fund = depositData[name];
                if (!selectedTypes.has(fund.type)) continue;
                var data = months.map(m => fund.by_month[m] || 0);
                datasets.push({{ label: name, data: data, backgroundColor: fund.color }});
            }}

            if (depositChart) depositChart.destroy();
            depositChart = new Chart(document.getElementById('depositChart'), {{
                type: 'bar',
                data: {{ labels: months, datasets: datasets }},
                options: {{
                    responsive: true,
                    plugins: {{ legend: {{ labels: {{ color: '#94a3b8' }} }} }},
                    scales: {{
                        x: {{ stacked: true, grid: {{ color: '#1e293b' }} }},
                        y: {{ stacked: true, grid: {{ color: '#1e293b' }} }}
                    }}
                }}
            }});
        }}
        renderDepositChart();"""

    # Summary cards — show deposited/profit/return only if we have deposit data
    has_deposits = portfolio["total_deposited"] > 0
    if has_deposits:
        summary_cards = f"""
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
        </div>"""
    else:
        summary_cards = f"""
        <div class="summary-card" style="grid-column: span 4;">
            <div class="summary-label">Total Portfolio</div>
            <div class="summary-value" style="color:#f1f5f9;">{fmt(portfolio['total_value'])}</div>
            <div style="color:#64748b;font-size:13px;margin-top:8px;">Add deposit transactions to see profit & return</div>
        </div>"""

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
        .filter-group {{ display: flex; gap: 6px; align-items: center; }}
        .filter-btn {{ background: #2a2a3e; color: #94a3b8; border: none; border-radius: 6px; padding: 5px 12px; font-size: 13px; cursor: pointer; transition: background 0.15s; }}
        .filter-btn:hover {{ background: #3a3a5e; }}
        .filter-btn.active {{ background: #6366f1; color: #fff; }}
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
        {summary_cards}
    </div>

    <div class="providers">
        {provider_sections}
    </div>

    <div class="charts">
        {deposit_chart_html}
    </div>

    <div class="footer">
        Last updated: {now} &nbsp;|&nbsp; Data from Google Sheets
    </div>

    <script>
        Chart.defaults.color = '#94a3b8';
        Chart.defaults.borderColor = '#1e293b';

        // Pie charts
        {pie_charts_js}

        // Deposit timeline
        {deposit_chart_js}
    </script>
</body>
</html>"""

    return html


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


if __name__ == "__main__":
    config = load_config()
    sheet_id = config["sheet_id"]
    currency_symbol = config.get("currency_symbol", "₪")

    print("Fetching data from Google Sheet...")

    output_path = SCRIPT_DIR / "dashboard.html"

    try:
        csv_text = fetch_sheet_csv(sheet_id)
    except requests.RequestException as e:
        print(f"ERROR: Could not fetch Google Sheet: {e}")
        html = generate_error_dashboard(str(e))
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Error dashboard saved to {output_path}")
        sys.exit(1)

    funds, transactions = parse_sheet(csv_text)
    print(f"Loaded {len(funds)} funds, {len(transactions)} transactions")

    fund_metrics = compute_fund_metrics(funds, transactions)
    portfolio = compute_portfolio_metrics(fund_metrics)

    print(f"Portfolio: {currency_symbol}{portfolio['total_value']:,.0f}")
    if portfolio["total_deposited"] > 0:
        print(f"Deposited: {currency_symbol}{portfolio['total_deposited']:,.0f}")
        print(f"Profit: {currency_symbol}{portfolio['total_profit']:,.0f} ({portfolio['return_pct']:.1f}%)")

    for provider, provider_funds in portfolio["providers"].items():
        print(f"\n{provider}:")
        for m in provider_funds:
            val = f"{currency_symbol}{m['current_value']:,.0f}" if m["current_value"] else "No value"
            ret = f" ({m['return_pct']:+.1f}%)" if m["return_pct"] is not None else ""
            print(f"  {m['fund_name']}: {val}{ret}")

    html = generate_dashboard(portfolio, fund_metrics, config)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nDashboard saved to {output_path}")
