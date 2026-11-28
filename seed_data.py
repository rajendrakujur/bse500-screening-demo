"""Deterministic, fully SYNTHETIC 500-security data for the interview demo.

This is NOT an official BSE 500 constituent list, licensed market feed, or
financial dataset. Two simulated market snapshots allow basket-refresh demos.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Any

SECTORS = (
    "Automobiles", "Banking & Finance", "Capital Goods", "Chemicals",
    "Consumer Goods", "Energy", "Healthcare", "IT Services", "Metals", "Utilities",
)
VERSION_META = (
    ("DEMO-2026-11-26", "2026-11-26", "Earlier illustrative market snapshot"),
    ("DEMO-2026-11-27", "2026-11-27", "Latest illustrative market snapshot"),
)
FINANCIAL_YEAR_END = "2026-03-31"
FINANCIAL_PUBLICATION_DATE = "2026-06-30"


def cagr(start: float | None, end: float | None, years: int) -> float | None:
    """Return percent CAGR; non-positive/missing start/end are not comparable."""
    if start is None or end is None or start <= 0 or end <= 0 or years <= 0:
        return None
    return round(((end / start) ** (1 / years) - 1.0) * 100, 2)


def make_demo_records() -> tuple[list[tuple], list[tuple], list[tuple]]:
    rng = random.Random(20261127)
    stocks: list[tuple] = []
    snapshots: list[tuple] = []
    annuals: list[tuple] = []
    for stock_id in range(1, 501):
        sector = SECTORS[(stock_id - 1) % len(SECTORS)]
        stocks.append((stock_id, f"DEMO{stock_id:03d}", f"Demo {sector} {stock_id:03d} Ltd", sector))

        base_revenue = rng.uniform(150, 30000)
        revenue_growth = rng.uniform(-0.06, 0.27)
        profit_growth = rng.uniform(-0.12, 0.38)
        base_profit = base_revenue * rng.uniform(0.035, 0.19)
        revenue = [round(base_revenue * (1 + revenue_growth) ** i * rng.uniform(.97, 1.03), 2) for i in range(6)]
        profit = [round(base_profit * (1 + profit_growth) ** i * rng.uniform(.96, 1.04), 2) for i in range(6)]
        if stock_id % 37 == 0:
            profit[0] = None
        if stock_id % 53 == 0:
            profit[1] = -abs(profit[1])
        roce = round(rng.uniform(5, 38), 2) if stock_id % 49 != 0 else None
        roe = round(rng.uniform(3, 36), 2)
        debt = round(rng.uniform(0, 2.3), 2)
        dividend = round(rng.uniform(0, 4.5), 2)
        mcap = round(rng.uniform(800, 180000), 2)
        price = round(rng.uniform(35, 4000), 2)
        pe = round(rng.uniform(7, 65), 2) if stock_id % 43 != 0 else None

        for version_pos, (version_id, market_asof, _) in enumerate(VERSION_META):
            # Most fundamental observations stay the same day-to-day.
            # Some demo companies have a revised financial observation in v2.
            version_revenue = list(revenue)
            version_profit = list(profit)
            if version_pos == 1 and stock_id % 23 == 0:
                version_revenue[5] = round(version_revenue[5] * 1.08, 2)
                if version_profit[5] is not None:
                    version_profit[5] = round(version_profit[5] * 1.12, 2)

            for year_offset in range(6):
                year = 2021 + year_offset
                annuals.append((version_id, stock_id, year, version_revenue[year_offset], version_profit[year_offset]))

            pct_change = rng.uniform(-.22, .24) if version_pos else 0.0
            vmcap = round(mcap * (1 + pct_change), 2)
            vpe = round(pe * (1 + pct_change), 2) if pe is not None else None
            vprice = round(price * (1 + pct_change), 2)
            vroce = round(roce + rng.uniform(-2, 2), 2) if (roce is not None and version_pos and stock_id % 23 == 0) else roce
            vrev_cagr = [cagr(version_revenue[-1-n], version_revenue[-1], n) for n in (3, 4, 5)]
            vprofit_cagr = [cagr(version_profit[-1-n], version_profit[-1], n) for n in (3, 4, 5)]
            snapshots.append((
                version_id, stock_id, vprice, vmcap, vroce, roe, vpe, debt, dividend,
                *vrev_cagr, *vprofit_cagr,
            ))
    return stocks, snapshots, annuals


def export_reference_csv(output_dir: Path) -> None:
    """Export the exact records used by the SQLite demo (for audit/review)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stocks, snapshots, annuals = make_demo_records()
    specs = [
        ("demo_stock_master.csv", ["stock_id", "ticker", "company_name", "sector"], stocks),
        ("demo_metric_snapshots.csv", [
            "dataset_version", "stock_id", "close_price_inr", "market_cap_cr", "roce_pct", "roe_pct",
            "pe_ratio", "debt_to_equity", "dividend_yield_pct", "revenue_cagr_3y_pct",
            "revenue_cagr_4y_pct", "revenue_cagr_5y_pct", "profit_cagr_3y_pct",
            "profit_cagr_4y_pct", "profit_cagr_5y_pct",
        ], snapshots),
        ("demo_annual_financials.csv", ["dataset_version", "stock_id", "financial_year", "revenue_cr", "net_profit_cr"], annuals),
    ]
    for filename, header, rows in specs:
        with (output_dir / filename).open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)


if __name__ == "__main__":
    export_reference_csv(Path(__file__).resolve().parent / "sample_data")
    print("Generated illustrative CSVs (500 fictional securities, two dataset versions).")
