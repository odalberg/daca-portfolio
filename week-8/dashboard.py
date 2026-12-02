"""
dashboard.py
------------
Streamlit dashboard — Urbanstyle müügikäive asukohtade lõikes.

Run with:
    streamlit run dashboard.py

Requires data_fetcher.py in the same folder and a valid .env with
SUPABASE_URL and SUPABASE_KEY.
"""

import pandas as pd
import plotly.express as px
import streamlit as st
from datetime import date, timedelta

from data_fetcher import fetch_table_data
from transform import (
    add_store_location,
    calculate_kpis,
    calculate_weekly_aggregates,
    clean_data,
    merge_datasets,
)
import importlib
import visualize_export

# Streamlit Cloud keeps imported modules in memory between reruns. After a
# git pull it can rerun the new dashboard.py with the OLD visualize_export
# still loaded (-> "unexpected keyword argument"). Reload it every run.
importlib.reload(visualize_export)
from visualize_export import (
    chart_daily_by_location,
    chart_location_totals,
    create_weekly_chart,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
LOCATIONS = ["Tallinn", "Tartu", "Pärnu", "Online"]
TREND_WEEKS = 12  # nädalat trendi graafikul

# Force light theme in code (works even when the viewer's browser/OS is in
# dark mode and no .streamlit/config.toml is picked up by Streamlit Cloud).
for _k, _v in {
    "theme.base": "light",
    "theme.primaryColor": "#2CC5B7",
    "theme.backgroundColor": "#ffffff",
    "theme.secondaryBackgroundColor": "#f5f6f8",
    "theme.textColor": "#1d2433",
}.items():
    try:
        st._config.set_option(_k, _v)
    except Exception:
        pass

st.set_page_config(
    page_title="Urbanstyle müügikäive",
    page_icon="🛍️",
    layout="wide",
)

st.markdown(
    """
<style>
/* ── Force white everywhere ── */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stHeader"],
section.main,
.main {
    background-color: #ffffff !important;
}

/* ── Sidebar ── */
[data-testid="stSidebar"],
[data-testid="stSidebar"] > div:first-child {
    background-color: #f5f6f8 !important;
}
[data-testid="stSidebar"] * { color: #1d2433 !important; }

/* ── Main content area ── */
.block-container { max-width: 1400px; margin: auto; padding-top: 2rem; }

/* ── KPI metric cards: white card with shadow ── */
[data-testid="stMetric"] {
    background: #ffffff;
    border-radius: 10px;
    padding: 18px 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,.07);
}
[data-testid="stMetricLabel"] { color: #6b7280 !important; font-size: .9rem; }
[data-testid="stMetricValue"] { color: #1d2433 !important; font-weight: 600; }

/* ── Chart container: white card ── */
[data-testid="stPlotlyChart"] {
    background: #ffffff;
    border-radius: 10px;
    padding: 8px;
    box-shadow: 0 1px 4px rgba(0,0,0,.07);
    margin-bottom: 8px;
}

/* ── Sidebar open/close (<< / >>) and header icons visible on white ── */
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"],
[data-testid="collapsedControl"] button,
[data-testid="stHeader"] button,
[data-testid="stToolbar"] button {
    color: #1d2433 !important;
}
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stExpandSidebarButton"] svg,
[data-testid="collapsedControl"] svg,
[data-testid="stHeader"] svg,
[data-testid="stToolbar"] svg {
    color: #1d2433 !important;
    fill: #1d2433 !important;
}

/* ── Sidebar inputs: white boxes, every inner layer ── */
[data-testid="stSidebar"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-baseweb="input"] *,
[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] input {
    background-color: #ffffff !important;
    color: #1d2433 !important;
    -webkit-text-fill-color: #1d2433 !important;
}
[data-testid="stSidebar"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-baseweb="select"] > div {
    border: 1px solid #e5e7eb !important;
    border-radius: 10px !important;
}
[data-testid="stSidebar"] [data-baseweb="tag"],
span[data-baseweb="tag"] {
    background-color: #2CC5B7 !important;
}
[data-testid="stSidebar"] [data-baseweb="tag"] *,
span[data-baseweb="tag"] * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    background-color: transparent !important;
}

/* ── Inputs (date pickers, multiselect) ── */
[data-baseweb="input"], [data-baseweb="input"] > div,
[data-baseweb="select"] > div, [data-baseweb="base-input"],
.stDateInput input, .stMultiSelect input {
    background-color: #ffffff !important;
    color: #1d2433 !important;
    border-color: #e5e7eb !important;
}
[data-baseweb="tag"] { background-color: #2CC5B7 !important; }
[data-baseweb="tag"] * { color: #ffffff !important; }
[data-baseweb="popover"], [data-baseweb="popover"] * , [data-baseweb="calendar"], [data-baseweb="menu"] {
    background-color: #ffffff !important;
    color: #1d2433 !important;
}

/* ── Summary table (plain HTML) ── */
.summary-table { width: 100%; border-collapse: collapse; background: #ffffff;
    border-radius: 10px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,.07); font-size: .95rem; }
.summary-table th { background: #f5f6f8; color: #6b7280; font-weight: 600; text-align: left; padding: 10px 14px; }
.summary-table td { color: #1d2433; padding: 10px 14px; border-top: 1px solid #f0f1f3; }
.summary-table td.num, .summary-table th.num { text-align: right; }
.summary-table tr:hover td { background: #f9fafb; }

/* ── Captions ── */
[data-testid="stCaptionContainer"], .stCaption { color: #6b7280 !important; }

/* ── Subheaders and text ── */
h1, h2, h3, .stSubheader { color: #1d2433 !important; }
/* Newer Streamlit (1.5x+) no longer uses BaseWeb: target stable test-ids */
[data-testid="stSidebar"] [data-testid="stDateInputField"],
[data-testid="stSidebar"] [data-testid="stDateInputField"] *,
[data-testid="stSidebar"] [data-testid="stMultiSelect"] [role="group"],
[data-testid="stSidebar"] [data-testid="stMultiSelect"] input,
[data-testid="stSidebar"] [data-testid="stTextInput"] input,
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"] {
    background-color: #ffffff !important;
    color: #1d2433 !important;
    -webkit-text-fill-color: #1d2433 !important;
}
[data-testid="stSidebar"] [data-testid="stDateInputField"],
[data-testid="stSidebar"] [data-testid="stMultiSelect"] [role="group"] {
    border: 1px solid #e5e7eb !important;
    border-radius: 10px !important;
}
[data-testid="stMultiSelect"] [data-tag] {
    background-color: #2CC5B7 !important;
}
[data-testid="stMultiSelect"] [data-tag] *,
[data-testid="stMultiSelect"] [data-tag] svg {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    fill: #ffffff !important;
    background-color: transparent !important;
}
</style>
""",
    unsafe_allow_html=True,
)

st.title("🛍️ Urbanstyle müügikäive")
st.caption("Päevane käive asukohtade lõikes — andmed otse Supabase'ist")


# ---------------------------------------------------------------------------
# Helper: previous Mon–Sun week
# ---------------------------------------------------------------------------
def previous_week_range():
    today = date.today()
    this_monday = today - timedelta(days=today.weekday())
    prev_monday = this_monday - timedelta(days=7)
    prev_sunday = prev_monday + timedelta(days=6)
    return prev_monday, prev_sunday


# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filtrid")

# Default period: last week of 2023 (Mon 25.12 – Sun 31.12)
default_start = date(2023, 12, 25)
default_end = date(2023, 12, 31)

start_date = st.sidebar.date_input(
    "Alguskuupäev",
    value=default_start,
    help="Vaikimisi 2023 viimase nädala esmaspäev",
)
end_date = st.sidebar.date_input(
    "Lõppkuupäev",
    value=default_end,
    help="Vaikimisi 2023 viimase nädala pühapäev",
)

selected_locations = st.sidebar.multiselect(
    "Asukohad",
    options=LOCATIONS,
    default=LOCATIONS,
)

if start_date > end_date:
    st.sidebar.error("Alguskuupäev peab olema enne lõppkuupäeva.")
    st.stop()

if not selected_locations:
    st.sidebar.warning("Vali vähemalt üks asukoht.")
    st.stop()


# ---------------------------------------------------------------------------
# Data — cached so Supabase isn't re-queried on every widget interaction.
# Cache expires after 10 minutes.
# ---------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Laen andmeid Supabase'ist…")
def load_data(start: date, end: date):
    # +1 day so sales with a time on the end date are included
    raw_sales = fetch_table_data(
        "sales",
        start_date=start.isoformat(),
        end_date=(end + timedelta(days=1)).isoformat(),
    )
    sales = clean_data(raw_sales)
    if sales.empty:
        return pd.DataFrame()

    sales = sales[sales["sale_date"] < pd.Timestamp(end + timedelta(days=1))]
    customers = clean_data(fetch_table_data("customers"))

    df = add_store_location(merge_datasets(sales, customers), LOCATIONS)
    if not df.empty:
        df["day"] = df["sale_date"].dt.normalize()
    return df


df = load_data(start_date, end_date)


# ---------------------------------------------------------------------------
# Trend data — TREND_WEEKS of history for the weekly trend chart.
# Fetched separately so the main query stays fast.
# ---------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Laen trendi andmeid…")
def load_trend_data(start: date, end: date):
    trend_start = start - timedelta(weeks=TREND_WEEKS - 1)
    raw_sales = fetch_table_data(
        "sales",
        start_date=trend_start.isoformat(),
        end_date=(end + timedelta(days=1)).isoformat(),
    )
    sales = clean_data(raw_sales)
    if sales.empty:
        return pd.DataFrame()
    sales = sales[sales["sale_date"] < pd.Timestamp(end + timedelta(days=1))]
    customers = clean_data(fetch_table_data("customers"))
    df_trend = add_store_location(merge_datasets(sales, customers), LOCATIONS)
    if not df_trend.empty:
        df_trend["day"] = df_trend["sale_date"].dt.normalize()
    return df_trend


if df.empty:
    st.warning("Valitud perioodil andmed puuduvad.")
    st.stop()

# Apply location filter
df = df[df["store_location"].isin(selected_locations)]

if df.empty:
    st.warning("Valitud asukohti ei leitud andmetes.")
    st.stop()


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
daily = (
    df.groupby(["day", "store_location"])["total_price"]
    .sum()
    .reset_index(name="käive")
    .sort_values("day")
)

# One invoice = one order (same rule as transform.calculate_kpis)
summary = (
    df.groupby("store_location")
    .agg(tellimusi=("invoice_id", "nunique"), käive=("total_price", "sum"))
    .sort_values("käive", ascending=False)
)
summary["keskmine"] = summary["käive"] / summary["tellimusi"]
# Keep float summary for charts; round only for the display table later
summary_display = summary.round(0).astype(int)


# ---------------------------------------------------------------------------
# KPI strip (from transform.calculate_kpis)
# ---------------------------------------------------------------------------
kpis = calculate_kpis(df)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Kokku käive", f"{kpis['total_revenue']:,.0f} EUR")
k2.metric("Tellimusi", f"{kpis['total_orders']:,}")
k3.metric("Keskmine tellimus", f"{kpis['avg_order_value']:,.2f} EUR")
k4.metric("Unikaalseid kliente", f"{kpis['unique_customers']:,}")

st.divider()


# ---------------------------------------------------------------------------
# Charts 1 + 2 — daily line (left) and location bar (right), side by side
# ---------------------------------------------------------------------------
col_line, col_bar = st.columns([2, 1])
with col_line:
    st.plotly_chart(
        chart_daily_by_location(df, start_date), use_container_width=True, theme=None
    )
with col_bar:
    st.plotly_chart(
        chart_location_totals(summary), use_container_width=True, theme=None
    )

# ---------------------------------------------------------------------------
# Chart 3 — 12-week trend (matches HTML report)
# ---------------------------------------------------------------------------
trend_df = load_trend_data(start_date, end_date)
if not trend_df.empty:
    weekly = calculate_weekly_aggregates(trend_df).tail(TREND_WEEKS)
    # Sama periood eelmisel aastal: -52 nädalat (364 päeva), et nädalad
    # algaksid ikka esmaspäeval ja lõpeksid pühapäeval.
    ly_shift = timedelta(weeks=52)
    trend_ly = load_trend_data(start_date - ly_shift, end_date - ly_shift)
    weekly_prev = (
        calculate_weekly_aggregates(trend_ly).tail(TREND_WEEKS)
        if not trend_ly.empty
        else None
    )
    st.plotly_chart(
        create_weekly_chart(weekly, highlight_week=end_date, df_prev=weekly_prev),
        use_container_width=True,
        theme=None,
    )

# ---------------------------------------------------------------------------
# Summary table
# ---------------------------------------------------------------------------
st.subheader("Kokkuvõte asukohtade lõikes")
table_df = summary_display.rename(
    columns={
        "tellimusi": "Tellimusi",
        "käive": "Käive (EUR)",
        "keskmine": "Keskmine (EUR)",
    }
)
rows = "".join(
    f"<tr><td>{loc}</td>"
    + "".join(f'<td class="num">{v:,}'.replace(",", " ") + "</td>" for v in r)
    + "</tr>"
    for loc, r in zip(table_df.index, table_df.itertuples(index=False))
)
head = "<th>Asukoht</th>" + "".join(
    f'<th class="num">{c}</th>' for c in table_df.columns
)
st.markdown(
    f'<table class="summary-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>',
    unsafe_allow_html=True,
)
st.write("")

st.caption(f"Andmed uuendatud: {date.today():%d.%m.%Y} | Allikas: Supabase")
