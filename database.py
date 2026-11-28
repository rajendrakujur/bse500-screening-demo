"""SQLite persistence for the rule-based screener prototype.

Ownership checks here are illustrative only: owner_id is an anonymous,
shareable workspace token, NOT authenticated customer identity.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from screening import execute_screen, validate_criteria
from seed_data import FINANCIAL_PUBLICATION_DATE, FINANCIAL_YEAR_END, VERSION_META, make_demo_records

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DEMO_DB_PATH", str(ROOT / "runtime" / "bse500_demo.sqlite")))

SCHEMA = """
CREATE TABLE IF NOT EXISTS dataset_versions (
  version_id TEXT PRIMARY KEY,
  market_asof_date TEXT NOT NULL,
  fundamentals_period_end TEXT NOT NULL,
  fundamentals_published_at TEXT NOT NULL,
  description TEXT NOT NULL,
  source_label TEXT NOT NULL DEFAULT 'SYNTHETIC - DO NOT USE FOR INVESTING'
);
CREATE TABLE IF NOT EXISTS stock_master (
  stock_id INTEGER PRIMARY KEY,
  ticker TEXT NOT NULL UNIQUE,
  company_name TEXT NOT NULL,
  sector TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metric_snapshots (
  dataset_version TEXT NOT NULL,
  stock_id INTEGER NOT NULL,
  close_price_inr REAL,
  market_cap_cr REAL,
  roce_pct REAL,
  roe_pct REAL,
  pe_ratio REAL,
  debt_to_equity REAL,
  dividend_yield_pct REAL,
  revenue_cagr_3y_pct REAL,
  revenue_cagr_4y_pct REAL,
  revenue_cagr_5y_pct REAL,
  profit_cagr_3y_pct REAL,
  profit_cagr_4y_pct REAL,
  profit_cagr_5y_pct REAL,
  PRIMARY KEY (dataset_version, stock_id),
  FOREIGN KEY(dataset_version) REFERENCES dataset_versions(version_id),
  FOREIGN KEY(stock_id) REFERENCES stock_master(stock_id)
);
CREATE TABLE IF NOT EXISTS annual_financials (
  dataset_version TEXT NOT NULL,
  stock_id INTEGER NOT NULL,
  financial_year INTEGER NOT NULL,
  revenue_cr REAL,
  net_profit_cr REAL,
  PRIMARY KEY (dataset_version,stock_id,financial_year)
);
CREATE TABLE IF NOT EXISTS saved_views (
  view_id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL,
  name TEXT NOT NULL,
  criteria_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS baskets (
  basket_id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL,
  name TEXT NOT NULL,
  criteria_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS basket_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  basket_id TEXT NOT NULL,
  dataset_version TEXT NOT NULL,
  executed_at TEXT NOT NULL,
  UNIQUE (basket_id, dataset_version),
  FOREIGN KEY(basket_id) REFERENCES baskets(basket_id) ON DELETE CASCADE,
  FOREIGN KEY(dataset_version) REFERENCES dataset_versions(version_id)
);
CREATE TABLE IF NOT EXISTS basket_members (
  snapshot_id TEXT NOT NULL,
  stock_id INTEGER NOT NULL,
  PRIMARY KEY(snapshot_id,stock_id),
  FOREIGN KEY(snapshot_id) REFERENCES basket_snapshots(snapshot_id) ON DELETE CASCADE,
  FOREIGN KEY(stock_id) REFERENCES stock_master(stock_id)
);
CREATE TABLE IF NOT EXISTS screen_runs (
  run_id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL,
  dataset_version TEXT NOT NULL,
  criteria_json TEXT NOT NULL,
  results_count INTEGER NOT NULL,
  executed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_views_owner ON saved_views(owner_id);
CREATE INDEX IF NOT EXISTS idx_baskets_owner ON baskets(owner_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_basket ON basket_snapshots(basket_id, executed_at);
CREATE INDEX IF NOT EXISTS idx_runs_owner ON screen_runs(owner_id);
CREATE INDEX IF NOT EXISTS idx_metric_dataset ON metric_snapshots(dataset_version);
"""


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connection(path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(path) if path is not None else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database(path: Path | str | None = None) -> None:
    with connection(path) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        # BEGIN IMMEDIATE prevents concurrent first-run seeding in one shared instance.
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT COUNT(*) FROM stock_master").fetchone()[0]
        if existing:
            return
        for version_id, asof, description in VERSION_META:
            conn.execute("""
                INSERT INTO dataset_versions
                (version_id,market_asof_date,fundamentals_period_end,fundamentals_published_at,description)
                VALUES(?,?,?,?,?)
            """, (version_id, asof, FINANCIAL_YEAR_END, FINANCIAL_PUBLICATION_DATE, description))
        stocks, snapshots, annuals = make_demo_records()
        conn.executemany("INSERT INTO stock_master(stock_id,ticker,company_name,sector) VALUES(?,?,?,?)", stocks)
        conn.executemany("""
            INSERT INTO metric_snapshots(
                dataset_version,stock_id,close_price_inr,market_cap_cr,roce_pct,roe_pct,
                pe_ratio,debt_to_equity,dividend_yield_pct,revenue_cagr_3y_pct,
                revenue_cagr_4y_pct,revenue_cagr_5y_pct,profit_cagr_3y_pct,
                profit_cagr_4y_pct,profit_cagr_5y_pct
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, snapshots)
        conn.executemany("""
            INSERT INTO annual_financials(dataset_version,stock_id,financial_year,revenue_cr,net_profit_cr)
            VALUES(?,?,?,?,?)
        """, annuals)


def list_versions(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM dataset_versions ORDER BY market_asof_date ASC")]


def list_sectors(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT sector FROM stock_master ORDER BY sector")]


def log_screen(conn: sqlite3.Connection, owner_id: str, dataset_version: str,
               criteria: dict, matched_count: int) -> None:
    criteria = validate_criteria(criteria)
    conn.execute("INSERT INTO screen_runs VALUES (?,?,?,?,?,?)", (
        str(uuid.uuid4()), owner_id, dataset_version,
        json.dumps(criteria, sort_keys=True), matched_count, now_utc(),
    ))


def _name(name: str) -> str:
    name = name.strip()
    if not (2 <= len(name) <= 70):
        raise ValueError("Names must be between 2 and 70 characters.")
    return name


def save_view(conn: sqlite3.Connection, owner_id: str, name: str, criteria: dict) -> str:
    criteria = validate_criteria(criteria)
    vid = str(uuid.uuid4())
    stamp = now_utc()
    conn.execute("INSERT INTO saved_views VALUES(?,?,?,?,?,?)", (
        vid, owner_id, _name(name), json.dumps(criteria, sort_keys=True), stamp, stamp,
    ))
    return vid


def list_views(conn: sqlite3.Connection, owner_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM saved_views WHERE owner_id=? ORDER BY updated_at DESC, name ASC", (owner_id,)
    )]


def update_view(conn: sqlite3.Connection, owner_id: str, view_id: str, name: str,
                criteria: dict | None = None) -> None:
    row = conn.execute("SELECT criteria_json FROM saved_views WHERE view_id=? AND owner_id=?", (view_id,owner_id)).fetchone()
    if row is None:
        raise PermissionError("View not found in this workspace.")
    cleaned = validate_criteria(criteria) if criteria is not None else json.loads(row[0])
    conn.execute("UPDATE saved_views SET name=?,criteria_json=?,updated_at=? WHERE view_id=? AND owner_id=?", (
        _name(name), json.dumps(cleaned, sort_keys=True), now_utc(), view_id, owner_id,
    ))


def delete_view(conn: sqlite3.Connection, owner_id: str, view_id: str) -> None:
    conn.execute("DELETE FROM saved_views WHERE owner_id=? AND view_id=?", (owner_id, view_id))


def _add_snapshot(conn: sqlite3.Connection, basket_id: str, version: str, matched: list[dict]) -> str:
    snapshot_id = str(uuid.uuid4())
    conn.execute("INSERT INTO basket_snapshots VALUES (?,?,?,?)", (
        snapshot_id, basket_id, version, now_utc(),
    ))
    conn.executemany("INSERT INTO basket_members VALUES(?,?)", (
        (snapshot_id, row["stock_id"]) for row in matched
    ))
    return snapshot_id


def create_basket(conn: sqlite3.Connection, owner_id: str, name: str,
                  criteria: dict, dataset_version: str) -> tuple[str, int]:
    """Create from server-recomputed results, not from caller-supplied ticker IDs."""
    criteria = validate_criteria(criteria)
    matched = execute_screen(conn, dataset_version, criteria)
    basket_id = str(uuid.uuid4())
    conn.execute("INSERT INTO baskets VALUES(?,?,?,?,?)", (
        basket_id, owner_id, _name(name), json.dumps(criteria, sort_keys=True), now_utc(),
    ))
    _add_snapshot(conn, basket_id, dataset_version, matched)
    return basket_id, len(matched)


def list_baskets(conn: sqlite3.Connection, owner_id: str) -> list[dict]:
    rows = conn.execute("""
      SELECT b.*, (
        SELECT COUNT(*) FROM basket_snapshots bs WHERE bs.basket_id=b.basket_id
      ) AS version_count
      FROM baskets b WHERE b.owner_id=? ORDER BY b.created_at DESC, b.name
    """, (owner_id,)).fetchall()
    return [dict(r) for r in rows]


def get_basket(conn: sqlite3.Connection, owner_id: str, basket_id: str) -> dict:
    row = conn.execute("SELECT * FROM baskets WHERE basket_id=? AND owner_id=?", (basket_id,owner_id)).fetchone()
    if row is None:
        raise PermissionError("Basket not found in this workspace.")
    return dict(row)


def rename_basket(conn: sqlite3.Connection, owner_id: str, basket_id: str, name: str) -> None:
    if conn.execute("UPDATE baskets SET name=? WHERE basket_id=? AND owner_id=?", (
        _name(name),basket_id,owner_id,
    )).rowcount == 0:
        raise PermissionError("Basket not found in this workspace.")


def delete_basket(conn: sqlite3.Connection, owner_id: str, basket_id: str) -> None:
    conn.execute("DELETE FROM baskets WHERE basket_id=? AND owner_id=?", (basket_id,owner_id))


def list_basket_snapshots(conn: sqlite3.Connection, owner_id: str, basket_id: str) -> list[dict]:
    get_basket(conn, owner_id, basket_id)
    return [dict(r) for r in conn.execute("""
       SELECT bs.*, dv.market_asof_date,
              (SELECT COUNT(*) FROM basket_members bm WHERE bm.snapshot_id=bs.snapshot_id) AS member_count
       FROM basket_snapshots bs
       JOIN dataset_versions dv ON dv.version_id=bs.dataset_version
       WHERE bs.basket_id=?
       ORDER BY dv.market_asof_date DESC,bs.executed_at DESC
    """, (basket_id,))]


def list_snapshot_stocks(conn: sqlite3.Connection, owner_id: str,
                         basket_id: str, snapshot_id: str) -> list[dict]:
    get_basket(conn, owner_id, basket_id)
    rows = conn.execute("""
       SELECT s.stock_id,s.ticker,s.company_name,s.sector,
              d.market_cap_cr,d.roce_pct,d.roe_pct,d.pe_ratio,
              d.revenue_cagr_5y_pct,d.profit_cagr_5y_pct
       FROM basket_members bm
       JOIN basket_snapshots bs ON bs.snapshot_id=bm.snapshot_id
       JOIN stock_master s ON s.stock_id=bm.stock_id
       JOIN metric_snapshots d ON d.dataset_version=bs.dataset_version AND d.stock_id=s.stock_id
       WHERE bm.snapshot_id=? AND bs.basket_id=?
       ORDER BY s.company_name
    """, (snapshot_id,basket_id)).fetchall()
    return [dict(r) for r in rows]


def refresh_basket(conn: sqlite3.Connection, owner_id: str,
                   basket_id: str, target_version: str) -> dict:
    """One transaction, frozen criteria, no duplicate version, no backward refresh."""
    basket = get_basket(conn, owner_id, basket_id)
    previous = list_basket_snapshots(conn, owner_id, basket_id)
    if not previous:
        raise ValueError("Basket has no initial snapshot.")
    target = conn.execute("SELECT market_asof_date FROM dataset_versions WHERE version_id=?", (target_version,)).fetchone()
    if target is None:
        raise ValueError("Unknown dataset version.")
    if target[0] < previous[0]["market_asof_date"]:
        raise ValueError("Cannot refresh a basket backwards to an older dataset.")
    if target_version == previous[0]["dataset_version"]:
        return {"status": "already_current", "added": [], "removed": [], "retained": [],
                "new_count": previous[0]["member_count"], "snapshot_id": previous[0]["snapshot_id"]}

    # Callers use one connection per operation. BEGIN IMMEDIATE serializes writers.
    conn.execute("BEGIN IMMEDIATE")
    # Re-read after acquiring the writer lock to avoid conflicting concurrent refreshes.
    newest = list_basket_snapshots(conn, owner_id, basket_id)[0]
    if newest["dataset_version"] == target_version:
        return {"status": "already_current", "added": [], "removed": [], "retained": [],
                "new_count": newest["member_count"], "snapshot_id": newest["snapshot_id"]}
    if target[0] < newest["market_asof_date"]:
        raise ValueError("Cannot refresh a basket backwards to an older dataset.")

    earlier_rows = list_snapshot_stocks(conn, owner_id, basket_id, newest["snapshot_id"])
    old_set = {r["ticker"] for r in earlier_rows}
    new_rows = execute_screen(conn, target_version, json.loads(basket["criteria_json"]))
    new_set = {r["ticker"] for r in new_rows}
    snapshot_id = _add_snapshot(conn, basket_id, target_version, new_rows)
    return {
        "status": "refreshed", "snapshot_id": snapshot_id,
        "added": sorted(new_set - old_set), "removed": sorted(old_set - new_set),
        "retained": sorted(new_set & old_set), "new_count": len(new_set),
    }
