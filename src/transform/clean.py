import numpy as np
import pandas as pd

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


def transform_sales(clean_df: pd.DataFrame) -> pd.DataFrame:
    """Normalise the postal code and keep only the STG_SALES contract columns."""
    out = clean_df.copy()

    out["postal_code"] = (
        out["postal_code"].astype("string").str.replace(r"\.0$", "", regex=True)
    )
    burlington = (
        (out["city"] == "Burlington")
        & (out["state"] == "Vermont")
        & (out["postal_code"].isna())
    )
    out.loc[burlington, "postal_code"] = "05401"

    postal_num = pd.to_numeric(out["postal_code"], errors="coerce")
    out["postal_code"] = np.where(
        postal_num.notna(),
        postal_num.fillna(0).astype("Int64").astype(str).str.zfill(5),
        np.nan,
    )
    out["row_id"] = pd.to_numeric(out["row_id"], errors="coerce")

    for col in STG_COLS:
        if col not in out.columns:
            out[col] = np.nan

    out = out[STG_COLS].reset_index(drop=True)
    out["postal_code"] = out["postal_code"].astype("string")
    return out
