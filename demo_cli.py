"""Run a real SQLite end-to-end demonstration with no Streamlit dependency."""
import tempfile
from pathlib import Path
from database import connection, create_basket, initialize_database, list_basket_snapshots, refresh_basket
from screening import execute_screen, summarize_rules

criteria = {
    "combine": "AND",
    "rules": [
        {"metric": "roce_pct", "op": ">=", "value": 15},
        {"metric": "pe_ratio", "op": "<=", "value": 35},
        {"metric": "revenue_cagr_5y_pct", "op": ">=", "value": 8},
    ],
    "sectors": [],
}


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test_demo.sqlite"
        initialize_database(db)
        with connection(db) as conn:
            rows = execute_screen(conn, "DEMO-2026-11-26", criteria)
            basket_id, n = create_basket(conn, "cli-demo", "Quality Growth", criteria, "DEMO-2026-11-26")
        with connection(db) as conn:
            diff = refresh_basket(conn, "cli-demo", basket_id, "DEMO-2026-11-27")
        with connection(db) as conn:
            versions = list_basket_snapshots(conn, "cli-demo", basket_id)
        print("Rules:", summarize_rules(criteria))
        print("Dataset universe: 500 fictional securities (NOT real BSE 500)")
        print("Original basket:", n, "stocks")
        print("New basket:", diff["new_count"], "stocks")
        print("Added:", len(diff["added"]), "Removed:", len(diff["removed"]), "Retained:", len(diff["retained"]))
        print("Historical snapshots retained:", len(versions))
        print("Sample qualifying tickers:", ", ".join(r["ticker"] for r in rows[:7]))


if __name__ == "__main__":
    main()
