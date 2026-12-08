from pathlib import Path

import pandas as pd


def extract_from_file(file_path: str) -> pd.DataFrame:
    """Read a CSV file into a pandas DataFrame."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    df = pd.read_csv(path)
    print(
        f"[File Extractor] Loaded {path.name}: "
        f"{len(df)} rows, {len(df.columns)} columns"
    )
    return df
