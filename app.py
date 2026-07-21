"""
Socratic Integrity — Internal Dashboard (Streamlit)

Displays the pre-built HTML dashboard exactly as designed, gated behind a
password, with a month selector and an (admin) uploader for adding new months.

The dashboard UI itself is untouched: `dashboard_template.html` is the extracted
artifact markup + render JS, and each month's data lives in `data/<YYYY-MM>.json`.
At render time we inject the selected month's JSON into the template and show it
in an iframe via `st.components.v1.html`.
"""

from __future__ import annotations

import hmac
import json
import os
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

APP_DIR = Path(__file__).parent
DATA_DIR = APP_DIR / "data"
TEMPLATE_PATH = APP_DIR / "dashboard_template.html"
DATA_PLACEHOLDER = "__DASHBOARD_DATA__"
REQUIRED_KEYS = {"summary", "flagged_threads", "user_table"}

st.set_page_config(
    page_title="Socratic Integrity — Internal Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Make the embedded dashboard fill the whole browser window: hide Streamlit's
# top bar, strip the default page padding, and stretch the component iframe to
# the full viewport height. (The sidebar's own expand/collapse control is
# separate from the header, so hiding the header keeps the sidebar reachable.)
FULLSCREEN_CSS = """
<style>
  header[data-testid="stHeader"] { display: none !important; }
  [data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: 100% !important; }
  /* Clip the fixed-height component reservation; the iframe fills the window
     and scrolls its own content, so the outer page must not scroll.
     (element-qualified selector outranks Streamlit's own class rule) */
  section[data-testid="stMain"] { overflow: hidden !important; }
  [data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0 !important; }
  iframe.stIFrame { height: 100vh !important; width: 100% !important; }
</style>
"""


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
def _configured_password() -> str:
    """Read the app password from Streamlit secrets, falling back to an env var.

    On Streamlit Community Cloud set this under the app's *Secrets*:
        password = "..."
    Locally it lives in `.streamlit/secrets.toml` (git-ignored), or you can
    export DASHBOARD_PASSWORD instead.
    """
    try:
        if "password" in st.secrets:
            return str(st.secrets["password"])
    except Exception:
        pass
    return os.environ.get("DASHBOARD_PASSWORD", "")


def check_password() -> bool:
    """Return True once the user has entered the correct password."""
    if st.session_state.get("auth_ok"):
        return True

    correct = _configured_password()

    def _verify() -> None:
        entered = st.session_state.get("pw", "")
        # A blank configured password must never authenticate.
        if correct and hmac.compare_digest(str(entered), correct):
            st.session_state["auth_ok"] = True
        else:
            st.session_state["auth_ok"] = False
        st.session_state.pop("pw", None)  # never retain the raw password

    st.markdown("### 🛡️ Socratic Integrity — Internal Dashboard")
    st.caption("Authorized access only. Contains confidential student data.")

    if not correct:
        st.error(
            "No password is configured. Set `password` in `.streamlit/secrets.toml` "
            "(local) or in the app's Secrets (Streamlit Cloud), then reload."
        )
        return False

    st.text_input("Password", type="password", key="pw", on_change=_verify)
    if st.session_state.get("auth_ok") is False:
        st.error("Incorrect password.")
    return False


# --------------------------------------------------------------------------- #
# Data loading / rendering
# --------------------------------------------------------------------------- #
def list_months() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted((p.stem for p in DATA_DIR.glob("*.json")), reverse=True)


def pretty_month(month: str) -> str:
    try:
        return datetime.strptime(month, "%Y-%m").strftime("%B %Y")
    except ValueError:
        return month


@st.cache_data(show_spinner=False)
def load_template() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")


@st.cache_data(show_spinner=False)
def load_month_json(month: str, _mtime: float) -> str:
    """Raw JSON text for a month. `_mtime` busts the cache when the file changes."""
    return (DATA_DIR / f"{month}.json").read_text(encoding="utf-8")


def build_html(month: str) -> str:
    template = load_template()
    path = DATA_DIR / f"{month}.json"
    data = load_month_json(month, path.stat().st_mtime)
    # The JSON is injected inside a <script> tag; neutralise any "</script>"
    # or "</..." sequences so the HTML parser can't terminate the tag early.
    # `\/` is a valid JSON escape for `/`, so this keeps the data valid.
    safe_data = data.replace("</", "<\\/")
    body = template.replace(DATA_PLACEHOLDER, safe_data)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        # Let the dashboard use the full width instead of the original 1180px cap.
        "<style>html,body{margin:0;padding:0}.page{max-width:none !important}</style>"
        "</head><body>"
        f"{body}</body></html>"
    )


# --------------------------------------------------------------------------- #
# Admin: add a month
# --------------------------------------------------------------------------- #
def handle_upload(uploaded) -> None:
    try:
        raw = uploaded.getvalue().decode("utf-8")
        parsed = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        st.error(f"Not valid JSON: {exc}")
        return

    missing = REQUIRED_KEYS - set(parsed)
    if missing:
        st.error(f"Missing required top-level keys: {', '.join(sorted(missing))}")
        return

    month = (parsed.get("summary") or {}).get("month")
    if not month:
        st.error("`summary.month` is missing — cannot name the file.")
        return

    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / f"{month}.json").write_text(raw, encoding="utf-8")
    load_month_json.clear()
    st.session_state["selected_month"] = month
    st.success(f"Saved **{pretty_month(month)}**. It's now selectable above.")
    st.rerun()


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    months = list_months()

    with st.sidebar:
        st.markdown("#### Socratic Integrity")
        if months:
            default_idx = 0
            if st.session_state.get("selected_month") in months:
                default_idx = months.index(st.session_state["selected_month"])
            month = st.selectbox(
                "Month",
                months,
                index=default_idx,
                format_func=pretty_month,
                key="selected_month",
            )
        else:
            month = None
            st.info("No months loaded yet. Add one below.")

        with st.expander("➕ Add a month"):
            st.caption(
                "Upload a month export (`<YYYY-MM>.json`) with `summary`, "
                "`flagged_threads`, and `user_table`."
            )
            uploaded = st.file_uploader("Month JSON", type="json", key="uploader")
            if uploaded is not None:
                handle_upload(uploaded)
            st.caption(
                "⚠️ On Streamlit Cloud, uploads are temporary and reset on redeploy. "
                "Commit the file to `data/` to make it permanent."
            )

        st.divider()
        if st.button("Log out", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    if month is None:
        st.title("Socratic Integrity — Internal Dashboard")
        st.info("No data available. Use **➕ Add a month** in the sidebar to upload a month export.")
        return

    st.markdown(FULLSCREEN_CSS, unsafe_allow_html=True)
    # `height` is a fallback; FULLSCREEN_CSS stretches the iframe to fill the window.
    components.html(build_html(month), height=1000, scrolling=True)


if __name__ == "__main__":
    if check_password():
        main()
    else:
        st.stop()
