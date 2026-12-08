"""Load product data coming from the REST API and the web scraper into DIM_PRODUCT."""

import pandas as pd
from sqlalchemy import text

from src.extract import extract_products_from_api, scrape_products
from src.load.db import get_engine
from src.logger import get_logger

log = get_logger("external_products")

MERGE_SQL = text(
    """
    MERGE INTO dim_product t
    USING (SELECT :product_id AS product_id FROM dual) s
    ON (t.product_id = s.product_id)
    WHEN NOT MATCHED THEN
        INSERT (product_id, product_name, category, sub_category)
        VALUES (:product_id, :product_name, :category, :sub_category)
    """
)


def _prepare_api_products(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    out = pd.DataFrame(
        {
            "product_id": "API-" + df["id"].astype(str),
            "product_name": df["title"],
            "category": df.get("category", "Unknown"),
            "sub_category": df.get("category", "Unknown"),
        }
    )
    return out.drop_duplicates(subset=["product_id"])


def _prepare_scraped_products(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    out = pd.DataFrame(
        {
            "product_id": "WEB-" + (df.index + 1).astype(str),
            "product_name": df["title"],
            "category": "Books",
            "sub_category": "Books",
        }
    )
    return out.drop_duplicates(subset=["product_id"])


def _merge_products(engine, products: pd.DataFrame) -> int:
    if products.empty:
        return 0
    records = products.where(pd.notna(products), None).to_dict(orient="records")
    with engine.begin() as conn:
        conn.execute(MERGE_SQL, records)
    return len(records)


def load_external_products(engine=None) -> int:
    """Best-effort enrichment: never fails the pipeline if a source is unreachable."""
    engine = engine or get_engine()
    total = 0

    try:
        api_df = extract_products_from_api()
        total += _merge_products(engine, _prepare_api_products(api_df))
        log.info("REST API products merged: %s", len(api_df))
    except Exception as exc:  # noqa: BLE001
        log.warning("REST API extraction skipped: %s", exc)

    try:
        web_df = scrape_products()
        total += _merge_products(engine, _prepare_scraped_products(web_df))
        log.info("Scraped products merged: %s", len(web_df))
    except Exception as exc:  # noqa: BLE001
        log.warning("Web scraping skipped: %s", exc)

    return total
