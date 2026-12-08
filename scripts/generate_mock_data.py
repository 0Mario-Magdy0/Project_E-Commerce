"""Generate a small mock sales dataset for local testing.

Usage:
    python scripts/generate_mock_data.py --rows 200 --output data/raw/mock.csv
"""

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

CITIES = [
    ("Henderson", "Kentucky", "42420", "South"),
    ("Burlington", "Vermont", "", "East"),
    ("Los Angeles", "California", "90032", "West"),
    ("New York", "New York", "10024", "East"),
]
CATEGORIES = [
    ("Furniture", "Bookcases"),
    ("Furniture", "Chairs"),
    ("Office Supplies", "Binders"),
    ("Technology", "Phones"),
]
SEGMENTS = ["Consumer", "Corporate", "Home Office"]
SHIP_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"]


def generate(rows: int, seed: int = 42) -> pd.DataFrame:
    rnd = random.Random(seed)
    records = []
    for i in range(1, rows + 1):
        city, state, postal, region = rnd.choice(CITIES)
        category, sub_category = rnd.choice(CATEGORIES)
        order_date = date(2017, 1, 1) + timedelta(days=rnd.randint(0, 365))
        ship_date = order_date + timedelta(days=rnd.randint(1, 7))
        records.append(
            {
                "Row ID": i,
                "Order ID": f"CA-2017-{100000 + i}",
                "Order Date": order_date.strftime("%d/%m/%Y"),
                "Ship Date": ship_date.strftime("%d/%m/%Y"),
                "Ship Mode": rnd.choice(SHIP_MODES),
                "Customer ID": f"CG-{10000 + (i % 50)}",
                "Customer Name": f"Customer {i % 50}",
                "Segment": rnd.choice(SEGMENTS),
                "Country": "United States",
                "City": city,
                "State": state,
                "Postal Code": postal,
                "Region": region,
                "Product ID": f"PRD-{1000 + (i % 20)}",
                "Category": category,
                "Sub-Category": sub_category,
                "Product Name": f"{category} Item {i % 20}",
                "Sales": round(rnd.uniform(10, 1000), 2),
            }
        )
    return pd.DataFrame(records)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate mock e-commerce sales data")
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--output", default="data/raw/mock.csv")
    args = parser.parse_args()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    df = generate(args.rows)
    df.to_csv(output, index=False)
    print(f"Wrote {len(df)} rows to {output}")


if __name__ == "__main__":
    main()
