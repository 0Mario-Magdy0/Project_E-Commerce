import numpy as np
import pandas as pd

REQUIRED_RAW_COLUMNS = [
    "Row ID",
    "Order ID",
    "Order Date",
    "Ship Date",
    "Ship Mode",
    "Customer ID",
    "Customer Name",
    "Segment",
    "Country",
    "City",
    "State",
    "Postal Code",
    "Region",
    "Product ID",
    "Category",
    "Sub-Category",
    "Product Name",
    "Sales",
]


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [
        c.strip().lower().replace(" ", "_").replace("-", "_") for c in out.columns
    ]
    return out


def validate_schema(df_raw: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_RAW_COLUMNS if c not in df_raw.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    if df_raw.empty:
        raise ValueError("Input dataset is empty")


def validate_and_split(df_raw: pd.DataFrame, source_name: str = "superstore"):
    """Coerce types, apply business rules and split clean vs rejected rows."""
    df = normalize_columns(df_raw)

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
        df.loc[df[col].isin(["nan", "None", ""]), col] = np.nan

    df["order_date"] = pd.to_datetime(df["order_date"], format="%d/%m/%Y", errors="coerce")
    df["ship_date"] = pd.to_datetime(df["ship_date"], format="%d/%m/%Y", errors="coerce")
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce").round(4)

    reasons = [[] for _ in range(len(df))]
    required = ["order_id", "customer_id", "product_id", "sales"]
    for pos in range(len(df)):
        row = df.iloc[pos]
        if any(pd.isna(row[c]) for c in required):
            reasons[pos].append("MISSING_REQUIRED_FIELD")
        if pd.isna(row["order_date"]) or pd.isna(row["ship_date"]):
            reasons[pos].append("INVALID_DATE_FORMAT")
        elif row["ship_date"] < row["order_date"]:
            reasons[pos].append("SHIP_DATE_BEFORE_ORDER_DATE")
        if pd.isna(row["sales"]) or row["sales"] <= 0:
            reasons[pos].append("INVALID_OR_NON_POSITIVE_SALES")

    dedup_cols = [c for c in df.columns if c != "row_id"]
    for pos, is_dup in enumerate(df.duplicated(subset=dedup_cols, keep="first")):
        if is_dup:
            reasons[pos].append("DUPLICATE_LOGICAL_RECORD")

    df["reject_reason"] = ["; ".join(r) if r else None for r in reasons]
    rejected = df[df["reject_reason"].notna()].copy()
    clean = (
        df[df["reject_reason"].isna()]
        .drop(columns=["reject_reason"])
        .reset_index(drop=True)
    )
    return clean, rejected
