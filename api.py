"""
Reporting Automation — automated management & client reporting.
FastAPI on port 14001.

Turns portfolio holdings and a NAV history into the report sections an
Investment Operations team produces on a daily/monthly cycle: valuation,
performance vs. benchmark, asset allocation, top holdings, and fee accrual.
"""

from __future__ import annotations

import io
import csv
import random
from datetime import date, timedelta

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

app = FastAPI(title="Reporting Automation", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Reference data ────────────────────────────────────────────────────────────

PORTFOLIOS = [
    {"id": "MND-100", "name": "Defined Benefit — Core",
     "benchmark": "60/40 Policy Index", "fee_bps": 28, "inception": "2014-01-02"},
    {"id": "MND-200", "name": "Long-Horizon Growth",
     "benchmark": "MSCI ACWI", "fee_bps": 35, "inception": "2017-04-03"},
    {"id": "MND-300", "name": "Liability-Driven Fixed Income",
     "benchmark": "FTSE Canada Long Bond", "fee_bps": 18, "inception": "2012-09-01"},
    {"id": "MND-400", "name": "Diversified Real Assets",
     "benchmark": "CPI + 4%", "fee_bps": 42, "inception": "2019-06-17"},
]

SECURITIES = {
    "Canadian Equity": [("RY", "Royal Bank of Canada", 134.10),
                        ("TD", "Toronto-Dominion Bank", 78.55),
                        ("CNQ", "Canadian Natural Resources", 47.85),
                        ("ENB", "Enbridge Inc", 49.30),
                        ("CP", "Canadian Pacific Kansas City", 108.40)],
    "US Equity": [("AAPL", "Apple Inc", 185.40),
                  ("MSFT", "Microsoft Corp", 412.20),
                  ("JPM", "JPMorgan Chase & Co", 198.70),
                  ("XOM", "Exxon Mobil Corp", 112.30),
                  ("UNH", "UnitedHealth Group", 488.10)],
    "Fixed Income": [("CAN-29", "Canada 2.50% 2029", 98.40),
                     ("ONT-34", "Ontario 3.10% 2034", 96.85),
                     ("CORP-IG", "IG Corporate Bond Pool", 101.20)],
    "Real Assets": [("REIT-CA", "Canadian REIT Pool", 142.60),
                    ("INFRA-G", "Global Infrastructure Pool", 119.05)],
    "Cash": [("CASH-CAD", "Cash & Equivalents (CAD)", 1.00)],
}

NAV_SCALE = {
    "MND-100": 1_850_000_000,
    "MND-200": 920_000_000,
    "MND-300": 1_240_000_000,
    "MND-400": 610_000_000,
}

TARGET_MIX = {
    "MND-100": {"Canadian Equity": .30, "US Equity": .25, "Fixed Income": .35,
                "Real Assets": .07, "Cash": .03},
    "MND-200": {"Canadian Equity": .20, "US Equity": .55, "Fixed Income": .10,
                "Real Assets": .12, "Cash": .03},
    "MND-300": {"Canadian Equity": .05, "US Equity": .05, "Fixed Income": .82,
                "Real Assets": .05, "Cash": .03},
    "MND-400": {"Canadian Equity": .10, "US Equity": .10, "Fixed Income": .15,
                "Real Assets": .60, "Cash": .05},
}

ASSET_ORDER = ["Canadian Equity", "US Equity", "Fixed Income", "Real Assets", "Cash"]


def _seed(pid: str) -> int:
    return sum(ord(c) for c in pid) + 20260518


def _holdings(pid: str):
    """Build holdings that roughly track the portfolio's target mix."""
    rng = random.Random(_seed(pid))
    nav = NAV_SCALE[pid]
    mix = TARGET_MIX[pid]
    rows = []
    for cls in ASSET_ORDER:
        class_value = nav * mix[cls]
        names = SECURITIES[cls]
        # split class value across its securities
        splits = [rng.uniform(0.6, 1.4) for _ in names]
        tot = sum(splits)
        for (sym, name, px), s in zip(names, splits):
            mv = class_value * s / tot
            quantity = round(mv / px)
            rows.append({
                "security": sym,
                "name": name,
                "asset_class": cls,
                "quantity": quantity,
                "price": px,
                "market_value": round(quantity * px, 2),
            })
    return rows


def _nav_series(pid: str, days: int = 22):
    """Random-walk NAV history ending at the portfolio's current NAV."""
    rng = random.Random(_seed(pid) + 7)
    nav = NAV_SCALE[pid]
    series = [nav]
    for _ in range(days - 1):
        drift = rng.uniform(-0.009, 0.011)
        series.append(series[-1] / (1 + drift))
    series.reverse()
    today = date.today()
    out = []
    for i, v in enumerate(series):
        d = today - timedelta(days=(days - 1 - i))
        out.append({"date": str(d), "nav": round(v, 2)})
    return out


def build_report(pid: str) -> dict:
    meta = next((p for p in PORTFOLIOS if p["id"] == pid), None)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Portfolio {pid} not found")

    rng = random.Random(_seed(pid) + 13)
    holdings = _holdings(pid)
    series = _nav_series(pid)
    nav = sum(h["market_value"] for h in holdings)

    # allocation
    by_class: dict[str, float] = {}
    for h in holdings:
        by_class[h["asset_class"]] = by_class.get(h["asset_class"], 0) + h["market_value"]
    allocation = [
        {"asset_class": c, "market_value": round(by_class[c], 2),
         "weight": round(by_class[c] / nav, 4)}
        for c in ASSET_ORDER if c in by_class
    ]

    # top holdings
    ranked = sorted(holdings, key=lambda h: h["market_value"], reverse=True)
    top = [
        {"security": h["security"], "name": h["name"],
         "asset_class": h["asset_class"],
         "market_value": h["market_value"],
         "weight": round(h["market_value"] / nav, 4)}
        for h in ranked[:6]
    ]

    # performance
    ret_1d = series[-1]["nav"] / series[-2]["nav"] - 1
    ret_mtd = series[-1]["nav"] / series[0]["nav"] - 1
    ret_qtd = ret_mtd + rng.uniform(-0.01, 0.03)
    ret_ytd = ret_qtd + rng.uniform(0.0, 0.05)
    bench_ytd = ret_ytd - rng.uniform(-0.012, 0.018)
    performance = {
        "return_1d": round(ret_1d, 4),
        "return_mtd": round(ret_mtd, 4),
        "return_qtd": round(ret_qtd, 4),
        "return_ytd": round(ret_ytd, 4),
        "benchmark_ytd": round(bench_ytd, 4),
        "excess_ytd": round(ret_ytd - bench_ytd, 4),
    }

    # fees
    monthly_fee = nav * meta["fee_bps"] / 10_000 / 12
    fees = {
        "fee_bps": meta["fee_bps"],
        "monthly_accrual": round(monthly_fee, 2),
        "annual_run_rate": round(monthly_fee * 12, 2),
    }

    # transaction activity
    n_trades = rng.randint(8, 26)
    buys = rng.randint(3, n_trades - 2)
    activity = {
        "trade_count": n_trades,
        "buys": buys,
        "sells": n_trades - buys,
        "gross_traded": round(rng.uniform(0.01, 0.05) * nav, 2),
    }

    return {
        "portfolio": meta,
        "as_of": str(date.today()),
        "nav": round(nav, 2),
        "performance": performance,
        "allocation": allocation,
        "top_holdings": top,
        "fees": fees,
        "activity": activity,
        "nav_series": series,
        "holdings_count": len(holdings),
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "reporting-automation"}


@app.get("/api/portfolios")
def list_portfolios():
    return [
        {**p, "nav": sum(h["market_value"] for h in _holdings(p["id"]))}
        for p in PORTFOLIOS
    ]


@app.get("/api/report/{portfolio_id}")
def get_report(portfolio_id: str):
    return build_report(portfolio_id)


@app.get("/api/report/{portfolio_id}/export")
def export_report(portfolio_id: str):
    rep = build_report(portfolio_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Report", rep["portfolio"]["name"], "As of", rep["as_of"]])
    w.writerow([])
    w.writerow(["Net Asset Value", rep["nav"]])
    w.writerow(["YTD Return", rep["performance"]["return_ytd"]])
    w.writerow(["Benchmark YTD", rep["performance"]["benchmark_ytd"]])
    w.writerow(["Excess YTD", rep["performance"]["excess_ytd"]])
    w.writerow([])
    w.writerow(["Asset Class", "Market Value", "Weight"])
    for a in rep["allocation"]:
        w.writerow([a["asset_class"], a["market_value"], a["weight"]])
    w.writerow([])
    w.writerow(["Top Holding", "Asset Class", "Market Value", "Weight"])
    for h in rep["top_holdings"]:
        w.writerow([h["name"], h["asset_class"], h["market_value"], h["weight"]])
    buf.seek(0)
    fname = f"{portfolio_id}_report_{rep['as_of']}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=14001, reload=False)
