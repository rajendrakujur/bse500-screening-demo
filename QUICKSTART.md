# Quick start: local → web → recruiter

1. Extract project ZIP. Ensure `streamlit_app.py` is in the folder you open.
2. Create a Python environment and install dependencies:
   ```bash
   python -m venv .venv
   # macOS/Linux: source .venv/bin/activate
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements-dev.txt
   ```
3. Run tests: `python -m pytest -q tests`.
4. Launch: `python -m streamlit run streamlit_app.py`.
5. In Stock screener, select `DEMO-2026-11-26`, click **Run stock screen**, save a view and create a basket.
6. Open **My baskets**, refresh to `DEMO-2026-11-27`, inspect added/removed/retained stocks.
7. Open **History & data**, inspect the initial and updated basket snapshots.
8. Commit app files to a **public GitHub repo only if there are no confidential files**. Do not commit `runtime/` or secrets.
9. At [share.streamlit.io](https://share.streamlit.io/) select your repo, `main` branch and `streamlit_app.py`, then deploy.
10. Open the *actual generated URL* in incognito, repeat the walkthrough, and only then send the URL plus Phase 1 PRD to the recruiter.

> All 500 securities and their metrics are synthetic, not official BSE 500 constituents or live market data. Hosted local SQLite is not guaranteed to persist. This is a technology proof of concept, not a production or investment tool.

See `README.md` for full Windows/macOS commands, explanations, troubleshooting, risk statements and a submission checklist.
