"use client";

import { useEffect, useState } from "react";

// ── Types ─────────────────────────────────────────────────────────────────────

interface Portfolio {
  id: string;
  name: string;
  benchmark: string;
  fee_bps: number;
  inception: string;
  nav: number;
}

interface Report {
  portfolio: Portfolio;
  as_of: string;
  nav: number;
  performance: {
    return_1d: number;
    return_mtd: number;
    return_qtd: number;
    return_ytd: number;
    benchmark_ytd: number;
    excess_ytd: number;
  };
  allocation: { asset_class: string; market_value: number; weight: number }[];
  top_holdings: {
    security: string;
    name: string;
    asset_class: string;
    market_value: number;
    weight: number;
  }[];
  fees: { fee_bps: number; monthly_accrual: number; annual_run_rate: number };
  activity: { trade_count: number; buys: number; sells: number; gross_traded: number };
  nav_series: { date: string; nav: number }[];
  holdings_count: number;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function money(n: number): string {
  if (Math.abs(n) >= 1_000_000_000) return `$${(n / 1e9).toFixed(2)}B`;
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1e6).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `$${(n / 1e3).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
}

function pct(n: number): string {
  return `${(n * 100).toFixed(2)}%`;
}

function signed(n: number): string {
  return `${n >= 0 ? "+" : ""}${(n * 100).toFixed(2)}%`;
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function HomePage() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/portfolios")
      .then((r) => r.json())
      .then((d: Portfolio[]) => {
        setPortfolios(d);
        if (d.length) setSelected(d[0].id);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"));
  }, []);

  useEffect(() => {
    if (!selected) return;
    setReport(null);
    fetch(`/api/report/${selected}`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(setReport)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"));
  }, [selected]);

  const navMin = report
    ? Math.min(...report.nav_series.map((p) => p.nav))
    : 0;
  const navMax = report
    ? Math.max(...report.nav_series.map((p) => p.nav))
    : 1;

  return (
    <>
      <div className="page-header">
        <span className="eyebrow">Investment Operations</span>
        <h1 className="page-title">Reporting Automation</h1>
        <p className="page-sub">
          One-click management & client reporting — valuation, performance vs.
          benchmark, allocation, and fee accrual from holdings data.
        </p>
      </div>

      {error && <div className="error-strip">Could not reach reporting API — {error}</div>}

      <div className="selector-row">
        {portfolios.map((p) => (
          <div
            key={p.id}
            className={`pf-card${selected === p.id ? " active" : ""}`}
            onClick={() => setSelected(p.id)}
          >
            <div className="pf-id">{p.id}</div>
            <div className="pf-name">{p.name}</div>
            <div className="pf-nav">
              {money(p.nav)} · {p.benchmark}
            </div>
          </div>
        ))}
      </div>

      {!report && !error && (
        <div className="loading-row">
          <span className="spinner" /> Generating report…
        </div>
      )}

      {report && (
        <>
          <div className="report-bar">
            <div>
              <div className="report-title">{report.portfolio.name}</div>
              <div className="report-meta">
                {report.portfolio.id} · benchmark {report.portfolio.benchmark} ·
                as of {report.as_of}
              </div>
            </div>
            <a className="export-btn" href={`/api/report/${selected}/export`}>
              ↓ Export CSV
            </a>
          </div>

          <div className="metrics">
            <div className="metric">
              <div className="metric-label">Net Asset Value</div>
              <div className="metric-value accent">{money(report.nav)}</div>
              <div className="metric-sub">{report.holdings_count} holdings</div>
            </div>
            <div className="metric">
              <div className="metric-label">YTD Return</div>
              <div
                className={`metric-value ${
                  report.performance.return_ytd >= 0 ? "green" : "red"
                }`}
              >
                {signed(report.performance.return_ytd)}
              </div>
              <div className="metric-sub">
                bench {signed(report.performance.benchmark_ytd)}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">Excess Return</div>
              <div
                className={`metric-value ${
                  report.performance.excess_ytd >= 0 ? "green" : "red"
                }`}
              >
                {signed(report.performance.excess_ytd)}
              </div>
              <div className="metric-sub">vs. benchmark YTD</div>
            </div>
            <div className="metric">
              <div className="metric-label">Mgmt Fee Accrual</div>
              <div className="metric-value">{money(report.fees.monthly_accrual)}</div>
              <div className="metric-sub">
                monthly · {report.fees.fee_bps} bps
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-title">NAV Trend — 22 business days</div>
            <div className="spark">
              {report.nav_series.map((p, i) => (
                <div
                  key={i}
                  className="spark-bar"
                  title={`${p.date}: ${money(p.nav)}`}
                  style={{
                    height: `${
                      20 + ((p.nav - navMin) / (navMax - navMin + 1)) * 80
                    }%`,
                  }}
                />
              ))}
            </div>
          </div>

          <div className="panel-grid">
            <div className="panel">
              <div className="panel-title">Asset Allocation</div>
              {report.allocation.map((a) => (
                <div className="alloc-row" key={a.asset_class}>
                  <span className="alloc-name">{a.asset_class}</span>
                  <div className="alloc-track">
                    <div
                      className="alloc-fill"
                      style={{ width: `${a.weight * 100}%` }}
                    />
                  </div>
                  <span className="alloc-pct">{pct(a.weight)}</span>
                </div>
              ))}
            </div>

            <div className="panel">
              <div className="panel-title">Performance Summary</div>
              {[
                ["1-Day", report.performance.return_1d],
                ["Month-to-Date", report.performance.return_mtd],
                ["Quarter-to-Date", report.performance.return_qtd],
                ["Year-to-Date", report.performance.return_ytd],
              ].map(([label, val]) => (
                <div className="perf-row" key={label as string}>
                  <span className="muted">{label}</span>
                  <span className={(val as number) >= 0 ? "pos" : "neg"}>
                    {signed(val as number)}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <div className="panel-title">Top Holdings</div>
            <table>
              <thead>
                <tr>
                  <th>Security</th>
                  <th>Asset Class</th>
                  <th className="num">Market Value</th>
                  <th className="num">Weight</th>
                </tr>
              </thead>
              <tbody>
                {report.top_holdings.map((h) => (
                  <tr key={h.security}>
                    <td>
                      {h.security}
                      <div className="muted" style={{ fontSize: 10.5 }}>
                        {h.name}
                      </div>
                    </td>
                    <td className="muted">{h.asset_class}</td>
                    <td className="num">{money(h.market_value)}</td>
                    <td className="num">{pct(h.weight)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="panel">
            <div className="panel-title">Trade Activity — period</div>
            <div className="perf-row">
              <span className="muted">Trades executed</span>
              <span>{report.activity.trade_count}</span>
            </div>
            <div className="perf-row">
              <span className="muted">Buys / Sells</span>
              <span>
                {report.activity.buys} / {report.activity.sells}
              </span>
            </div>
            <div className="perf-row">
              <span className="muted">Gross traded</span>
              <span>{money(report.activity.gross_traded)}</span>
            </div>
          </div>

          <div className="footer">
            <span>Reporting Automation · generated {report.as_of}</span>
            <span>FastAPI · Next.js · djkimlab.com</span>
          </div>
        </>
      )}
    </>
  );
}
