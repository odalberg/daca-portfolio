import logging
import os

import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

logger = logging.getLogger(__name__)  # seadistus (basicConfig) on pipeline.py-s


class DataFetchError(Exception):
    """Supabase'ist ei õnnestunud andmeid pärida (ühendus, võtmed või päring)."""


# 1. Leiame .env faili: kõigepealt skripti kaustast, siis peakaustast.
#    GitHub Actionsis ja Streamlit Cloudis tulevad väärtused keskkonnamuutujatest.
script_dir = os.path.dirname(os.path.abspath(__file__))

possible_env_paths = [
    os.path.join(script_dir, ".env"),  # 1. Praegusest kaustast (week-8)
    os.path.join(script_dir, "..", ".env"),  # 2. Peakaustast
]

# Laeme esimese olemasoleva .env faili
for env_path in possible_env_paths:
    if os.path.exists(env_path):
        load_dotenv(dotenv_path=env_path)
        break

supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")

if supabase_url and supabase_key:
    supabase = create_client(supabase_url, supabase_key)
else:
    logger.error("SUPABASE_URL või SUPABASE_KEY puudub!")
    supabase = None


def _client():
    if not supabase:
        raise DataFetchError(
            "Supabase ühendus puudub: SUPABASE_URL või SUPABASE_KEY on määramata"
        )
    return supabase


# 2. Üks üldine funktsioon tabelite pärimiseks Supabase'ist
def fetch_table_data(
    table_name, start_date=None, end_date=None, date_col="sale_date", columns="*"
):
    """Pärib andmed Supabase API-st tabeli nime järgi.

    Toetab kuupäevafiltreid ja automaatset pagineerimist.
    Tühi DataFrame = perioodil andmeid pole. Ühenduse või päringu vea korral
    tõstetakse DataFetchError (et viga ei paistaks välja nagu "andmeid pole").
    """
    client = _client()

    try:
        all_data = []
        page_size = 1000
        page = 0

        while True:
            query = client.table(table_name).select(columns)

            # Kuupäevafiltrid (kui need on määramisel kaasa antud)
            if start_date:
                query = query.gte(date_col, start_date)
            if end_date:
                query = query.lte(date_col, end_date)

            # Pagineerimine (1000 rida sammuga)
            response = query.range(
                page * page_size, (page + 1) * page_size - 1
            ).execute()

            if not response.data:
                break

            all_data.extend(response.data)

            if len(response.data) < page_size:
                break
            page += 1

        logger.info(f"[FETCH] {table_name}: {len(all_data)} rida")
        return pd.DataFrame(all_data)

    except Exception as e:
        raise DataFetchError(f"Viga tabeli '{table_name}' pärimisel: {e}") from e


def fetch_invoice_index(table_name="sales"):
    """Kogu müügitabeli id + invoice_id (ainult need 2 veergu, et päring oleks kerge).

    Vajalik duplikaatide eemaldamiseks: iga arve kohta jääb alles väikseima id-ga
    rida KOGU tabeli ulatuses, mitte ainult valitud perioodis.
    """
    return fetch_table_data(table_name, columns="id,invoice_id")


def latest_sale_date(table_name="sales", date_col="sale_date"):
    """Viimane müügikuupäev tabelis (date) või None, kui tabel on tühi."""
    client = _client()
    try:
        response = (
            client.table(table_name)
            .select(date_col)
            .not_.is_(date_col, "null")
            .order(date_col, desc=True)
            .limit(1)
            .execute()
        )
    except Exception as e:
        raise DataFetchError(f"Viga viimase kuupäeva pärimisel: {e}") from e

    if not response.data:
        return None
    value = pd.to_datetime(response.data[0][date_col], errors="coerce")
    return None if pd.isna(value) else value.date()


# 3. Testimine
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("=== ALUSTAME TESTIMIST ===\n")

    tables = ["sales", "customers", "products"]

    for table in tables:
        df = fetch_table_data(table)
        print(f"Tabel '{table}' laetud: {len(df)} rida")

    print(f"Viimane müügikuupäev: {latest_sale_date()}")
