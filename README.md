# Investment Tracker Dashboard

A personal investment tracking tool that reads data from a Google Sheet and generates an interactive HTML dashboard with charts.

Track multiple providers, fund types (pension, provident, investment), deposits, and portfolio performance — all from a simple spreadsheet.

![Dark themed dashboard with summary cards, provider breakdowns, pie charts, and filterable deposit timeline]

## Quick Start

### 1. Create your Google Sheet

Create a new Google Sheet with **one sheet** containing two areas side by side.

Here's how it should look in your spreadsheet (copy this layout):

```
         A           B              C           D            E        F                G H I J       K            L              M            N
 ┌───────────┬──────────────┬────────────┬──────────────┬───────┬────────────┬─── ~ ───┬────────────┬──────────────┬────────────┬──────────┐
 │ Provider  │ fund name    │ type       │ current value│ notes │ update date│  empty  │ date       │ fund name    │ type       │ amount   │
 ├───────────┼──────────────┼────────────┼──────────────┼───────┼────────────┼─── ~ ───┼────────────┼──────────────┼────────────┼──────────┤
 │ Allianz   │ pension      │ pension    │ 45000        │       │ 1.5.2026   │         │ 15/1/2025  │ pension      │ pension    │ 1500     │
 │ Allianz   │ savings plan │ provident  │ 82000        │       │ 1.5.2026   │         │ 15/2/2025  │ pension      │ pension    │ 1500     │
 │ Vanguard  │ S&P 500      │ investment │ 12300        │       │ 1.5.2026   │         │ 15/3/2025  │ pension      │ pension    │ 1500     │
 │ Vanguard  │ Bond Fund    │ investment │ 5400         │       │ 1.5.2026   │         │ 1/1/2025   │ savings plan │ provident  │ 10000    │
 │           │              │            │              │       │            │         │ 1/3/2025   │ savings plan │ provident  │ 10000    │
 │           │              │            │              │       │            │         │ 10/1/2025  │ S&P 500      │ investment │ 2000     │
 │           │              │            │              │       │            │         │ 10/2/2025  │ S&P 500      │ investment │ 2000     │
 │           │              │            │              │       │            │         │ 10/3/2025  │ S&P 500      │ investment │ 2000     │
 │           │              │            │              │       │            │         │ 10/1/2025  │ Bond Fund    │ investment │ 1000     │
 │           │              │            │              │       │            │         │ 10/2/2025  │ Bond Fund    │ investment │ 1000     │
 └───────────┴──────────────┴────────────┴──────────────┴───────┴────────────┴─── ~ ───┴────────────┴──────────────┴────────────┴──────────┘
   FUNDS (your current portfolio)                                   ← gap →    TRANSACTIONS (every deposit you've made)
```

**Left side (columns A–F):** One row per fund — its provider, name, type, current value, and when you last checked it.

**Right side (columns K–N):** One row per deposit — when you put money in, into which fund, and how much. The right side can have more rows than the left.

**Notes:**
- Columns G–J are empty spacers
- The `fund name` in transactions must match a fund name on the left
- Dates can be `DD/MM/YYYY`, `D.M.YYYY`, or `YYYY-MM-DD`
- Provider and fund names are yours — use whatever matches your investments
- Types can be anything (`pension`, `provident`, `investment`, `savings`, etc.) — they're used for filtering in the dashboard
- Use `withdrawal` in the type column for money taken out (subtracted from deposits)

### 2. Share the sheet

Click **Share** > **Anyone with the link** > **Viewer**.

Copy the sheet ID from the URL — it's the long string between `/d/` and `/edit`:
```
https://docs.google.com/spreadsheets/d/THIS_IS_YOUR_SHEET_ID/edit
```

### 3. Configure

```bash
cp config.example.json config.json
```

Edit `config.json` and paste your sheet ID:
```json
{
    "sheet_id": "YOUR_GOOGLE_SHEET_ID_HERE",
    "currency": "ILS",
    "currency_symbol": "₪"
}
```

### 4. Install & Run

```bash
pip install -r requirements.txt
```

**Windows:** Double-click `run.bat`

**Mac/Linux:** `python3 tracker.py && open dashboard.html`

## Dashboard Features

- **Summary bar** — total portfolio value, deposited, profit, return %
- **Provider cards** — per-provider fund breakdown with values, return %, and doughnut charts
- **Deposit timeline** — stacked bar chart with:
  - **Year filter** — view All / specific year
  - **Type filter** — toggle fund types (pension, provident, investment) on/off

## How It Works

1. You update your Google Sheet whenever you deposit money or check fund values
2. Double-click `run.bat` to refresh the dashboard
3. A static `dashboard.html` file is generated and opened in your browser — no server needed

## Configuration

`config.json` (gitignored — never pushed):

| Field | Description |
|-------|-------------|
| `sheet_id` | Your Google Sheet ID |
| `currency` | Currency code (e.g. `ILS`, `USD`) |
| `currency_symbol` | Display symbol (e.g. `₪`, `$`) |

## Requirements

- Python 3.6+
- `requests` library (only external dependency)
- Internet connection (to fetch Google Sheet data)
