import os
from dotenv import load_dotenv
import pandas as pd
import requests

load_dotenv()


def extract_products_from_api(
    url: str = "https://dummyjson.com/products?limit=100",
) -> pd.DataFrame:
  api_url = os.getenv("PRODUCTS_API_URL", url)
  api_key = os.getenv("PRODUCTS_API_KEY")

  headers = {}
  if api_key:
    headers["Authorization"] = f"Bearer {api_key}"

  response = requests.get(api_url, headers=headers, timeout=15)
  response.raise_for_status()

  payload = response.json()
  products = payload.get("products", payload)
  return pd.DataFrame(products)