"""BSE500-style stock-screening and basket-management demonstration.

All seeded companies and metric values are fictional. No official JSW One
Finance affiliation, licensed BSE 500 data, advice, or real user login.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime

import pandas as pd
import streamlit as st

from database import (
    connection, create_basket, delete_basket, delete_view, get_basket,
    initialize_database, list_basket_snapshots, list_baskets, list_sectors,
    list_snapshot_stocks, list_versions, list_views, log_screen, refresh_basket,
    rename_basket, save_view, update_view,
)
from screening import METRICS, InvalidFilter, compile_screen_sql, execute_screen, summarize_rules, validate_criteria

st.set_page_config(page_title="Stock Screening | Technology Prototype", page_icon="📈", layout="wide")

# Restrained styling inspired by the PRD's navy/red palette, without copying logos.
st.markdown("""
<style>
:root {--jsw-navy:#122B49;--jsw-red:#C92D3E;}
.block-container {max-width:1350px;padding-top:1.9rem;}
h1, h2, h3 {color:#122B49;}
[data-testid="stSidebar"] {background:#F4F7FA;}
.demo-banner {background:#FFF6EC;border-left:4px solid #D68A30;padding:12px 17px;border-radius:7px;
  color:#654314;font-size:0.92rem;margin-bottom:1rem;}
.hero-eyebrow {font-size:.8rem;letter-spacing:.15em;font-weight:700;color:#C92D3E;}
.hero-title {color:#122B49;font-size:2.05rem;font-weight:740;line-height:1.13;margin:.3rem 0;}
.hero-sub {color:#5B6B7C;font-size:1rem;margin-bottom:1.1rem;}
</style>
""", unsafe_allow_html=True)

DEFAULT_METRICS = (
    ("roce_pct", "ROCE at least (%)", ">=", 15.0, True),
    ("roe_pct", "ROE at least (%)", ">=", 12.0, False),
    ("pe_ratio", "P/E at most (x)", "<=", 35.0, True),
    ("market_cap_cr", "Market cap at least (₹ crore)", ">=", 1000.0, False),
    ("debt_to_equity", "Debt/equity at most (x)", "<=", 1.0, False),
    ("revenue_cagr_5y_pct", "Revenue CAGR 5Y at least (%)", ">=", 8.0, True),
    ("profit_cagr_3y_pct", "Profit CAGR 3Y at least (%)", ">=", 10.0, False),
)
PAGE_NAMES = ["Stock screener", "Saved views", "My baskets", "History & data"]


def init_session() -> str:
    # Deliberately NON-AUTHENTICATED. The URL token is an interview-demo workspace,
    # not a secure account, and must never hold client/personal information.
    existing = st.query_params.get("workspace", "")
    if not isinstance(existing, str) or not re.fullmatch(r"[0-9a-f\-]{36}", existing):
        existing = str(uuid.uuid4())
        st.query_params["workspace"] = existing
    for metric, label, op, default, enabled in DEFAULT_METRICS:
        st.session_state.setdefault(f"use_{metric}", enabled)
        st.session_state.setdefault(f"value_{metric}", default)
    st.session_state.setdefault("rule_join", "AND")
    st.session_state.setdefault("selected_sectors", [])
    st.session_state.setdefault("advanced_use", False)
    st.session_state.setdefault("advanced_metric", "dividend_yield_pct")
    st.session_state.setdefault("advanced_op", "between")
    st.session_state.setdefault("advanced_low", 1.0)
    st.session_state.setdefault("advanced_high", 4.0)
    st.session_state.setdefault("nav", "Stock screener")
    return existing


def make_criteria() -> dict:
    rules = []
    for metric, label, op, value, enabled in DEFAULT_METRICS:
        if st.session_state.get(f"use_{metric}", False):
            rules.append({"metric": metric, "op": op, "value": st.session_state[f"value_{metric}"]})
    if st.session_state.get("advanced_use", False):
        rule = {
            "metric": st.session_state["advanced_metric"],
            "op": st.session_state["advanced_op"],
            "value": st.session_state["advanced_low"],
        }
        if rule["op"] == "between":
            rule["upper"] = st.session_state["advanced_high"]
        rules.append(rule)
    return validate_criteria({
        "combine": st.session_state["rule_join"],
        "rules": rules,
        "sectors": st.session_state.get("selected_sectors", []),
    })


def load_view_into_widgets(criteria: dict) -> None:
    c = validate_criteria(criteria)
    st.session_state["rule_join"] = c["combine"]
    st.session_state["selected_sectors"] = c["sectors"]
    # Remaining supported rules are mapped to one advanced rule field.
    unmatched = []
    for metric, label, op, default, enabled in DEFAULT_METRICS:
        match = next((r for r in c["rules"] if r["metric"] == metric and r["op"] == op), None)
        st.session_state[f"use_{metric}"] = match is not None
        st.session_state[f"value_{metric}"] = float(match["value"]) if match else default
    for rule in c["rules"]:
        if not any(rule["metric"] == metric and rule["op"] == op for metric, _, op, _, _ in DEFAULT_METRICS):
            unmatched.append(rule)
    # UI supports one custom rule; the SQL engine can handle up to twelve.
    if unmatched:
        r = unmatched[0]
        st.session_state["advanced_use"] = True
        st.session_state["advanced_metric"] = r["metric"]
        st.session_state["advanced_op"] = r["op"]
        st.session_state["advanced_low"] = float(r["value"])
        st.session_state["advanced_high"] = float(r.get("upper", r["value"]))
        if len(unmatched) > 1:
            st.session_state["load_warning"] = "This interface supports one additional custom rule. The saved view has more; review all criteria before rerunning."
    else:
        st.session_state["advanced_use"] = False
    st.session_state["nav"] = "Stock screener"


def table_for_rows(rows: list[dict]) -> pd.DataFrame:
    columns = {
        "ticker": "Ticker", "company_name": "Company", "sector": "Sector",
        "close_price_inr": "Close (₹)", "market_cap_cr": "MCap (₹ Cr)",
        "roce_pct": "ROCE %", "roe_pct": "ROE %", "pe_ratio": "P/E",
        "debt_to_equity": "D/E", "dividend_yield_pct": "Div yield %",
        "revenue_cagr_3y_pct": "Rev 3Y %", "revenue_cagr_4y_pct": "Rev 4Y %",
        "revenue_cagr_5y_pct": "Rev 5Y %", "profit_cagr_3y_pct": "PAT 3Y %",
        "profit_cagr_4y_pct": "PAT 4Y %", "profit_cagr_5y_pct": "PAT 5Y %",
    }
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df[[c for c in columns if c in df.columns]].rename(columns=columns)


def show_header(section: str, subtitle: str) -> None:
    st.markdown('<div class="hero-eyebrow">RULE-BASED EQUITY SCREENING · TECHNICAL DEMONSTRATION</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="hero-title">{section}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="hero-sub">{subtitle}</div>', unsafe_allow_html=True)
    st.markdown('<div class="demo-banner"><b>DEMONSTRATION DATA ONLY.</b> All 500 companies and financial values in this prototype are fictional. This is a BSE 500-sized test universe, <b>not</b> an official BSE 500 constituent feed or investment advice. Workspace access is not authenticated.</div>', unsafe_allow_html=True)


def screen_page(owner: str, versions: list[dict], sectors: list[str]) -> None:
    show_header("Stock screener", "Define transparent financial rules, execute an SQL screen and save the result.")
    if st.session_state.pop("load_warning", None):
        st.warning("One or more custom rules from the saved view need review before running.")
    with st.form("stock_screen_form"):
        left, right = st.columns([1, 1])
        with left:
            st.selectbox("Data snapshot", [v["version_id"] for v in versions],
                index=0, format_func=lambda x: x + " · " + next(v["description"] for v in versions if v["version_id"] == x),
                key="screen_version")
        with right:
            st.radio("Combine selected financial rules", ["AND", "OR"], horizontal=True, key="rule_join")
        st.multiselect("Sector (optional)", sectors, key="selected_sectors",
            help="Sector selection is always an eligibility constraint; AND/OR applies to financial rules only.")
        st.markdown("#### Core investor filters")
        col1, col2 = st.columns(2)
        for index, (metric, label, op, default, enabled) in enumerate(DEFAULT_METRICS):
            with (col1 if index % 2 == 0 else col2):
                a, b = st.columns([1, 2.6], vertical_alignment="bottom")
                with a:
                    st.checkbox("Use", key=f"use_{metric}", help=f"Include {METRICS[metric][0]} in the screen")
                with b:
                    st.number_input(label, step=1.0, format="%.2f", key=f"value_{metric}")
        with st.expander("Additional custom rule (optional)"):
            st.checkbox("Enable custom rule", key="advanced_use")
            c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
            with c1:
                st.selectbox("Metric", list(METRICS), format_func=lambda m: METRICS[m][0], key="advanced_metric")
            with c2:
                st.selectbox("Operator", [">=", "<=", ">", "<", "=", "between"], key="advanced_op")
            with c3:
                st.number_input("Value / lower", step=1.0, format="%.2f", key="advanced_low")
            with c4:
                st.number_input("Upper (between)", step=1.0, format="%.2f", key="advanced_high")
        submitted = st.form_submit_button("Run stock screen", type="primary", use_container_width=True)
    if submitted:
        try:
            criteria = make_criteria()
            with connection() as conn:
                records = execute_screen(conn, st.session_state["screen_version"], criteria)
                log_screen(conn, owner, st.session_state["screen_version"], criteria, len(records))
            st.session_state["screen_result"] = {
                "criteria": criteria,
                "records": records,
                "dataset_version": st.session_state["screen_version"],
            }
            st.success(f"Screen executed successfully: {len(records)} qualifying securities.")
        except (InvalidFilter, ValueError) as exc:
            st.error(f"Please review the selected filter conditions: {exc}")
        except sqlite3.OperationalError:
            st.error("The screening database is temporarily busy. Please try running the screen again.")

    result = st.session_state.get("screen_result")
    if not result:
        st.info("Choose your filters and select **Run stock screen**. The results will appear here.")
        return
    version = next((v for v in versions if v["version_id"] == result["dataset_version"]), None)
    st.divider()
    k1, k2, k3 = st.columns(3)
    k1.metric("Stocks passing filters", len(result["records"]))
    k2.metric("Universe (demonstration)", "500")
    k3.metric("Market as-of (simulated)", version["market_asof_date"] if version else "Unknown")
    st.caption("Filter logic: " + summarize_rules(result["criteria"]))
    st.caption("Financial reporting period: " + version["fundamentals_period_end"] +
               " · Illustrative publication date: " + version["fundamentals_published_at"] if version else "")
    if result["records"]:
        df = table_for_rows(result["records"])
        st.dataframe(df, use_container_width=True, hide_index=True, height=330)
        st.download_button("Download matching stocks (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "screen_results_demo.csv", mime="text/csv")
    else:
        st.info("No companies qualify under these rules. Try adjusting the thresholds.")
    with st.expander("Inspect the parameterized SQL query"):
        sql, param_values = compile_screen_sql(result["criteria"])
        st.code(sql.strip(), language="sql")
        st.caption("Values are bound separately. The first parameter is the dataset version; additional values follow the sector and financial filters.")
        st.code(repr([result["dataset_version"], *param_values]), language="python")

    st.markdown("#### Save this screening result")
    vcol, bcol = st.columns(2)
    with vcol:
        name = st.text_input("Saved view name", value="Quality Growth Screen", key="new_view_name")
        if st.button("Save criteria as view", use_container_width=True):
            try:
                with connection() as conn:
                    save_view(conn, owner, name, result["criteria"])
                st.success(f"Saved view '{name.strip()}'.")
            except ValueError as exc:
                st.error(str(exc))
    with bcol:
        name = st.text_input("Basket name", value="Quality Growth Basket", key="new_basket_name")
        if st.button("Create basket from results", use_container_width=True):
            try:
                with connection() as conn:
                    _, count = create_basket(conn, owner, name, result["criteria"], result["dataset_version"])
                st.success(f"Created '{name.strip()}' with {count} stocks. Open **My baskets** to refresh it.")
            except ValueError as exc:
                st.error(str(exc))


def saved_views_page(owner: str) -> None:
    show_header("Saved screening views", "A view preserves screening conditions; it does not freeze a list of stocks.")
    with connection() as conn:
        views = list_views(conn, owner)
    if not views:
        st.info("No saved views yet. Run a screen and save the criteria from the Stock screener page.")
        return
    by_id = {v["view_id"]: v for v in views}
    chosen = st.selectbox("Your saved views", list(by_id), format_func=lambda k: by_id[k]["name"])
    view = by_id[chosen]
    criteria = json.loads(view["criteria_json"])
    st.markdown("**Rules:** " + summarize_rules(criteria))
    st.caption("Updated: " + view["updated_at"])
    st.button("Open this view in screener", type="primary",
              on_click=load_view_into_widgets, args=(criteria,))
    st.divider()
    new_name = st.text_input("Rename view", value=view["name"], key=f"rename_view_{chosen}")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Save name change", use_container_width=True):
            try:
                with connection() as conn:
                    update_view(conn, owner, chosen, new_name)
                st.success("View renamed.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    with col2:
        if st.button("Update view from last executed screen", use_container_width=True,
                     disabled=st.session_state.get("screen_result") is None):
            with connection() as conn:
                update_view(conn, owner, chosen, new_name, st.session_state["screen_result"]["criteria"])
            st.success("View criteria updated. Existing basket rules are unchanged.")
            st.rerun()
    confirm = st.checkbox("I understand that deleting this view cannot be undone")
    if st.button("Delete saved view", disabled=not confirm):
        with connection() as conn:
            delete_view(conn, owner, chosen)
        st.success("View deleted. Previously created baskets were not affected.")
        st.rerun()


def baskets_page(owner: str, versions: list[dict]) -> None:
    show_header("My baskets", "Each basket stores a frozen rule set and a versioned list of qualifying stocks.")
    with connection() as conn:
        baskets = list_baskets(conn, owner)
    if not baskets:
        st.info("No baskets yet. Create one from the Stock screener results first.")
        return
    by_id = {b["basket_id"]: b for b in baskets}
    chosen = st.selectbox("Your baskets", list(by_id), format_func=lambda k: by_id[k]["name"])
    with connection() as conn:
        basket = get_basket(conn, owner, chosen)
        snapshots = list_basket_snapshots(conn, owner, chosen)
        latest = snapshots[0]
        members = list_snapshot_stocks(conn, owner, chosen, latest["snapshot_id"])
    st.markdown("**Basket rules:** " + summarize_rules(json.loads(basket["criteria_json"])))
    a, b, c = st.columns(3)
    a.metric("Current basket stocks", len(members))
    b.metric("Snapshot versions", len(snapshots))
    c.metric("Market as-of (simulated)", latest["market_asof_date"])
    st.dataframe(table_for_rows(members), use_container_width=True, hide_index=True, height=300)
    st.markdown("#### Refresh using the latest simulated dataset")
    latest_version = versions[-1]["version_id"]
    st.caption("The basket's original criteria are re-run against " + latest_version + ". The previous snapshot is retained.")
    if st.button("Refresh this basket", type="primary"):
        try:
            with connection() as conn:
                info = refresh_basket(conn, owner, chosen, latest_version)
            st.session_state["refresh_info"] = {"basket_id": chosen, **info}
            st.rerun()
        except (ValueError, PermissionError) as exc:
            st.error(str(exc))
        except sqlite3.OperationalError:
            st.error("The database is busy. Your existing basket is unchanged; please retry the refresh.")
    info = st.session_state.get("refresh_info", {})
    if info.get("basket_id") == chosen:
        if info["status"] == "already_current":
            st.info("Already refreshed for this dataset. No duplicate basket snapshot was created.")
        else:
            st.success("Refresh complete — the earlier basket snapshot has been preserved.")
            ca, cr, cu = st.columns(3)
            ca.metric("Added", len(info["added"]))
            cr.metric("Removed", len(info["removed"]))
            cu.metric("Retained", len(info["retained"]))
            with st.expander("Inspect membership changes", expanded=True):
                st.write("**Added:** " + (", ".join(info["added"]) or "None"))
                st.write("**Removed:** " + (", ".join(info["removed"]) or "None"))
                st.write("**Retained:** " + (", ".join(info["retained"][:45]) + ("…" if len(info["retained"]) > 45 else "") or "None"))

    st.divider()
    renamed = st.text_input("Basket name", basket["name"], key=f"basket_rename_{chosen}")
    if st.button("Rename basket"):
        try:
            with connection() as conn:
                rename_basket(conn, owner, chosen, renamed)
            st.success("Basket renamed.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    confirm = st.checkbox("Confirm permanent deletion of this basket and its snapshots")
    if st.button("Delete basket", disabled=not confirm):
        with connection() as conn:
            delete_basket(conn, owner, chosen)
        st.session_state.pop("refresh_info", None)
        st.success("Basket deleted.")
        st.rerun()


def history_page(owner: str, versions: list[dict]) -> None:
    show_header("History & data", "Review immutable basket snapshots and understand the dataset behind each screen.")
    st.markdown("#### Available market-data versions")
    table = pd.DataFrame(versions)[["version_id", "market_asof_date", "fundamentals_period_end", "fundamentals_published_at", "source_label"]]
    st.dataframe(table.rename(columns={"version_id": "Version", "market_asof_date": "Market as-of", "fundamentals_period_end": "Financial period", "fundamentals_published_at": "Financial published", "source_label": "Data source"}),
                 use_container_width=True, hide_index=True)
    st.caption("CAGR uses annual revenue/profit from FY2021 to FY2026. All values are simulated; null or non-positive endpoints produce N/A.")
    with connection() as conn:
        baskets = list_baskets(conn, owner)
    st.markdown("#### Basket snapshot history")
    if not baskets:
        st.info("Create and refresh a basket to inspect its historical snapshots.")
        return
    by_id = {b["basket_id"]: b for b in baskets}
    selected = st.selectbox("Basket", list(by_id), format_func=lambda k: by_id[k]["name"], key="history_basket")
    with connection() as conn:
        snapshots = list_basket_snapshots(conn, owner, selected)
    by_snap = {s["snapshot_id"]: s for s in snapshots}
    snapshot_id = st.selectbox("Snapshot", list(by_snap),
        format_func=lambda k: f"{by_snap[k]['market_asof_date']} · {by_snap[k]['member_count']} stocks · {by_snap[k]['executed_at']}")
    with connection() as conn:
        rows = list_snapshot_stocks(conn, owner, selected, snapshot_id)
    st.caption("Basket membership at the selected saved run; this is not historical point-in-time backtesting.")
    df = table_for_rows(rows)
    if df.empty:
        st.info("This snapshot contains no qualifying stocks.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True, height=350)
        st.download_button("Export snapshot (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "basket_snapshot_demo.csv", "text/csv")
    if len(snapshots) >= 2:
        first, second = snapshots[0], snapshots[1]
        with connection() as conn:
            now_set = {r["ticker"] for r in list_snapshot_stocks(conn, owner, selected, first["snapshot_id"])}
            prev_set = {r["ticker"] for r in list_snapshot_stocks(conn, owner, selected, second["snapshot_id"])}
        st.markdown("**Latest vs previous snapshot**")
        k1, k2, k3 = st.columns(3)
        k1.metric("Added", len(now_set - prev_set))
        k2.metric("Removed", len(prev_set - now_set))
        k3.metric("Retained", len(now_set & prev_set))


def main() -> None:
    try:
        initialize_database()
    except Exception as exc:
        st.error("The demonstration dataset could not be initialized. Check the app logs and writable storage permissions.")
        st.stop()
    owner = init_session()
    with connection() as conn:
        versions = list_versions(conn)
        sectors = list_sectors(conn)

    st.sidebar.markdown("### STOCK SCREENING")
    st.sidebar.caption("JSW One Finance PRD · independent technology demonstration")
    st.sidebar.radio("Navigation", PAGE_NAMES, key="nav")
    st.sidebar.divider()
    st.sidebar.markdown("**Data status**")
    st.sidebar.caption(f"{len(sectors)} simulated sectors · 500 fictional companies")
    st.sidebar.caption(f"Latest illustrative market date: {versions[-1]['market_asof_date']}")
    st.sidebar.divider()
    with st.sidebar.expander("First visit? 2-minute walkthrough", expanded=False):
        st.markdown("""1. **Stock screener:** press **Run stock screen** with the default filters.
2. **Save results:** create a saved view and a basket below the results.
3. **My baskets:** refresh against the newer simulated dataset.
4. **History & data:** compare both stored basket snapshots.

**All stock data is fictional.**""")
    st.sidebar.divider()
    st.sidebar.markdown("**Demo workspace**")
    st.sidebar.code(owner[:8] + "…")
    st.sidebar.caption("The workspace token is in this page's URL. It is not authentication. Anyone with that URL may access its demo baskets. Do not use personal or customer data.")
    st.sidebar.caption("Local SQLite may reset on hosted app restarts.")
    st.sidebar.markdown("---")
    st.sidebar.caption("No stock recommendations · No AI · No trading")

    if st.session_state["nav"] == "Stock screener":
        screen_page(owner, versions, sectors)
    elif st.session_state["nav"] == "Saved views":
        saved_views_page(owner)
    elif st.session_state["nav"] == "My baskets":
        baskets_page(owner, versions)
    else:
        history_page(owner, versions)


if __name__ == "__main__":
    main()
