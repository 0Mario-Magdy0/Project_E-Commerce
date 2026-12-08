import pandas as pd

from src.validate.validators import validate_and_split

BASE = {
    "Row ID": 1,
    "Order ID": "O1",
    "Order Date": "08/11/2017",
    "Ship Date": "11/11/2017",
    "Ship Mode": "Second Class",
    "Customer ID": "C1",
    "Customer Name": "A B",
    "Segment": "Consumer",
    "Country": "United States",
    "City": "Henderson",
    "State": "Kentucky",
    "Postal Code": "42420",
    "Region": "South",
    "Product ID": "P1",
    "Category": "Furniture",
    "Sub-Category": "Bookcases",
    "Product Name": "X",
    "Sales": 100.0,
}


def test_valid_row_passes():
    clean, rejected = validate_and_split(pd.DataFrame([BASE]))
    assert len(clean) == 1
    assert rejected.empty


def test_negative_sales_rejected():
    bad = {**BASE, "Sales": -5}
    clean, rejected = validate_and_split(pd.DataFrame([bad]))
    assert clean.empty
    assert "INVALID_OR_NON_POSITIVE_SALES" in rejected.iloc[0]["reject_reason"]


def test_duplicate_rejected():
    df = pd.DataFrame([BASE, {**BASE, "Row ID": 2}])
    clean, rejected = validate_and_split(df)
    assert len(clean) == 1
    assert "DUPLICATE_LOGICAL_RECORD" in rejected.iloc[0]["reject_reason"]


def test_invalid_date_rejected():
    bad = {**BASE, "Order Date": "2017-11-08"}
    clean, rejected = validate_and_split(pd.DataFrame([bad]))
    assert clean.empty
    assert "INVALID_DATE_FORMAT" in rejected.iloc[0]["reject_reason"]
