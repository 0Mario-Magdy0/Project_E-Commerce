"""Run the full ETL (extract -> validate -> transform -> load) without Airflow."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_input_path  # noqa: E402
from src.extract import extract_from_file  # noqa: E402
from src.load.db import get_engine, load_to_staging  # noqa: E402
from src.logger import get_logger  # noqa: E402
from src.transform.clean import transform_sales  # noqa: E402
from src.validate.validators import validate_and_split, validate_schema  # noqa: E402

log = get_logger("run_etl")


def main() -> int:
    df = extract_from_file(get_input_path())
    validate_schema(df)
    clean, rejected = validate_and_split(df)
    transformed = transform_sales(clean)
    load_to_staging(transformed, rejected, get_engine())
    log.info("Done: STG_SALES=%s REJECTED=%s", len(transformed), len(rejected))
    return 0


if __name__ == "__main__":
    sys.exit(main())
