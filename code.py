from datetime import datetime
import json
import os
import sys

import numpy as np
import pandas as pd
import oracledb
from sqlalchemy import String, Text, create_engine, text
from sqlalchemy.engine import URL


oracledb.version = "8.3.0"
sys.modules["cx_Oracle"] = oracledb

STG_COLS = [
    "row_id",
    "order_id",
    "order_date",
    "ship_date",
    "ship_mode",
    "customer_id",
    "customer_name",
    "segment",
    "country",
    "city",
    "state",
    "postal_code",
    "region",
    "product_id",
    "category",
    "sub_category",
    "product_name",
    "sales",
]

DEFAULT_INPUT_PATH = "/opt/airflow/data/raw/train.csv"


def clean_and_split_sales(df_raw: pd.DataFrame):
  """ينظف بيانات المبيعات بـ Pandas ويفصل الصفوف السليمة عن المرفوضة."""
  df = df_raw.copy()
  df.columns = [c.strip() for c in df.columns]

  for col in df.select_dtypes(include="object").columns:
    df[col] = df[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    df.loc[df[col].isin(["nan", "None", ""]), col] = np.nan

  order_dt = pd.to_datetime(df["Order Date"], format="%d/%m/%Y", errors="coerce")
  ship_dt = pd.to_datetime(df["Ship Date"], format="%d/%m/%Y", errors="coerce")

  sales_num = pd.to_numeric(df["Sales"], errors="coerce")

  burlington_mask = (
      (df["City"] == "Burlington")
      & (df["State"] == "Vermont")
      & (df["Postal Code"].isna())
  )
  df["Postal Code"] = df["Postal Code"].astype("string").str.replace(r"\.0$", "", regex=True)
  df.loc[burlington_mask, "Postal Code"] = "05401"

  postal_num = pd.to_numeric(df["Postal Code"], errors="coerce")
  postal_str = np.where(
      postal_num.notna(),
      postal_num.fillna(0).astype("Int64").astype(str).str.zfill(5),
      np.nan,
  )

  df["Order Date"] = order_dt
  df["Ship Date"] = ship_dt
  df["Sales"] = sales_num.round(4)
  df["Postal Code"] = pd.Series(postal_str, index=df.index, dtype="object")

  df.columns = [
      c.lower().strip().replace(" ", "_").replace("-", "_") for c in df.columns
  ]

  reasons = [[] for _ in range(len(df))]
  required_cols = ["order_id", "customer_id", "product_id", "sales"]

  for i, idx in enumerate(df.index):
    row = df.loc[idx]
    if any(pd.isna(row[c]) for c in required_cols):
      reasons[i].append("MISSING_REQUIRED_FIELD")
    if pd.isna(row["order_date"]) or pd.isna(row["ship_date"]):
      reasons[i].append("INVALID_DATE_FORMAT")
    elif row["ship_date"] < row["order_date"]:
      reasons[i].append("SHIP_DATE_BEFORE_ORDER_DATE")
    if pd.isna(row["sales"]) or row["sales"] <= 0:
      reasons[i].append("INVALID_OR_NON_POSITIVE_SALES")

  dedup_cols = [c for c in df.columns if c != "row_id"]
  dup_mask = df.duplicated(subset=dedup_cols, keep="first")
  for i, is_dup in enumerate(dup_mask):
    if is_dup:
      reasons[i].append("DUPLICATE_LOGICAL_RECORD")

  reject_reason_series = pd.Series(
      ["; ".join(r) if r else None for r in reasons], index=df.index
  )
  is_rejected = reject_reason_series.notna()

  rejected_df = df[is_rejected].copy()
  rejected_df["reject_reason"] = reject_reason_series[is_rejected]

  clean_df = df[~is_rejected].copy().reset_index(drop=True)
  clean_df["postal_code"] = clean_df["postal_code"].astype("string")
  clean_df = clean_df[STG_COLS]

  return clean_df, rejected_df


def make_db_url_from_env():
  """يبني رابط Oracle باستخدام متغيرات البيئة مع دعم الرموز الخاصة في كلمة المرور."""
  user = os.environ["DB_USER"]
  password = os.environ["DB_PASSWORD"]
  host = os.environ["DB_HOST"]
  port = int(os.environ.get("DB_PORT", "1521"))
  service = os.environ["DB_SERVICE"]

  return URL.create(
      "oracle+cx_oracle",
      username=user,
      password=password,
      host=host,
      port=port,
      query={"service_name": service},
  )


def _row_to_json(row: pd.Series) -> str:
  payload = {}
  for key, val in row.to_dict().items():
    if pd.isna(val):
      payload[key] = None
    elif isinstance(val, pd.Timestamp):
      payload[key] = val.strftime("%d/%m/%Y")
    else:
      payload[key] = val
  return json.dumps(payload, ensure_ascii=False)


def load_to_staging(clean_df: pd.DataFrame, rejected_df: pd.DataFrame, db_url, source_name: str = "superstore"):
  """يفرغ stg_sales و rejected_records ثم يحمل البيانات الجديدة."""
  engine = create_engine(db_url)

  clean_out = clean_df[STG_COLS].copy()
  clean_out["postal_code"] = clean_out["postal_code"].astype("string")

  with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE stg_sales"))
    conn.execute(text("TRUNCATE TABLE rejected_records"))

    clean_out.to_sql(
        "stg_sales",
        con=conn,
        if_exists="append",
        index=False,
        dtype={"postal_code": String(5)},
    )

    if not rejected_df.empty:
      data_cols = [
          c for c in rejected_df.columns if c not in ("reject_reason", "rejected_at")
      ]
      rej_out = rejected_df.copy()
      rej_out = rej_out.assign(
          source_name=source_name,
          record_data=rej_out[data_cols].apply(_row_to_json, axis=1),
          reason=rej_out["reject_reason"],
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


def main(input_path: str = DEFAULT_INPUT_PATH):
  df_raw = pd.read_csv(input_path)
  clean_df, rejected_df = clean_and_split_sales(df_raw)
  db_url = make_db_url_from_env()
  load_to_staging(clean_df, rejected_df, db_url)
  print(
      f"ETL completed: {len(clean_df)} rows loaded to stg_sales, "
      f"{len(rejected_df)} rows loaded to rejected_records."
  )


if __name__ == "__main__":
  main(os.environ.get("INPUT_CSV_PATH", DEFAULT_INPUT_PATH))
