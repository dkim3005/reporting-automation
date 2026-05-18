# Reporting Automation

Automated management and client reporting for Investment Operations. Turns
portfolio holdings and a NAV history into the report sections an operations
team produces on a daily and monthly cycle.

## What it does

- **Valuation** — net asset value from priced holdings.
- **Performance** — 1-day / MTD / QTD / YTD returns and excess return vs. the
  mandate benchmark.
- **Asset allocation** — exposure by asset class with target-mix weights.
- **Top holdings** — largest positions by market value.
- **Fee accrual** — monthly management fee and annual run rate from the bps
  schedule.
- **Trade activity** — period trade counts and gross traded.
- **Export** — one-click CSV download of the report.

## Stack

- Backend: FastAPI (port 14001)
- Frontend: Next.js 15 (port 14000)

## Run

```bash
python3 api.py
cd web && npm install && npm run build && npm start
```

Open http://localhost:14000

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Service health |
| GET | `/api/portfolios` | Mandate list with NAV |
| GET | `/api/report/{id}` | Full report for a portfolio |
| GET | `/api/report/{id}/export` | CSV download |
