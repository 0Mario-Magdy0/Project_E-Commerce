import pandas as pd
from sqlalchemy import text

from src.config import get_input_path, get_intermediate_dir
from src.extract import extract_from_file
from src.load.db import get_engine, load_to_staging
from src.logger import get_logger
from src.transform.clean import transform_sales
from src.validate.validators import validate_and_split, validate_schema

log = get_logger("pipeline")


def _path(name: str):
    return get_intermediate_dir() / name


def extract_task() -> None:
    df = extract_from_file(get_input_path())
    validate_schema(df)
    df.to_pickle(_path("extracted.pkl"))
    log.info("Extracted %s rows", len(df))


def validate_task() -> None:
    df = pd.read_pickle(_path("extracted.pkl"))
    clean, rejected = validate_and_split(df)
    clean.to_pickle(_path("validated.pkl"))
    rejected.to_pickle(_path("rejected.pkl"))
    log.info("Validated: valid=%s rejected=%s", len(clean), len(rejected))


def transform_task() -> None:
    clean = pd.read_pickle(_path("validated.pkl"))
    out = transform_sales(clean)
    out.to_pickle(_path("transformed.pkl"))
    log.info("Transformed %s rows", len(out))


def truncate_task() -> None:
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE TABLE stg_sales"))
        conn.execute(text("TRUNCATE TABLE rejected_records"))


def load_task() -> None:
    clean = pd.read_pickle(_path("transformed.pkl"))
    rejected = pd.read_pickle(_path("rejected.pkl"))
    load_to_staging(clean, rejected, get_engine())
    log.info(
        "Loaded STG_SALES=%s, REJECTED_RECORDS=%s", len(clean), len(rejected)
    )
