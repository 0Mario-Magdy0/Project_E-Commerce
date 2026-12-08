from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from src import pipeline
from src.load.db import execute_sql_file, get_engine
from src.load.products import load_external_products
from src.quality.checks import run_quality_checks

default_args = {
    "owner": "haneen",
    "depends_on_past": False,
    "start_date": datetime(2026, 1, 1),
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def run_load_dimensions() -> None:
    execute_sql_file(get_engine(), "/opt/airflow/sql/load_dimensions.sql")


def run_load_sales() -> None:
    execute_sql_file(get_engine(), "/opt/airflow/sql/load_sales.sql")


def load_products() -> None:
    load_external_products(get_engine())


def dq_gate() -> None:
    run_quality_checks(get_engine())


with DAG(
    dag_id="ecommerce_dw_pipeline",
    default_args=default_args,
    description="End-to-End E-Commerce Data Warehouse Pipeline",
    schedule="@daily",
    catchup=False,
    tags=["ecommerce", "etl"],
) as dag:

    extract = PythonOperator(task_id="extract_data", python_callable=pipeline.extract_task)
    validate = PythonOperator(task_id="validate_data", python_callable=pipeline.validate_task)
    transform = PythonOperator(task_id="transform_data", python_callable=pipeline.transform_task)
    truncate = PythonOperator(task_id="truncate_stg_sales", python_callable=pipeline.truncate_task)
    load = PythonOperator(task_id="load_to_staging", python_callable=pipeline.load_task)
    external_products = PythonOperator(
        task_id="load_external_products", python_callable=load_products
    )
    dims = PythonOperator(task_id="load_dimensions", python_callable=run_load_dimensions)
    sales = PythonOperator(task_id="load_sales", python_callable=run_load_sales)
    dq = PythonOperator(task_id="data_quality_check", python_callable=dq_gate)

    (
        extract
        >> validate
        >> transform
        >> truncate
        >> load
        >> dims
        >> external_products
        >> sales
        >> dq
    )
