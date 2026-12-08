import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def get_input_path() -> str:
    return os.getenv("INPUT_CSV_PATH", str(BASE_DIR / "data" / "raw" / "train.csv"))


def get_intermediate_dir() -> Path:
    path = Path(os.getenv("INTERMEDIATE_DIR", str(BASE_DIR / "data" / "intermediate")))
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_url():
    """Build an Oracle SQLAlchemy URL from either DB_HOST/DB_PORT/DB_SERVICE or DB_DSN."""
    from sqlalchemy.engine import URL

    user = os.environ["DB_USER"]
    password = os.environ["DB_PASSWORD"]

    host = os.getenv("DB_HOST")
    if host:
        return URL.create(
            "oracle+oracledb",
            username=user,
            password=password,
            host=host,
            port=int(os.getenv("DB_PORT", "1521")),
            query={"service_name": os.getenv("DB_SERVICE", "XEPDB1")},
        )

    dsn = os.getenv("DB_DSN")
    if not dsn:
        raise RuntimeError("Set DB_HOST/DB_PORT/DB_SERVICE or DB_DSN")

    dsn_host, _, rest = dsn.partition(":")
    dsn_port, _, service = rest.partition("/")
    return URL.create(
        "oracle+oracledb",
        username=user,
        password=password,
        host=dsn_host,
        port=int(dsn_port or 1521),
        query={"service_name": service or "XEPDB1"},
    )
