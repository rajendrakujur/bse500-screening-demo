# Publish the stock-screening demo as a public website

**Goal:** Send the interviewer a single `https://…streamlit.app` link. They can use the Stock Screener, Saved Views, My Baskets and History pages in their browser without installing anything or signing in.

This is an independent technology demonstration using 500 **fictional** companies. It is not a BSE 500 market feed or an official JSW One Finance application.

## Option A — Browser-only deployment (no local setup required)

### 1. Create the GitHub repository

1. Sign in to https://github.com.
2. Select **+** → **New repository**.
3. Name it `bse500-screening-demo`.
4. Choose **Public** for the simplest sharing setup. Upload only the non-confidential demo code.
5. Select **Create repository**.

### 2. Upload the project files

1. Download and unzip `JSW_One_BSE500_Cloud_Ready.zip`.
2. Open the extracted folder. It contains `streamlit_app.py`, `database.py`, `screening.py`, `seed_data.py`, `requirements.txt`, a `sample_data` folder, and documentation.
3. In the new GitHub repository choose **uploading an existing file** or **Add file → Upload files**.
4. Drag and drop the **contents of the extracted folder**, not the containing folder itself. If your browser does not upload folders, use **GitHub Desktop** or a Git client. You can also upload files separately and create `sample_data/` if desired; the app generates its data in Python and does not depend on the CSV files being present.
5. Click **Commit changes**.
6. Verify that **`streamlit_app.py` and `requirements.txt` are directly visible in the repository root**. Do not upload any local `.sqlite`, `.env`, `.venv`, or `.streamlit/secrets.toml` files.

### 3. Deploy Streamlit Community Cloud

1. Open https://share.streamlit.io/ and sign in using your GitHub account.
2. Select **Create app** → **Yup, I have an app** (wording may vary).
3. Choose your GitHub repository `bse500-screening-demo` and the `main` branch.
4. Choose main file `streamlit_app.py`.
5. Set a custom subdomain if one is available, e.g. `bse500-screening-review` (example only; actual URL assigned by Streamlit).
6. Click **Deploy**.
7. Use the actual `https://…streamlit.app` URL shown by Streamlit. Do not invent one.

### 4. Make it accessible without reviewer sign-in

1. Go to your deployed application's **Settings → Sharing** (or its **Share** button).
2. Make sure it is set to **public** / **anyone can view**.
3. Open your actual app URL in a **private/incognito browser window**. You should NOT have to log in. If you see a login screen, check the sharing settings.
4. Copy the URL **without the `?workspace=…` query string** so each visitor gets their own demonstration workspace.

### 5. Test the full interviewer journey

1. On **Stock screener**, select the earlier 26 Nov 2026 synthetic snapshot, with default filters ROCE ≥ 15%, P/E ≤ 35, 5Y revenue CAGR ≥ 8%; press **Run stock screen** (94 fictional securities in the tested demo dataset).
2. Click **Save criteria as view**, with the name `Quality Growth Screen`.
3. Click **Create basket from results**, name it `Quality Growth Basket`.
4. Open **Saved views**, ensure the view exists; open **My baskets** and select the basket.
5. Click **Refresh this basket**. It re-runs the same rules on the newer 27 Nov 2026 synthetic dataset (91 securities: 4 added, 7 removed, 87 retained).
6. Go to **History & data** and view both basket snapshots.
7. Open the app link from a second browser or phone: it should load a *separate* demo workspace automatically.

### 6. Send one link to the recruiter

Example text (replace with the REAL URL after successful deployment):

> Alongside the product requirements document, I developed a small interactive stock-screening prototype. It demonstrates rule-based filtering over a 500-company synthetic dataset, saved screening views, basket creation, refresh comparisons and historical basket snapshots. The application uses demonstration data rather than licensed BSE market data. You can explore it directly here: [ACTUAL DEPLOYED URL]

## Option B — If you prefer to verify locally first

Install Python 3.11 or 3.12. In the project folder:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
python -m streamlit run streamlit_app.py
```

The cloud service also installs its dependencies using the project `requirements.txt` file.

## Troubleshooting

- **"ModuleNotFoundError"**: Verify that `requirements.txt` is at the repository root and not inside a nested folder. Review your Streamlit Cloud app logs.
- **App cannot find `streamlit_app.py`**: Set the main file path to `streamlit_app.py`, or move project files from a nested folder into the repository root.
- **App is private / requests sign-in**: Change Sharing to public and retest in incognito.
- **App sleeps after inactivity**: It may take time to wake; open and test the actual URL shortly before you send it or before the interview.
- **Saved baskets vanish after restart**: Streamlit Community Cloud does not guarantee persistence for local SQLite storage. The app can initialize again and still demonstrate all operations, but long-term persistence requires an external managed database (e.g. PostgreSQL). Do **not** promise permanent basket retention in this hosted demo.
- **Reviewer sees a different basket from yours**: The app deliberately creates separate anonymous workspaces. Send a clean URL without the `workspace` query string for an independent review session; sharing a URL with `workspace` exposes that demo workspace to anyone with the token.
- **No real BSE tickers**: The records are intentionally fictional; this is a demonstration of software behavior, not a live investment product.

## Operational limitations (must not be represented as production capabilities)

- Synthetic stock universe, not actual BSE 500 constituents.
- Two illustrative market snapshots, not automatic T−1 market data ingestion.
- Browser workspace token is not real customer authentication.
- Local SQLite database is temporary on Community Cloud.
- Free hosting is not an SLA-backed environment; no claim of scaling to 500,000 concurrent customers.

**Official references:**
- Deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- Sharing: https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app
- Local storage limitations: https://docs.streamlit.io/develop/concepts/connections/connecting-to-data
