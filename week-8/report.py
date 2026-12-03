"""
report.py
---------
Staatiline nädalaraport (eelmine E–P) Vercelisse.

Voog:  data_fetcher (Supabase)  ->  transform (puhastus + KPI-d)  ->  charts  ->  HTML + CSV

Tulemus kaustas output/:
  - html/weekly_report_YYYY-MM-DD.html   (kuupäev = nädala esmaspäev)
  - index.html                           (lingid kõikidele raportitele, uusim üleval)
  - csv/sales_raw_YYYY-MM-DD_<ajatempel>.csv  (raporti nädala toorandmed, gitignore'd)

Käivitamine käib pipeline.py kaudu (extract -> transform -> visualize -> export):
  extract_report_data, transform_report_data, create_report_figures,
  export_results, export_report
"""

import glob
import logging
import os
import re
from datetime import date, datetime, timedelta

import pandas as pd

from charts import (
    LOCATIONS,
    chart_daily_by_location,
    chart_location_totals,
    create_weekly_chart,
)
from data_fetcher import fetch_table_data, latest_sale_date
from transform import (
    add_store_location,
    calculate_kpis,
    calculate_weekly_aggregates,
    clean_data,
    merge_datasets,
)

logger = logging.getLogger(__name__)  # seadistus (basicConfig) on pipeline.py-s

# ---------------------------------------------------------------------------
# Seaded
# ---------------------------------------------------------------------------
# output/ alati skripti kõrval, sõltumata sellest, kust skripti käivitatakse
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "output")
TREND_WEEKS = 12  # mitu nädalat trendigraafikul (koos raporti nädalaga)
LAST_YEAR_SHIFT = timedelta(weeks=52)  # võrdlus: sama periood eelmisel aastal
REPORT_PREFIX = "weekly_report_"
HTML_SUBDIR = "html"  # output/html/ – nädalaraportid (index.html jääb output/ juurde)
CSV_SUBDIR = "csv"  # output/csv/  – toorandmed (gitignore'd)


# ---------------------------------------------------------------------------
# Abifunktsioonid
# ---------------------------------------------------------------------------
def week_bounds(day):
    """Tagastab (esmaspäev, pühapäev) nädalale, kuhu `day` kuulub."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def previous_week(ref):
    """Tagastab (esmaspäev, pühapäev) nädalale enne `ref` nädalat."""
    return week_bounds(ref - timedelta(days=7))


def fmt_eur(value, decimals=2):
    """12345.6 -> '12 345,60 €' (Eesti vorming)."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",") + " €"


def fmt_int(value):
    return f"{int(value):,}".replace(",", " ")


def fetch_sales(start, end):
    """Pärib müügid [start, end] + 1 päev, et ka pühapäeva kellaajaga read tuleksid kaasa."""
    return fetch_table_data(
        "sales",
        start_date=start.isoformat(),
        end_date=(end + timedelta(days=1)).isoformat(),
    )


# ---------------------------------------------------------------------------
# 1. Andmed
# ---------------------------------------------------------------------------
def extract_report_data(week=None, latest=False):
    """EXTRACT: pärib Supabasest raporti nädala + trendiperioodi müügid ja kliendid.

    Raporti nädal:
      - week antud  -> nädal, kuhu see päev kuulub
      - latest=True -> viimane täisnädal, mis andmetes olemas on (nt testandmetele)
      - muidu       -> eelmine E–P nädal

    Tühja nädala korral EI võeta enam vaikimisi mõnda teist nädalat:
    plaanitud käivitus peab raporteerima just eelmist nädalat.

    Tagastab (raw_sales, raw_customers, week_start, week_end).
    raw_sales on tühi, kui perioodil andmeid pole.
    """
    if latest:
        last_day = latest_sale_date()
        if last_day is None:
            logger.warning("[REPORT] Müügitabel on tühi")
            today = date.today()
            return pd.DataFrame(), pd.DataFrame(), *previous_week(today)
        # Tulevikukuupäevad (vigased read) ei tohi raportinädalat ette nihutada
        last_day = min(last_day, date.today())
        week_start, week_end = previous_week(last_day + timedelta(days=1))
        logger.info(f"[REPORT] Viimane täisnädal andmetes: {week_start} – {week_end}")
    elif week:
        week_start, week_end = week_bounds(week)
    else:
        week_start, week_end = previous_week(date.today())

    trend_start = week_start - timedelta(weeks=TREND_WEEKS - 1)
    raw_sales = fetch_sales(trend_start, week_end)
    if raw_sales.empty:
        return raw_sales, pd.DataFrame(), week_start, week_end
    return raw_sales, fetch_table_data("customers"), week_start, week_end


def extract_last_year_data(week_start, week_end):
    """EXTRACT: sama trendiperiood aasta varem (-52 nädalat, et nädalad algaksid
    ikka esmaspäeval). Tühi DataFrame, kui eelmise aasta andmeid pole.
    """
    ly_start = week_start - LAST_YEAR_SHIFT
    ly_end = week_end - LAST_YEAR_SHIFT
    trend_start = ly_start - timedelta(weeks=TREND_WEEKS - 1)
    return fetch_sales(trend_start, ly_end), ly_start, ly_end


def transform_report_data(
    raw_sales, raw_customers, week_start, week_end, invoice_index=None
):
    """TRANSFORM: puhastab, liidab kliendid, lisab store_location ja lõikab perioodi.

    Tagastab df-i (trendiperiood kuni raporti nädala lõpuni) või tühja df-i.
    """
    sales = clean_data(raw_sales, invoice_index)
    if sales.empty:
        return pd.DataFrame()
    customers = clean_data(raw_customers)

    # Täpne periood (fetch võtab lõppu +1 päeva)
    trend_start = week_start - timedelta(weeks=TREND_WEEKS - 1)
    in_period = (sales["sale_date"] >= pd.Timestamp(trend_start)) & (
        sales["sale_date"] < pd.Timestamp(week_end + timedelta(days=1))
    )
    return add_store_location(merge_datasets(sales[in_period], customers), LOCATIONS)


def select_week_raw(raw_sales, week_start, week_end):
    """Raporti nädala (E 00:00 – P 23:59) toorread Supabasest, puhastamata.

    Veerud ja väärtused jäävad täpselt nii, nagu need tabelis on; ainult
    sorteeritakse kuupäeva järgi. Vigase kuupäevaga read jäävad välja,
    sest neid ei saa nädalasse paigutada.
    """
    ts = pd.to_datetime(raw_sales["sale_date"], errors="coerce")
    in_week = (ts >= pd.Timestamp(week_start)) & (
        ts < pd.Timestamp(week_end + timedelta(days=1))
    )
    return (
        raw_sales[in_week]
        .assign(_ts=ts[in_week])
        .sort_values("_ts", kind="stable")
        .drop(columns="_ts")
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------------
# 2. HTML
# ---------------------------------------------------------------------------
PAGE_CSS = """
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 0;
         background: #f5f6f8; color: #1d2433; }
  main { max-width: 1100px; margin: 0 auto; padding: 32px 20px 60px; }
  a { color: #e63946; }
  h1 { margin: 0 0 4px; }
  .muted { color: #6b7280; margin: 0 0 24px; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
          gap: 16px; margin-bottom: 24px; }
  .card { background: #fff; border-radius: 10px; padding: 18px 20px;
          box-shadow: 0 1px 3px rgba(0,0,0,.08); }
  .card .label { color: #6b7280; font-size: .9rem; }
  .card .value { font-size: 1.6rem; font-weight: 600; margin-top: 6px; }
  .chart { background: #fff; border-radius: 10px; padding: 8px; margin-bottom: 24px;
           box-shadow: 0 1px 3px rgba(0,0,0,.08); }
  table { border-collapse: collapse; width: 100%; background: #fff; }
  th, td { padding: 10px 14px; border-bottom: 1px solid #e5e7eb; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { background: #f9fafb; }
  li { margin: 10px 0; font-size: 1.05rem; }
"""


def page(title, body):
    return f"""<!DOCTYPE html>
<html lang="et">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>{PAGE_CSS}</style>
</head>
<body><main>
{body}
</main></body>
</html>"""


def build_report_html(kpis, summary, figs, week_start, week_end):
    period = f"{week_start:%d.%m.%Y} – {week_end:%d.%m.%Y}"
    week_no = week_start.isocalendar()[1]

    cards = [
        ("Käive", fmt_eur(kpis["total_revenue"])),
        ("Tellimusi", fmt_int(kpis["total_orders"])),
        ("Keskmine tellimus", fmt_eur(kpis["avg_order_value"])),
        ("Unikaalseid kliente", fmt_int(kpis["unique_customers"])),
    ]
    cards_html = "\n".join(
        f'<div class="card"><div class="label">{label}</div>'
        f'<div class="value">{value}</div></div>'
        for label, value in cards
    )

    # Plotly JS laetakse CDN-ist üks kord (esimese graafikuga) -> väike failimaht
    charts_html = "\n".join(
        f'<div class="chart">'
        f'{fig.to_html(full_html=False, include_plotlyjs="cdn" if i == 0 else False)}'
        f"</div>"
        for i, fig in enumerate(figs)
    )

    table = summary.reset_index().rename(
        columns={
            "store_location": "Asukoht",
            "tellimusi": "Tellimusi",
            "käive": "Käive",
            "keskmine": "Keskmine tellimus",
        }
    )
    table["Tellimusi"] = table["Tellimusi"].map(fmt_int)
    table["Käive"] = table["Käive"].map(fmt_eur)
    table["Keskmine tellimus"] = table["Keskmine tellimus"].map(fmt_eur)

    body = f"""
<p><a href="../index.html">← Kõik raportid</a></p>
<h1>🛍️ Urbanstyle nädalaraport – nädal {week_no}</h1>
<p class="muted">{period} · genereeritud {datetime.now():%d.%m.%Y %H:%M}</p>
<div class="kpis">{cards_html}</div>
{charts_html}
<h2>Kokkuvõte asukohtade lõikes</h2>
{table.to_html(index=False, border=0)}
"""
    return page(f"Urbanstyle nädalaraport {period}", body)


def write_file(path, write_fn, label):
    """Kirjutab faili turvaliselt üle: kõigepealt ajutisse faili, siis os.replace.

    Kui kirjutamine katkeb, jääb vana fail alles (pooleli faili ei teki).
    `write_fn(tmp_path)` kirjutab sisu. Tagastab True, kui fail oli juba olemas.
    """
    existed = os.path.exists(path)
    folder, name = os.path.split(path)
    tmp_path = os.path.join(folder, f".{name}.tmp")  # peidetud -> glob ei leia
    try:
        write_fn(tmp_path)
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if existed:
        logger.info(f"[REPORT] {label} oli juba olemas -> üle kirjutatud: {path}")
    else:
        logger.info(f"[REPORT] {label} loodud: {path}")
    return existed


def write_text(path, text, label):
    def _write(tmp):
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)

    return write_file(path, _write, label)


# Ainult täpselt sellised nimed (nt "weekly_report_2024-12-23 (1).html" jääb välja)
REPORT_NAME_RE = re.compile(rf"^{REPORT_PREFIX}(\d{{4}}-\d{{2}}-\d{{2}})\.html$")


def write_index(output_dir=OUTPUT_DIR):
    """Koostab index.html uuesti kõikide output/html/ kaustas olevate raportite põhjal.

    Ehitatakse alati nullist, seega üle kirjutatud nädal on loendis üks kord
    ja näitab uut "uuendatud" aega. index.html jääb output/ juurkausta.
    """
    reports_dir = os.path.join(output_dir, HTML_SUBDIR)
    reports = {}  # nädala esmaspäev -> (failinimi, muutmisaeg)
    for path in glob.glob(os.path.join(reports_dir, f"{REPORT_PREFIX}*.html")):
        name = os.path.basename(path)
        match = REPORT_NAME_RE.match(name)
        if not match:
            logger.warning(f"[REPORT] index.html: jätan vahele tundmatu faili {name}")
            continue
        start = date.fromisoformat(match.group(1))
        reports[start] = (name, datetime.fromtimestamp(os.path.getmtime(path)))

    items = []
    for start in sorted(reports, reverse=True):
        name, updated = reports[start]
        end = start + timedelta(days=6)
        items.append(
            f'<li><a href="{HTML_SUBDIR}/{name}">Nädal {start.isocalendar()[1]}: '
            f"{start:%d.%m.%Y} – {end:%d.%m.%Y}</a> "
            f'<span class="muted">· uuendatud {updated:%d.%m.%Y %H:%M}</span></li>'
        )

    body = f"""
<h1>🛍️ Urbanstyle müügiraportid</h1>
<p class="muted">Nädalaraportid (E–P), uusim üleval</p>
<ul>{''.join(items) or '<li>Raporteid veel pole.</li>'}</ul>
"""
    index_path = os.path.join(output_dir, "index.html")
    write_text(index_path, page("Urbanstyle müügiraportid", body), "index.html")
    logger.info(f"[REPORT] index.html: {len(items)} raportit")
    return index_path


# ---------------------------------------------------------------------------
# 3. Põhifunktsioon
# ---------------------------------------------------------------------------
def create_report_figures(df, week_start, week_end, df_prev=None):
    """VISUALIZE: arvutab nädala KPI-d, asukohtade kokkuvõtte ja 3 graafikut.

    df_prev: valikuline, sama trendiperiood eelmisel aastal (transform_report_data
             väljund) -> nädalase käibe graafikule tuleb eelmise aasta joon.

    Tagastab dict'i {kpis, summary, figs, weekly} või None, kui nädalal müüke pole.
    """
    week_df = df[df["sale_date"] >= pd.Timestamp(week_start)]
    if week_df.empty:
        logger.warning(f"[REPORT] Nädalal {week_start} – {week_end} müüke pole")
        return None

    weekly = calculate_weekly_aggregates(df)
    weekly_prev = (
        calculate_weekly_aggregates(df_prev)
        if df_prev is not None and not df_prev.empty
        else None
    )
    summary = (
        week_df.groupby("store_location")
        .agg(tellimusi=("invoice_id", "nunique"), käive=("total_price", "sum"))
        .sort_values("käive", ascending=False)
    )
    summary["keskmine"] = summary["käive"] / summary["tellimusi"]

    return {
        "kpis": calculate_kpis(week_df),
        "summary": summary,
        "weekly": weekly,
        # nädalaraporti HTML-i graafikud (KPI-d on seal kaartidena)
        "figs": [
            chart_daily_by_location(week_df, week_start),
            chart_location_totals(summary),
            create_weekly_chart(weekly, highlight_week=week_end, df_prev=weekly_prev),
        ],
    }


def export_results(df, output_dir=OUTPUT_DIR, name="sales_raw"):
    """Salvestab DataFrame'i CSV-sse output/csv/ alamkausta, ajatempliga failinimega.

    df:     salvestatav DataFrame (pipeline'is raporti nädala toorandmed)
    Fail:   output/csv/<name>_YYYYMMDD_HHMMSS.csv
    Tagastab loodud faili tee.
    """
    csv_dir = os.path.join(output_dir, CSV_SUBDIR)
    os.makedirs(csv_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(csv_dir, f"{name}_{ts}.csv")
    df.to_csv(
        csv_path, index=False, encoding="utf-8-sig"
    )  # utf-8-sig: Excel + täpitähed
    logger.info(f"[EXPORT] CSV salvestatud: {csv_path} ({len(df)} rida)")
    return csv_path


def export_report(report, week_start, week_end, output_dir=OUTPUT_DIR):
    """EXPORT: salvestab raporti HTML-i output/html/ alamkausta ja ehitab index.html uuesti.

    Sama nädala fail kirjutatakse üle (failinimi = nädala esmaspäev).
    Tagastab (report_path, replaced).
    """
    reports_dir = os.path.join(output_dir, HTML_SUBDIR)
    os.makedirs(reports_dir, exist_ok=True)
    report_path = os.path.join(reports_dir, f"{REPORT_PREFIX}{week_start}.html")
    replaced = write_text(
        report_path,
        build_report_html(
            report["kpis"], report["summary"], report["figs"], week_start, week_end
        ),
        "Raport",
    )
    write_index(output_dir)
    return report_path, replaced
