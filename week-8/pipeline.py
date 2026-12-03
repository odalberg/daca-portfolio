"""
pipeline.py
-----------
Nädalaraporti pipeline (E–P): extract -> transform -> visualize -> export.
Ainus käivituspunkt: nii GitHub Actions (iga esmaspäev) kui ka käsitsi.

  python3 pipeline.py                     # eelmine E–P nädal
  python3 pipeline.py --week 2024-12-23   # nädal, kuhu see päev kuulub
  python3 pipeline.py --latest            # viimane täisnädal andmetes (testandmed)

Väljumiskood: 0 = raport valmis või nädalal polnud müüke (vahele jäetud),
              1 = viga (GitHub Actions näitab punast).
"""

import argparse
import logging
import os
import sys
import time
from datetime import date

from data_fetcher import fetch_invoice_index
from report import (
    OUTPUT_DIR,
    create_report_figures,
    export_report,
    export_results,
    extract_last_year_data,
    extract_report_data,
    select_week_raw,
    transform_report_data,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

# Tulemused
OK, SKIPPED, FAILED = "ok", "skipped", "failed"


def skip(message):
    """Pole viga, aga raportit ei tehtud. GitHub Actionsis ka kollane hoiatus."""
    logging.warning(message)
    if os.getenv("GITHUB_ACTIONS") == "true":
        print(f"::warning title=Weekly report skipped::{message}")
    return SKIPPED


def run_pipeline(week=None, output_dir=OUTPUT_DIR, latest=False):
    """Nädalaraporti pipeline (E–P).

    week:       mis tahes päev soovitud nädalast (date). None = eelmine nädal.
    latest:     True = viimane täisnädal, mis andmetes olemas on.
    output_dir: kuhu raport + index.html kirjutatakse (vaikimisi week-8/output).
                Sama nädala raport kirjutatakse üle.

    Tagastab OK, SKIPPED (nädalal müüke pole) või FAILED.
    """
    logging.info("Pipeline started")

    try:
        # 1. Extract (Roll A)
        logging.info("[EXTRACT] Algus")
        raw_sales, raw_customers, week_start, week_end = extract_report_data(
            week, latest=latest
        )
        if raw_sales.empty:
            return skip(
                f"Perioodil kuni {week_end} müügiandmeid pole, raportit ei tehtud"
            )
        # Duplikaatide eemaldamiseks: id + invoice_id kogu tabelist
        invoice_index = fetch_invoice_index()
        # Võrdluseks sama periood eelmisel aastal (võib olla tühi)
        raw_sales_ly, ly_start, ly_end = extract_last_year_data(week_start, week_end)
        logging.info(
            f"[EXTRACT] Lõpp: {len(raw_sales)} müügirida, {len(raw_customers)} klienti, "
            f"{len(raw_sales_ly)} eelmise aasta müügirida "
            f"(raporti nädal {week_start} – {week_end})"
        )

        # 2. Transform (Roll B)
        logging.info("[TRANSFORM] Algus")
        sales = transform_report_data(
            raw_sales, raw_customers, week_start, week_end, invoice_index
        )
        if sales.empty:
            raise ValueError("Pärast puhastamist andmeid ei jäänud")
        sales_ly = (
            transform_report_data(
                raw_sales_ly, raw_customers, ly_start, ly_end, invoice_index
            )
            if not raw_sales_ly.empty
            else None
        )
        logging.info(
            f"[TRANSFORM] Lõpp: {len(sales)} rida, "
            f"eelmine aasta {0 if sales_ly is None else len(sales_ly)} rida"
        )

        # 3. Visualize (Roll C): raporti graafikud (sh create_weekly_chart)
        logging.info("[VISUALIZE] Algus")
        report = create_report_figures(sales, week_start, week_end, df_prev=sales_ly)
        if report is None:
            return skip(
                f"Nädalal {week_start} – {week_end} müüke pole, raportit ei tehtud"
            )
        kpis = report["kpis"]
        weekly = report["weekly"]
        logging.info(
            f"[VISUALIZE] Lõpp: {len(report['figs'])} raporti graafikut, "
            f"{len(weekly)} nädalat trendis"
        )

        # 4. Export (Roll C)
        logging.info("[EXPORT] Algus")
        # a) Raporti nädala toorandmed (puhastamata) CSV-sse, ajatempliga
        raw_week = select_week_raw(raw_sales, week_start, week_end)
        csv_path = export_results(
            raw_week, output_dir, name=f"sales_raw_{week_start:%Y-%m-%d}"
        )
        # b) Nädalaraport + index.html (sama nädal kirjutatakse üle) -> Vercel
        report_path, replaced = export_report(report, week_start, week_end, output_dir)
        status = "uuendatud (vana fail üle kirjutatud)" if replaced else "loodud"
        logging.info(f"[EXPORT] Lõpp: CSV {csv_path} + raport {status}: {report_path}")

        # Kokkuvõte
        logging.info(f"Pipeline complete: {len(sales)} rows processed")
        print(f"\n=== KOKKUVÕTE ({week_start:%d.%m.%Y} – {week_end:%d.%m.%Y}) ===")
        for key, value in kpis.items():
            print(f"  {key}: {value}")
        return OK

    except Exception as e:
        logging.exception(f"PIPELINE FAILED: {e}")
        return FAILED


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Urbanstyle nädalaraporti pipeline")
    when = parser.add_mutually_exclusive_group()
    when.add_argument(
        "--week",
        type=date.fromisoformat,
        help="Mis tahes päev soovitud nädalast, nt 2024-12-23 (vaikimisi eelmine nädal)",
    )
    when.add_argument(
        "--latest",
        action="store_true",
        help="Viimane täisnädal, mis andmetes olemas on (nt testandmetega)",
    )
    parser.add_argument(
        "--output-dir",
        default=OUTPUT_DIR,
        help="Väljundkaust (vaikimisi output/ skripti kõrval)",
    )
    args = parser.parse_args()

    start_time = time.time()
    result = run_pipeline(args.week, args.output_dir, latest=args.latest)
    elapsed = time.time() - start_time
    label = {
        OK: "✅ Õnnestus",
        SKIPPED: "⚠️ Vahele jäetud (müüke pole)",
        FAILED: "❌ Ebaõnnestus",
    }[result]
    print(f"\n{label} ({elapsed:.1f} sekundit)")
    sys.exit(1 if result == FAILED else 0)
