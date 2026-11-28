# Stock Screening & Basket Management — Functional Technology Prototype

A deployable Streamlit + SQLite demonstration aligned to the **BSE 500 Stock Screening & Basket Management** product requirements document prepared for JSW One Finance.

> **IMPORTANT — NOT REAL MARKET DATA:** The application uses **500 entirely fictional securities** and synthetic financial data for two illustrative market dates (26 and 27 November 2026). It is a BSE 500-*sized* universe to demonstrate the business workflow. It is **not** the official BSE 500 constituent list, an actual T−1 exchange feed, a live investment tool, or a recommendation engine. No AI is used. This project is an independent interview prototype and is not an official JSW One Finance product.

## What the prototype actually does

- Screens a 500-security dataset using real SQL queries, not hard-coded lists.
- Uses familiar financial criteria: ROCE, ROE, P/E, market capitalization, debt/equity, dividend yield, revenue CAGR (3/4/5Y) and profit CAGR (3/4/5Y).
- Supports `>`, `>=`, `<`, `<=`, `=`, `between` and global AND/OR combinations (plus optional sector restrictions).
- Validates filter fields and binds numerical values as SQL parameters.
- Creates multiple **saved views** (reusable criteria), independently of **baskets** (criteria plus a stock-list snapshot).
- Refreshes a basket against the newer dataset while retaining the earlier snapshot, showing **added / removed / retained** stocks.
- Keeps the earlier basket version available even after a later refresh; a repeated refresh for the same data version does not create a duplicate snapshot.
- Records the market-data version and simulates a distinct financial reporting date.
- Downloads current screening results and prior basket snapshots as CSV.

## Repository contents

```text
JSW_One_BSE500_Prototype/
├── streamlit_app.py          # Entire web interface
├── screening.py              # Input validation and parameterized SQL compiler
├── database.py               # Tables, saved views, baskets, refresh, history
├── seed_data.py              # Reproducible synthetic financial observations
├── sample_data/
│   ├── demo_stock_master.csv        # 500 fictional security identifiers
│   ├── demo_metric_snapshots.csv    # 2 x 500 versioned observations
│   └── demo_annual_financials.csv   # 6 x 2 x 500 annual values for CAGR
├── tests/test_engine.py      # Database and screening automated tests
├── .streamlit/config.toml    # Navy/red presentation theme
├── requirements.txt          # App dependencies
├── requirements-dev.txt      # Test dependencies
├── .gitignore
└── README.md
```

`runtime/bse500_demo.sqlite` is created automatically on first execution. It is excluded from Git because hosted SQLite is **temporary**, not production storage. A separately downloadable reference SQLite file can be inspected outside the app.

## Step 1 — Prerequisites

You need:

1. Python 3.11 or 3.12 installed ([python.org](https://www.python.org/downloads/)).
2. A code editor, preferably VS Code (optional).
3. A GitHub account (for publishing code).
4. A Streamlit Community Cloud account ([share.streamlit.io](https://share.streamlit.io/), sign in using GitHub).

No trading account, BSE data key, AI subscription, or paid database is required for this **fictional-data demonstration**.

## Step 2 — Download, unzip and open the project

Unzip the supplied archive. Open a terminal in the extracted **`JSW_One_BSE500_Prototype`** directory, the folder containing `streamlit_app.py`.

In VS Code: `File > Open Folder` → select the extracted folder → `Terminal > New Terminal`.

**Windows (PowerShell)**

```powershell
cd "C:\path\to\JSW_One_BSE500_Prototype"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

If PowerShell restricts activation, you can avoid changing the execution policy and use `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` and `.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py` instead.

**macOS / Linux**

```bash
cd ~/Downloads/JSW_One_BSE500_Prototype
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

If the virtual environment is active, the terminal often shows `(.venv)`.

## Step 3 — Confirm the logic passes automated tests

```bash
python -m pytest -q tests
```

Expected: all tests pass. These cover the dataset size, SQL injection prevention, AND/OR, between, missing values, CAGR, saved views, versioned basket refresh, duplicate protection and token-level workspace separation.

**Important:** Token-level separation is **not authenticated customer access**. It is appropriate only for fictional demo data.

## Step 4 — Run the app locally

```bash
python -m streamlit run streamlit_app.py
```

Streamlit will print an address, typically `http://localhost:8501`. Open it in a browser. If the browser does not open automatically, copy the local address into the browser.

On first run, `database.py` automatically creates SQLite tables, inserts 500 fictional companies and two versions of the metrics. This is deterministic: all developers get the same demo records.

### Guided 3-minute recruiter demo

**Part A — Run a screen**

1. Stay on **Stock screener**.
2. Use the *earlier illustrative market snapshot* (`DEMO-2026-11-26`).
3. Leave the three default filters checked: **ROCE ≥ 15%**, **P/E ≤ 35**, **5-year revenue CAGR ≥ 8%**.
4. Click **Run stock screen**.
5. Observe the count, market-as-of date, qualifying-stock table and query details.
6. Open **Inspect the parameterized SQL query** to show the actual SQL logic.

**Part B — Save view and create basket**

7. Save the criteria as `Quality Growth Screen`.
8. Create `Quality Growth Basket` from those results.
9. In **Saved views**, reopen the view and explain that the view stores *criteria*, not a stock list.

**Part C — Refresh the basket**

10. Open **My baskets** and select `Quality Growth Basket`.
11. Click **Refresh this basket**. It runs the stored criteria against the newer simulated snapshot (`DEMO-2026-11-27`).
12. Show the new, retained and removed securities and the updated market-as-of date.
13. Click refresh again: no duplicate snapshot is created for the same version.
14. Go to **History & data** and open the older version to prove the initial stock list was preserved.

**Optional:** Run the same screen with `OR`, apply a custom `between` rule, or use an aggressive P/E threshold to show the zero-results state.

## Step 5 — Put the project on GitHub

**Method A: GitHub website (no Git commands)**

1. Sign in to [github.com](https://github.com/).
2. Choose **New repository**. Suggested name: `bse500-stock-screening-prototype`.
3. Choose *Public* if you intend to deploy through the simplest free workflow. **Do not upload the internal PRD, customer data, confidential source files, API keys or a licensed market feed to a public repository.**
4. Create an empty repository.
5. Choose **Add file → Upload files** and upload the extracted project contents **at the repository root**. Make sure `streamlit_app.py` and `requirements.txt` are at the top level, not nested within another folder. Upload `.streamlit/config.toml` if your upload tool includes hidden files; the app works without it.
6. Commit the files.

**Method B: Git command line (recommended if Git is installed)**

Create an empty repository on GitHub, then in the extracted project directory run:

```bash
git init
git add .
git commit -m "Initial Streamlit stock screener prototype"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/bse500-stock-screening-prototype.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub username. GitHub may request browser authentication.

**Check before continuing:** Open the GitHub repository and verify that `streamlit_app.py`, `database.py`, `screening.py`, `seed_data.py`, `requirements.txt`, `sample_data/`, and `.streamlit/config.toml` are present.

## Step 6 — Deploy it to Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in using GitHub.
2. Select **Create app** → **I have an app** (the wording may vary).
3. Pick the repository `YOUR_USERNAME/bse500-stock-screening-prototype`.
4. Select the `main` branch.
5. Set **Main file path** to `streamlit_app.py`.
6. Choose a subdomain if available. Example only: `bse500-screening-demo.streamlit.app` (the name must be available).
7. Deploy the app.
8. Open the generated real URL and run the end-to-end workflow **as a new browser session**.

Official deployment instructions: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy

**Do not send a made-up URL.** Copy the final working URL displayed by Streamlit after the deployment succeeds.

## Step 7 — Test the public link before sending it

Use a private/incognito browser window. Verify these checks:

- [ ] The landing page opens without a traceback or broken imports.
- [ ] The **demonstration data** warning is visible.
- [ ] The default rules return a nonempty results list.
- [ ] View creation works.
- [ ] Basket creation works.
- [ ] Basket refresh shows a valid comparison.
- [ ] Earlier basket history can still be inspected.
- [ ] Changing financial thresholds affects the results.
- [ ] No API keys, confidential documents or real customer data are visible.

Check the app's logs in the Streamlit dashboard if deployment fails.

## Step 8 — Recruiter submission package

Send three items, if available:

1. The approved **Product Requirements Document** (PDF) from Phase 1.
2. The **actual functioning Streamlit URL** from Phase 2.
3. Your **GitHub repository URL** as optional technical backup.

Recommended disclosure near the link:

> The prototype demonstrates rule-based stock screening, saved views, basket creation, dataset refresh and historical basket snapshots using a controlled 500-security illustrative dataset. Production integration would require an approved BSE 500 constituent and financial-data source, persistent hosted storage and authenticated user access.

A short video or a few annotated screenshots can be an additional backup, but they do not substitute for a working application.

## Understanding the actual SQL filtering logic

All user-selectable metric names and operators are checked against approved lists in `screening.py`. Values enter SQLite through `?` parameters, not string concatenation.

The default screen is logically equivalent to:

```sql
SELECT s.ticker, s.company_name, s.sector,
       d.roce_pct, d.pe_ratio, d.revenue_cagr_5y_pct
FROM stock_master s
JOIN metric_snapshots d ON d.stock_id = s.stock_id
WHERE d.dataset_version = 'DEMO-2026-11-26'
  AND d.roce_pct >= 15
  AND d.pe_ratio <= 35
  AND d.revenue_cagr_5y_pct >= 8;
```

The code does **not** execute this literal user-controlled string. It constructs an allow-listed SQL structure and passes data values separately. The `between` operator becomes `BETWEEN ? AND ?`; `OR` groups metric conditions in parentheses. A sector selection remains an `AND` eligibility restriction.

Missing (`NULL`) values never satisfy a mandatory numeric comparison; missing growth is not misrepresented as zero.

## CAGR calculations and data dates

For a valid positive beginning and ending financial value:

```text
CAGR (%) = ((Ending / Beginning) ^ (1 / number_of_years) - 1) × 100
```

`seed_data.py` generates synthetic annual financial values for FY2021–FY2026 and computes 3Y, 4Y and 5Y growth rates. For example, the five-year horizon uses FY2021 as the start and FY2026 as the end. Invalid/non-positive or missing endpoints produce `NULL`.

**Market T−1 is not the same as financial report date.** Two simulated trading snapshots use 26 and 27 November 2026, while the demo financial period ends on 31 March 2026. In production, the correct publication date and the company's reporting period must be stored for each observation.

## How the SQLite data model fits the PRD

| Table | Responsibility |
|---|---|
| `stock_master` | Fictional ticker, name, industry sector |
| `dataset_versions` | Market date and reporting metadata |
| `metric_snapshots` | Time-versioned financial and valuation metrics |
| `annual_financials` | Six-year revenue and profit inputs for CAGR |
| `saved_views` | User-workspace-owned screening conditions |
| `screen_runs` | Dataset version and number of matches per run |
| `baskets` | Frozen copy of a basket's rules |
| `basket_snapshots` | One basket result per version |
| `basket_members` | Stocks inside each immutable snapshot |

Each refresh uses the **basket's frozen rules**, not edits made later to its linked saved view. Refresh is transactional: a failed write must not replace the last successful snapshot.

## What this prototype does NOT claim to do

| Missing capability | Why it matters before production |
|---|---|
| Actual BSE 500 constituents | Needs licensed/approved index membership and effective-date tracking |
| Real T−1 and fundamental feeds | Needs ingestion, data quality checks, and authorized data rights |
| Real user authentication | URL workspace tokens can be shared or guessed; they are not customer security |
| Durable hosted user data | Community Cloud local SQLite may be erased on restart or redeploy |
| Full historical point-in-time replay | Requires historical index membership and *publication-time* fundamentals |
| 5,00,000-user scalability | Needs load testing, managed storage, caching, job queues and operations |
| Investment advice or orders | Outside the current PRD scope; no AI recommendations |

The `5,00,000 users` scenario belongs in the production architecture assessment. **Do not describe this Streamlit/SQLite demo as tested at that scale.**

## Typical problems and how to fix them

| Symptom | Likely cause | Correct action |
|---|---|---|
| `No module named streamlit` | Dependencies not installed in active environment | Activate virtual environment and run `python -m pip install -r requirements.txt` |
| `streamlit: command not found` | Script not in PATH | Run `python -m streamlit run streamlit_app.py` |
| Module import fails on cloud | Wrong repository file layout | Put `streamlit_app.py`, `database.py`, `screening.py`, `seed_data.py` at repo root |
| Screen returns 0 results | Filters too strict or a missing metric | Relax conditions and test AND vs OR |
| Basket does not change on refresh | Basket already uses latest version, or no metrics crossed a threshold | Start from the earlier demo snapshot and refresh against the newer version |
| Basket data disappears after redeployment | Cloud filesystem is ephemeral | This is expected; for durable storage migrate to managed PostgreSQL |
| `database is locked` | Concurrent SQLite writes | Retry in low-traffic demo; use PostgreSQL and pooling for a multiuser release |
| App sleeps or restarts | Free hosted-app resource lifecycle | Open and test before sending; use suitable paid hosting if guaranteed availability is needed |
| Reviewer cannot see your baskets | Their browser has a different workspace token | Ask them to run their own demo, or intentionally share a demo workspace URL (never real data) |
| GitHub pushes fail | Repo remote/auth/branch issue | Verify remote URL, authenticate to GitHub and confirm branch is `main` |

## What NOT to do

- **Do not** present fictional metrics as actual BSE 500 company fundamentals.
- **Do not** scrape a financial website and redistribute its data without checking source terms and rights.
- **Do not** commit real credentials, customer data, internal documents, proprietary datasets or `.streamlit/secrets.toml` to GitHub.
- **Do not** replace bound query parameters with direct user-input SQL strings.
- **Do not** claim demo workspace tokens provide authenticated private customer portfolios.
- **Do not** use local SQLite as durable production storage for many concurrent users.
- **Do not** claim 3/4/5-year CAGR screening equals accurate historical backtesting.
- **Do not** promise the recruiter a live URL until you've opened and tested the deployed URL yourself.

## Reference links

- Streamlit Community Cloud deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- Streamlit app dependencies: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies
- Streamlit local-file persistence caveat: https://docs.streamlit.io/develop/concepts/connections/connecting-to-data
- Official BSE Indices site for the applicable index and methodology: https://www.bseindices.com/

---

**Status of this archive:** The SQL/database engine has automated tests. The live Streamlit interface must be run and visually checked in your environment before it is described as deployed or end-to-end tested.
