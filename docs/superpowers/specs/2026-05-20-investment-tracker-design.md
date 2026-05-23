# Investment Tracker Dashboard — Design Spec

## Overview

A Python-based tool that reads investment data from a Google Sheet and generates an interactive HTML dashboard with charts. Designed to be shareable — anyone can fork the repo, point to their own Google Sheet, and use it.

Runs via a `.bat` file on the desktop. Double-click opens the dashboard in the default browser.

## User Requirements

- Track investments across two providers: **Meitav** (investment funds) and **Phoenix** (pension + provident)
- Data tracked per fund: name, current value, deposits/withdrawals with dates, profit/loss %, monthly contributions
- Data source: Google Sheet (link-shared, view-only)
- Updates: when user deposits money (irregular, manual sheet edits)
- Visual: dark-themed dashboard with charts in the browser

## Investment Structure

### Current Funds (6 total, may grow)

**Phoenix:**
- 1 pension fund
- 2 provident funds

**Meitav:**
- S&P 500 (investment fund)
- MSCI World (investment fund)
- Emerging Markets (investment fund)

Fund types: `pension`, `provident`, `investment`

## Google Sheet Structure

One Google Sheet with two tabs, published as "Anyone with the link can view."

### Tab 1: "Funds"

Master list of funds. Columns:

| Column | Type | Description |
|--------|------|-------------|
| provider | string | Provider name (e.g., "Meitav", "Phoenix") |
| fund_name | string | Fund display name (e.g., "S&P 500") |
| type | string | One of: `pension`, `provident`, `investment` |

### Tab 2: "Transactions"

Every deposit, withdrawal, and value snapshot. Columns:

| Column | Type | Description |
|--------|------|-------------|
| date | date (YYYY-MM-DD) | Transaction or check date |
| fund_name | string | Must match a name from the Funds tab |
| type | string | One of: `deposit`, `withdrawal`, `value_update` |
| amount | number | Deposit/withdrawal amount (empty for value_update) |
| current_value | number | Total fund value at this date (empty for deposit/withdrawal) |
| notes | string | Optional free text |

### Calculations

- **Total deposited** per fund = sum of deposits - sum of withdrawals
- **Current value** per fund = most recent `value_update` entry
- **Profit/loss** = current_value - total_deposited
- **Return %** = (profit / total_deposited) * 100

## Project Structure

```
investment-tracker/
  config.json            # User's settings (gitignored)
  config.example.json    # Template for new users
  tracker.py             # Main script
  dashboard.html         # Generated output (gitignored)
  run.bat                # Double-click launcher
  requirements.txt       # Python deps (requests only)
  README.md              # Setup instructions
```

### config.json

```json
{
  "sheet_id": "your-google-sheet-id-here",
  "currency": "ILS",
  "currency_symbol": "₪"
}
```

### run.bat

```bat
@echo off
python tracker.py
start dashboard.html
```

## Dashboard Layout

Dark theme, opens in default browser. Three sections:

### Section 1: Summary Bar (top)

Four cards in a row:
- **Total Portfolio** — sum of all current values
- **Total Deposited** — sum of all deposits minus withdrawals
- **Total Profit** — total portfolio minus total deposited (green if positive, red if negative)
- **Return %** — overall percentage return

### Section 2: Provider Cards (middle)

Two side-by-side panels:

**Left: Meitav — Investment Funds**
- List of each fund with current value and return %
- Green for profit, red for loss
- Pie chart showing allocation across funds

**Right: Phoenix — Pension & Provident**
- List of each fund with current value and return %
- Green for profit, red for loss
- Pie chart showing pension vs provident split

Provider grouping is derived from the "Funds" sheet — not hardcoded. Any provider name works.

### Section 3: Charts (bottom)

Two side-by-side charts:

**Left: Portfolio Value Over Time** (line chart)
- Two lines: total portfolio value vs total deposited
- Shows growth compared to what was put in
- X-axis: dates from transactions

**Right: Deposit Timeline** (bar chart)
- Monthly deposit amounts, color-coded by fund
- Stacked bars showing which funds received deposits

### Footer

Last updated timestamp, data source note.

## Technical Details

### Data Fetching

Google Sheets published CSV export URL pattern:
```
https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={tab_name}
```

Python `requests` library fetches CSV. Standard `csv` module parses it. No API keys needed.

### HTML Generation

Python generates a self-contained HTML file with:
- Inline CSS (dark theme)
- Chart.js loaded from CDN for interactive charts
- All data embedded as JavaScript variables
- No server needed — just a static HTML file

### Dependencies

- Python 3.6+ (available via PlatformIO installation)
- `requests` library (only external dependency)
- Chart.js (loaded from CDN in the generated HTML)

### Error Handling

- If Google Sheet is unreachable: show error message in generated HTML with last-known data if available
- If a fund_name in Transactions doesn't match Funds tab: skip with warning printed to console
- If no value_update exists for a fund: show "No value recorded" instead of numbers

## Shareability

For other users:
1. Fork/clone the repo
2. Create their own Google Sheet following the documented tab structure
3. Copy `config.example.json` to `config.json`
4. Paste their Google Sheet ID
5. Double-click `run.bat`

The tool is provider-agnostic — provider names come from the sheet, not from code. Works for any investment setup.
