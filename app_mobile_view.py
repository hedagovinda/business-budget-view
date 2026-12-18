import json
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="SMKT & VHPL 100-Day View", layout="wide")
st.markdown(
    "<meta name='apple-mobile-web-app-capable' content='yes'>"
    "<meta name='apple-mobile-web-app-title' content='100D Budget'>",
    unsafe_allow_html=True,
)

SNAPSHOT_PATH = Path(__file__).parent / "exports" / "snapshot.json"


def fmt_inr(val: float) -> str:
    sign = "-" if val < 0 else ""
    s = f"{abs(round(val))}"
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        s = ",".join(groups) + "," + last3
    return f"{sign}₹{s}"


# Optional PIN gate (set VIEWER_PIN in Streamlit Secrets on cloud; defaults to open locally)
expected_pin = str(st.secrets.get("VIEWER_PIN", ""))
if expected_pin:
    entered = st.text_input("Enter viewer PIN", type="password")
    if entered != expected_pin:
        st.stop()

if not SNAPSHOT_PATH.exists():
    st.warning("Snapshot not found yet. Click 'Publish Read-Only Snapshot for iPhones' on Desktop first.")
    st.stop()

data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))

st.title("100-Day Cashflow (Read-Only)")
st.caption(
    f"As-of: {data.get('as_of_date')}  |  Horizon End: {data.get('horizon_end_date')}  |  "
    f"Viewers: {', '.join(data.get('viewers', []))}"
)


def render_readonly_entity(entity: str, title: str):
    st.subheader(title)
    ob_rows = data.get("opening_balances", {}).get(entity, [])
    ob_df = pd.DataFrame(ob_rows)
    total_open = float(ob_df["balance_inr"].fillna(0).sum()) if not ob_df.empty else 0.0

    st.metric("Total Available Balance", fmt_inr(total_open))
    if not ob_df.empty:
        ob_show = ob_df.rename(columns={"account_name": "Account", "balance_inr": "Balance (₹)"})
        ob_show["Balance (₹)"] = ob_show["Balance (₹)"].map(fmt_inr)
        st.dataframe(ob_show, hide_index=True, use_container_width=True)

    ledger_rows = data.get("ledger", {}).get(entity, [])
    if not ledger_rows:
        st.caption("No entries in this 100-day window.")
        return

    df = pd.DataFrame(ledger_rows)
    running = total_open
    cumm = []
    for _, r in df.iterrows():
        running = running + float(r.get("to_receive", 0) or 0) - float(r.get("to_pay", 0) or 0)
        cumm.append(running)
    df["Cumm. Balance"] = cumm

    min_bal = min(cumm)
    if min_bal < 0:
        st.error(f"Peak Shortfall: {fmt_inr(min_bal)}")
    else:
        st.info(f"Lowest Balance: {fmt_inr(min_bal)}")

    show = df.rename(
        columns={
            "entry_date": "Date",
            "particulars": "Particulars",
            "to_pay": "Paid",
            "to_receive": "Received",
        }
    )[["Date", "Particulars", "Paid", "Received", "Cumm. Balance"]]
    for col in ("Paid", "Received", "Cumm. Balance"):
        show[col] = show[col].map(lambda x: fmt_inr(x) if x else "")
    st.dataframe(show, hide_index=True, use_container_width=True, height=420)


col_l, col_r = st.columns(2, gap="large")
with col_l:
    render_readonly_entity("SMKT", "SRREERAM MARKETING (SMKT)")
with col_r:
    render_readonly_entity("VHPL", "VIRANCHI HOSIERY PVT LTD (VHPL)")
