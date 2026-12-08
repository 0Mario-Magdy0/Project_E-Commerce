import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import String, Text, create_engine, text

from src.config import get_db_url


def get_engine():
    return create_engine(get_db_url())


def execute_sql_file(engine, sql_path: str) -> None:
    """Execute each statement of a SQL file (MERGE / INSERT / CREATE)."""
    sql = Path(sql_path).read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _row_to_json(row: pd.Series) -> str:
    payload = {}
    for key, val in row.to_dict().items():
        if pd.isna(val):
            payload[key] = None
        elif isinstance(val, pd.Timestamp):
            payload[key] = val.strftime("%d/%m/%Y")
        else:
            payload[key] = val
    return json.dumps(payload, ensure_ascii=False, default=str)


def load_to_staging(
    clean_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    engine,
    source_name: str = "superstore",
) -> None:
    """Truncate the staging tables and load the cleaned rows and rejections."""
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE stg_sales"))
        conn.execute(text("TRUNCATE TABLE rejected_records"))

        clean_df.to_sql(
            "stg_sales",
            con=conn,
            if_exists="append",
            index=False,
            dtype={"postal_code": String(5)},
        )

        if not rejected_df.empty:
            data_cols = [
                c
                for c in rejected_df.columns
                if c not in ("reject_reason", "rejected_at")
            ]
            rej_out = rejected_df.assign(
                source_name=source_name,
                record_data=rejected_df[data_cols].apply(_row_to_json, axis=1),
                reason=rejected_df["reject_reason"],
                rejected_at=datetime.now(),
            )[["source_name", "record_data", "reason", "rejected_at"]]

            rej_out.to_sql(
                "rejected_records",
                con=conn,
                if_exists="append",
                index=False,
                dtype={
                    "source_name": String(100),
                    "record_data": Text(),
                    "reason": String(500),
                },
            )
