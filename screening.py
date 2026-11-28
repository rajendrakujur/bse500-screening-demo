"""Allow-listed, parameterized SQL rule engine for BSE500-style screening."""
from __future__ import annotations

import json
import math
import sqlite3
from typing import Any

# Metric names used in UI and SQL; user input is NEVER interpolated as a column.
METRICS: dict[str, tuple[str, str]] = {
    "roce_pct": ("ROCE", "%"),
    "roe_pct": ("ROE", "%"),
    "pe_ratio": ("P/E", "x"),
    "market_cap_cr": ("Market cap", "₹ crore"),
    "debt_to_equity": ("Debt / equity", "x"),
    "dividend_yield_pct": ("Dividend yield", "%"),
    "revenue_cagr_3y_pct": ("Revenue CAGR (3Y)", "%"),
    "revenue_cagr_4y_pct": ("Revenue CAGR (4Y)", "%"),
    "revenue_cagr_5y_pct": ("Revenue CAGR (5Y)", "%"),
    "profit_cagr_3y_pct": ("Profit CAGR (3Y)", "%"),
    "profit_cagr_4y_pct": ("Profit CAGR (4Y)", "%"),
    "profit_cagr_5y_pct": ("Profit CAGR (5Y)", "%"),
}
OPERATORS = {">": ">", ">=": ">=", "<": "<", "<=": "<=", "=": "=", "between": "BETWEEN"}


class InvalidFilter(ValueError):
    pass


def _numeric(value: Any) -> float:
    if isinstance(value, bool):
        raise InvalidFilter("A filter value must be a number.")
    try:
        n = float(value)
    except (ValueError, TypeError) as e:
        raise InvalidFilter("A filter value must be a number.") from e
    if not math.isfinite(n) or abs(n) > 1e12:
        raise InvalidFilter("Filter values must be finite numbers in a supported range.")
    return n


def validate_criteria(criteria: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(criteria, dict):
        raise InvalidFilter("Invalid criteria format.")
    combine = criteria.get("combine", "AND")
    if combine not in ("AND", "OR"):
        raise InvalidFilter("Choose AND or OR as the filter combination.")
    rules = criteria.get("rules", [])
    if not isinstance(rules, list) or len(rules) > 12:
        raise InvalidFilter("A screen may contain up to 12 rules.")
    cleaned_rules = []
    for rule in rules:
        if not isinstance(rule, dict):
            raise InvalidFilter("Invalid rule definition.")
        metric = rule.get("metric")
        op = rule.get("op")
        if metric not in METRICS or op not in OPERATORS:
            raise InvalidFilter("Unsupported metric or operator.")
        value = _numeric(rule.get("value"))
        cleaned = {"metric": metric, "op": op, "value": value}
        if op == "between":
            upper = _numeric(rule.get("upper"))
            if value > upper:
                raise InvalidFilter("'Between' needs a lower value that does not exceed the upper value.")
            cleaned["upper"] = upper
        cleaned_rules.append(cleaned)
    sectors = criteria.get("sectors", [])
    if not isinstance(sectors, list) or len(sectors) > 20 or any(not isinstance(s, str) or len(s) > 80 for s in sectors):
        raise InvalidFilter("Invalid sector list.")
    return {"combine": combine, "rules": cleaned_rules, "sectors": sorted(set(sectors))}


def compile_screen_sql(criteria: dict[str, Any]) -> tuple[str, list[Any]]:
    """Return SQL with '?' placeholders and bound parameters (excluding dataset version)."""
    c = validate_criteria(criteria)
    terms = []
    params: list[Any] = []
    for r in c["rules"]:
        column = f"d.{r['metric']}"  # allowed via METRICS validation
        if r["op"] == "between":
            terms.append(f"({column} BETWEEN ? AND ?)")
            params.extend([r["value"], r["upper"]])
        else:
            terms.append(f"({column} {OPERATORS[r['op']]} ?)")
            params.append(r["value"])
    where_parts = ["d.dataset_version = ?"]
    if c["sectors"]:
        placeholders = ", ".join("?" for _ in c["sectors"])
        where_parts.append(f"s.sector IN ({placeholders})")
    # Individual numeric rules compose as requested; sector eligibility is always ANDed.
    rule_sql = f" {c['combine']} ".join(terms)
    if rule_sql:
        where_parts.append("(" + rule_sql + ")")
    sql = f"""
        SELECT s.stock_id, s.ticker, s.company_name, s.sector,
               d.close_price_inr, d.market_cap_cr, d.roce_pct, d.roe_pct,
               d.pe_ratio, d.debt_to_equity, d.dividend_yield_pct,
               d.revenue_cagr_3y_pct, d.revenue_cagr_4y_pct, d.revenue_cagr_5y_pct,
               d.profit_cagr_3y_pct, d.profit_cagr_4y_pct, d.profit_cagr_5y_pct
        FROM stock_master AS s
        JOIN metric_snapshots AS d ON d.stock_id = s.stock_id
        WHERE {' AND '.join(where_parts)}
        ORDER BY s.company_name ASC
    """
    # The first value (dataset_version) is supplied by the caller.
    full_params: list[Any] = []
    if c["sectors"]:
        full_params.extend(c["sectors"])
    full_params.extend(params)
    return sql, full_params


def execute_screen(conn: sqlite3.Connection, dataset_version: str, criteria: dict[str, Any]) -> list[dict[str, Any]]:
    if not conn.execute("SELECT 1 FROM dataset_versions WHERE version_id = ?", (dataset_version,)).fetchone():
        raise InvalidFilter("Selected dataset version is unavailable.")
    sql, bound = compile_screen_sql(criteria)
    records = conn.execute(sql, [dataset_version, *bound]).fetchall()
    return [dict(row) for row in records]


def summarize_rules(criteria: dict[str, Any]) -> str:
    c = validate_criteria(criteria)
    parts = []
    for rule in c["rules"]:
        label = METRICS[rule["metric"]][0]
        if rule["op"] == "between":
            parts.append(f"{label} between {rule['value']:g} and {rule['upper']:g}")
        else:
            parts.append(f"{label} {rule['op']} {rule['value']:g}")
    joined = f" {c['combine']} ".join(parts) if parts else "All eligible securities"
    if c["sectors"]:
        joined += f" · Sectors: {', '.join(c['sectors'])}"
    return joined
