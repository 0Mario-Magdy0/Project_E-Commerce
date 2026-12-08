from sqlalchemy import text

from src.logger import get_logger

log = get_logger("quality")


def run_quality_checks(engine) -> None:
    with engine.connect() as conn:
        failed = conn.execute(
            text("SELECT check_name, failed_rows FROM vw_dq_checks WHERE status = 'FAIL'")
        ).fetchall()

    if failed:
        details = ", ".join(f"{name}={rows}" for name, rows in failed)
        raise ValueError(f"Data quality checks failed: {details}")

    log.info("All data quality checks passed")
