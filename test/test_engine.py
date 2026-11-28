import json
from pathlib import Path

import pytest

from database import (
    connection, create_basket, get_basket, initialize_database,
    list_basket_snapshots, list_baskets, list_snapshot_stocks, list_views,
    log_screen, refresh_basket, save_view, update_view,
)
from screening import InvalidFilter, compile_screen_sql, execute_screen, validate_criteria
from seed_data import cagr

V1 = "DEMO-2026-11-26"
V2 = "DEMO-2026-11-27"
OWNER = "workspace-a"
CRITERIA = {"combine": "AND", "sectors": [], "rules": [
    {"metric": "roce_pct", "op": ">=", "value": 15},
    {"metric": "pe_ratio", "op": "<=", "value": 35},
    {"metric": "revenue_cagr_5y_pct", "op": ">=", "value": 8},
]}


@pytest.fixture
def dbpath(tmp_path):
    db = tmp_path / "demo.sqlite"
    initialize_database(db)
    return db


def test_seed_has_exactly_500_fictional_stocks_and_two_versions(dbpath):
    with connection(dbpath) as conn:
        assert conn.execute("SELECT COUNT(*) FROM stock_master").fetchone()[0] == 500
        assert conn.execute("SELECT COUNT(*) FROM metric_snapshots").fetchone()[0] == 1000
        assert conn.execute("SELECT COUNT(*) FROM annual_financials").fetchone()[0] == 6000
        assert conn.execute("SELECT COUNT(*) FROM dataset_versions").fetchone()[0] == 2


def test_screen_all_eligible_and_and_or_behavior(dbpath):
    with connection(dbpath) as conn:
        assert len(execute_screen(conn, V1, {"rules": [], "combine": "AND"})) == 500
        and_rows = execute_screen(conn, V1, CRITERIA)
        or_rows = execute_screen(conn, V1, {**CRITERIA, "combine": "OR"})
    assert 0 < len(and_rows) < len(or_rows) < 500
    assert all((r["roce_pct"] is not None and r["roce_pct"] >= 15 and r["pe_ratio"] <= 35 and
                r["revenue_cagr_5y_pct"] is not None and r["revenue_cagr_5y_pct"] >= 8) for r in and_rows)


def test_between_and_sector_restriction(dbpath):
    c = {"combine": "AND", "sectors": ["IT Services"], "rules": [
        {"metric": "pe_ratio", "op": "between", "value": 15, "upper": 25}
    ]}
    with connection(dbpath) as conn:
        result = execute_screen(conn, V1, c)
    assert all(r["sector"] == "IT Services" and 15 <= r["pe_ratio"] <= 25 for r in result)


def test_sql_injection_field_and_operator_blocked():
    for bad in [
        {"metric": "pe_ratio); DROP TABLE stock_master;--", "op": ">=", "value": 0},
        {"metric": "pe_ratio", "op": ">= 0 OR 1=1", "value": 0},
    ]:
        with pytest.raises(InvalidFilter):
            compile_screen_sql({"combine": "AND", "rules": [bad]})
    with pytest.raises(InvalidFilter):
        validate_criteria({"rules": [{"metric": "pe_ratio", "op": "between", "value": 10, "upper": 2}]})
    with pytest.raises(InvalidFilter):
        validate_criteria({"rules": [{"metric": "pe_ratio", "op": ">", "value": float("inf")} ]})


def test_non_positive_endpoints_cannot_have_cagr():
    assert cagr(100, 121, 2) == 10.0
    assert cagr(0, 121, 2) is None
    assert cagr(None, 121, 2) is None
    assert cagr(-100, 121, 2) is None


def test_unknown_cagr_excluded_by_numeric_rule(dbpath):
    with connection(dbpath) as conn:
        no_data = conn.execute("SELECT COUNT(*) FROM metric_snapshots WHERE dataset_version=? AND profit_cagr_5y_pct IS NULL", (V1,)).fetchone()[0]
        selected = execute_screen(conn, V1, {"rules": [{"metric": "profit_cagr_5y_pct", "op": ">=", "value": -100}]})
    assert no_data > 0
    assert len(selected) == 500 - no_data


def test_basket_refresh_keeps_prior_snapshot_and_shows_changes(dbpath):
    with connection(dbpath) as conn:
        basket, before_count = create_basket(conn, OWNER, "Quality Growth", CRITERIA, V1)
    with connection(dbpath) as conn:
        snapshots = list_basket_snapshots(conn, OWNER, basket)
        original = list_snapshot_stocks(conn, OWNER, basket, snapshots[0]["snapshot_id"])
    assert len(snapshots) == 1 and len(original) == before_count

    with connection(dbpath) as conn:
        diff = refresh_basket(conn, OWNER, basket, V2)
    assert diff["status"] == "refreshed"
    with connection(dbpath) as conn:
        snapshots = list_basket_snapshots(conn, OWNER, basket)
        latest = list_snapshot_stocks(conn, OWNER, basket, snapshots[0]["snapshot_id"])
        untouched_original = list_snapshot_stocks(conn, OWNER, basket, snapshots[1]["snapshot_id"])
    assert len(snapshots) == 2
    assert latest != original
    assert original == untouched_original
    assert len(diff["added"]) + len(diff["retained"]) == len(latest)
    assert len(diff["removed"]) + len(diff["retained"]) == len(original)

    with connection(dbpath) as conn:
        repeated = refresh_basket(conn, OWNER, basket, V2)
        assert repeated["status"] == "already_current"
        assert len(list_basket_snapshots(conn, OWNER, basket)) == 2


def test_saved_view_update_does_not_change_existing_basket(dbpath):
    with connection(dbpath) as conn:
        view_id = save_view(conn, OWNER, "First view", CRITERIA)
        basket_id, n = create_basket(conn, OWNER, "First basket", CRITERIA, V1)
    new_criteria = {"combine": "AND", "rules": [{"metric": "roce_pct", "op": ">=", "value": 30}]}
    with connection(dbpath) as conn:
        update_view(conn, OWNER, view_id, "Updated view", new_criteria)
        saved_view = list_views(conn, OWNER)[0]
        saved_basket = get_basket(conn, OWNER, basket_id)
    assert json.loads(saved_view["criteria_json"])["rules"][0]["value"] == 30
    assert json.loads(saved_basket["criteria_json"])["rules"][0]["value"] == 15


def test_workspace_isolation(dbpath):
    with connection(dbpath) as conn:
        basket, _ = create_basket(conn, OWNER, "Private demo basket", CRITERIA, V1)
    with connection(dbpath) as conn:
        assert list_baskets(conn, "workspace-b") == []
        with pytest.raises(PermissionError):
            get_basket(conn, "workspace-b", basket)
        with pytest.raises(PermissionError):
            list_basket_snapshots(conn, "workspace-b", basket)
    # Token separation is demonstrative, not authentication.


def test_log_screen_has_dataset_version(dbpath):
    with connection(dbpath) as conn:
        rows = execute_screen(conn, V1, CRITERIA)
        log_screen(conn, OWNER, V1, CRITERIA, len(rows))
    with connection(dbpath) as conn:
        r = conn.execute("SELECT * FROM screen_runs WHERE owner_id=?", (OWNER,)).fetchone()
    assert r["dataset_version"] == V1
    assert r["results_count"] == len(rows)
