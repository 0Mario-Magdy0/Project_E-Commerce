from src.extract import extract_from_file, extract_products_from_api, scrape_products

df_file = extract_from_file("train.csv")
df_api = extract_products_from_api()
df_web = scrape_products()

print("File:", df_file.shape)
print("API:", df_api.shape)
print("Web:", df_web.shape)