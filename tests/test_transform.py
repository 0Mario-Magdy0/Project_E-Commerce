import pandas as pd

from src.transform.clean import STG_COLS, transform_sales

BASE = {
    "row_id": 1,
    "order_id": "O1",
    "order_date": pd.Timestamp("2017-11-08"),
    "ship_date": pd.Timestamp("2017-11-11"),
    "ship_mode": "Second Class",
    "customer_id": "C1",
    "customer_name": "A B",
    "segment": "Consumer",
    "country": "United States",
    "city": "Henderson",
    "state": "Kentucky",
    "postal_code": "42420",
    "region": "South",
    "product_id": "P1",
    "category": "Furniture",
    "sub_category": "Bookcases",
    "product_name": "X",
    "sales": 100.0,
}


def test_postal_code_is_zero_padded():
    df = pd.DataFrame([{**BASE, "postal_code": "541"}])
    out = transform_sales(df)
    assert out.iloc[0]["postal_code"] == "00541"


def test_burlington_postal_code_is_filled():
    df = pd.DataFrame(
        [{**BASE, "city": "Burlington", "state": "Vermont", "postal_code": None}]
    )
    out = transform_sales(df)
    assert out.iloc[0]["postal_code"] == "05401"


def test_output_has_contract_columns():
    out = transform_sales(pd.DataFrame([BASE]))
    assert list(out.columns) == STG_COLS
