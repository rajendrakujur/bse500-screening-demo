# Data contract for a future approved BSE 500 feed

The supplied CSVs are **fictional** test fixtures. This document describes what a real ingestion pipeline would need. It does **not** grant a license to use BSE or vendor data.

## BSE 500 eligible universe

Required fields per unique stock/security: `stock_id` (stable identifier), `ticker`, `company_name`, `exchange_identifier`, `sector`, `membership_effective_from`, `membership_effective_to`, `source`, and `ingested_at`.

The index constituents must correspond to the **as-of date** of the screen. A complete list from the present cannot be retroactively treated as historical membership.

## Market and fundamental metrics

| Metric | Meaning | Typical date requirements |
|---|---|---|
| `close_price_inr` | Adjusted or unadjusted closing price, documented consistently | Prior completed trading date |
| `market_cap_cr` | Market capitalization, in INR crore | Prior completed trading date |
| `roce_pct` | Return on capital employed, with agreed numerator/denominator | Fiscal period end, filing/publication date |
| `roe_pct` | Return on equity, with agreed numerator/denominator | Fiscal period end, filing/publication date |
| `pe_ratio` | Price-to-earnings multiple, documented EPS basis | Market date plus earnings reporting period |
| `debt_to_equity` | Debt/equity multiple with debt definition | Fiscal period end, publication date |
| `dividend_yield_pct` | Trailing or forward yield, methodology agreed | Market and dividend record dates |
| `revenue_cagr_Ny_pct` | N-year revenue CAGR | Comparable reported annual amounts with availability dates |
| `profit_cagr_Ny_pct` | N-year net-profit CAGR | Comparable reported annual amounts with availability dates |

All metrics should additionally carry `source_id`, `source_license`, `fiscal_period`, `publication_timestamp`, `last_validated_at`, and an explicit `is_missing`/quality state where necessary.

## Validation gates before publishing a new dataset

1. Universe membership corresponds to the target date, and stock identifiers are unique.
2. Required columns exist, numeric fields have correct units and invalid values are represented as nulls rather than fabricated zeros.
3. Source-market dates and financial-publication dates are recorded independently.
4. Ratios and CAGRs are computed using approved formulas and fiscal comparability rules.
5. Old validated versions remain intact if new data fails validation.
6. New snapshot publishing is atomic; screening queries see only a fully approved version.
7. Entitlements and permitted use, including redistribution to a public demo, are checked before ingestion.

## Why we intentionally do not ship real data

Without verified approval for redistribution and a consistent five-year financial history, shipping real names alongside made-up ratios would be misleading. The demo tests the *technology*; real data ingestion is a separate business/data-contract dependency.
