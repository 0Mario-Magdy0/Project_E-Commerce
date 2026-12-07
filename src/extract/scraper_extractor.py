from bs4 import BeautifulSoup
import pandas as pd
import requests


def scrape_products(
    url: str = "https://books.toscrape.com/",
) -> pd.DataFrame:
  response = requests.get(url, timeout=15)
  response.raise_for_status()

  soup = BeautifulSoup(response.text, "html.parser")
  rows = []

  for item in soup.select("article.product_pod"):
    title_tag = item.select_one("h3 a")
    price_tag = item.select_one("p.price_color")
    stock_tag = item.select_one("p.instock.availability")

    rows.append({
        "title": (
            title_tag["title"].strip()
            if title_tag and title_tag.has_attr("title")
            else None
        ),
        "price": price_tag.get_text(strip=True) if price_tag else None,
        "availability": stock_tag.get_text(strip=True) if stock_tag else None,
    })

  return pd.DataFrame(rows)