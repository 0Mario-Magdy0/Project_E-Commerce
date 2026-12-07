from pathlib import Path
from arabic_reshaper import reshape
from bidi.algorithm import get_display
import pandas as pd


def ar(text: str) -> str:
  return get_display(reshape(text))


def extract_from_file(file_path: str) -> pd.DataFrame:
  """Extract data from a CSV file into a pandas DataFrame."""
  path = Path(file_path)

  if not path.exists():
    raise FileNotFoundError(ar(f"الملف غير موجود في المسار: {path}"))

  df = pd.read_csv(path)
  msg = (
      f"[File Extractor] تم تحميل الملف بنجاح: {path.name} | عدد الصفوف:"
      f" {len(df)} | عدد الأعمدة: {len(df.columns)}"
  )
  print(ar(msg))
  return df


if __name__ == "__main__":
  sample_df = extract_from_file("train.csv")
  print(sample_df.head(3))