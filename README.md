# Socratic Integrity — Internal Dashboard

Password-protected Streamlit wrapper around the "Socratic Integrity" audit
dashboard. Shows, per month, every flagged Omang conversation with the full
evidence trail — the **exact** UI from the original design, plus a month
selector and an admin uploader for adding new months.

> ⚠️ **Confidential.** Contains real student names and schools. Keep the
> password private and use a **private** repository if you deploy from GitHub.

## Layout

```
app.py                    # Streamlit entrypoint (auth + month picker + embed)
dashboard_template.html   # Extracted dashboard markup + render JS (data placeholder)
data/
  2026-06.json            # One file per month: {summary, flagged_threads, user_table}
requirements.txt
.streamlit/
  config.toml             # Theme + server config (committed)
  secrets.toml            # Password (git-ignored — never committed)
```

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (PowerShell: .venv\Scripts\Activate.ps1)
pip install -r requirements.txt
streamlit run app.py
```

Then open http://localhost:8501 and enter the password from
`.streamlit/secrets.toml` (default `omang-change-me` — **change it**).

Alternatively, set the password via env var instead of the secrets file:

```bash
set DASHBOARD_PASSWORD=your-password   # Windows
streamlit run app.py
```

## Adding a month

Each month is a JSON file in `data/` named `<YYYY-MM>.json` containing the three
top-level keys `summary`, `flagged_threads`, and `user_table` (same shape as
`data/2026-06.json`).

- **Quick / temporary:** sidebar → **➕ Add a month** → upload the JSON.
  (On Streamlit Cloud this is wiped on redeploy — it's for previewing.)
- **Permanent:** drop the file into `data/` and commit it.

The full per-month generation pipeline will be wired up later.

## Deploy to Streamlit Community Cloud

1. Push this folder to a **private** GitHub repo (`.streamlit/secrets.toml` is
   already git-ignored, so the password is not committed).
2. Go to https://share.streamlit.io → **New app** → pick the repo, branch, and
   `app.py`.
3. In **Advanced settings → Secrets**, add:
   ```toml
   password = "your-strong-password"
   ```
4. Deploy. The app URL is public but gated by the password.

Note: the committed `data/*.json` files ship with the repo, so keep it private.
