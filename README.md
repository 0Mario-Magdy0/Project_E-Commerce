# E-Commerce Data Integration and Analytics Pipeline

An automated, end-to-end ETL pipeline that ingests e-commerce data, cleans and validates it with Pandas, loads it into an Oracle **Star Schema** data warehouse, and exposes analytical SQL views. The pipeline is orchestrated by Apache Airflow and packaged with Docker.

## 1. Project Overview

| Item | Description |
|---|---|
| Sources | REST API, web scraping, CSV/JSON files |
| Cleaning | Python / Pandas |
| Warehouse | Oracle Database (Star Schema) |
| Orchestration | Apache Airflow (Extract → Validate → Transform → Load → Quality Check) |
| Packaging | Docker / Docker Compose |
| CI/CD | GitHub Actions |
| Main dataset | Superstore Sales (`train.csv`, 9,800 rows) |

Out of scope: front-end dashboard.

## 2. Team and Responsibilities

| Member | Role |
|---|---|
| Ahmed | Data ingestion and coordination |
| Roberto | Data transformation and quality |
| Mario | Database architecture and modeling (Star Schema, SQL scripts, indexes, views) |
| Haneen | Airflow, Docker, CI/CD |

## 3. Architecture

```
Sources (CSV / API / Scraping)
        │
        ▼
  Extract  →  Validate  →  Transform (Pandas)
                                  │
                     clean rows   │   rejected rows
                                  ▼          ▼
                            STG_SALES   REJECTED_RECORDS
                                  │
                                  ▼
                 load_dimensions.sql  →  load_sales.sql
                                  │
                                  ▼
              DIM_CUSTOMER / DIM_PRODUCT / DIM_GEOGRAPHY / DIM_DATE
                                  +
                              FACT_SALES
                                  │
                                  ▼
                   Analytical views  +  Data quality checks
```

## 4. Repository Structure

```
.
├── .github/workflows/ci.yml    # CI: flake8 + pytest + Docker build/push
├── dags/ecommerce_etl_dag.py   # Airflow DAG
├── sql/                        # All database scripts (see Section 6)
├── src/
│   ├── config.py               # Env vars + Oracle URL builder
│   ├── logger.py               # Shared logging setup
│   ├── pipeline.py             # Functions used by the Airflow tasks
│   ├── extract/                # Ingestion code (files, API, scraping)
│   ├── validate/               # Schema checks + business rules / rejection split
│   ├── transform/              # Postal code normalization + STG contract
│   ├── load/                   # Staging loader, SQL runner, external products
│   └── quality/                # Data quality gate (VW_DQ_CHECKS)
├── scripts/
│   ├── etl_to_staging.py       # Run the ETL without Airflow
│   └── generate_mock_data.py   # Mock dataset generator
├── tests/                      # pytest unit tests
├── data/raw/train.csv          # Raw Superstore dataset
├── docs/                       # Diagrams and screenshots
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## 5. Database Design

The warehouse is built on Oracle and follows a **Star Schema**: one fact table surrounded by dimension tables. A staging layer sits in front of it.

### 5.1 Layers

| Layer | Tables | Purpose |
|---|---|---|
| Staging | `STG_SALES`, `REJECTED_RECORDS` | Landing area for cleaned rows and a log of rejected rows |
| Dimensions | `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_GEOGRAPHY`, `DIM_DATE` | Descriptive attributes |
| Fact | `FACT_SALES` | Sales measures, one row per source `row_id` |

`DIM_GEOGRAPHY` is an extra dimension beyond the four listed in the project scope. It was separated from the customer to avoid repeating country, state, city and postal code on every row and to allow regional analysis.

![ERD](docs/Relational_1.png)

### 5.2 Staging table: `STG_SALES`

This table is the **fixed contract** between the transformation step and the database. Any source must be mapped to these columns.

| Column | Notes |
|---|---|
| row_id | Unique row identifier (becomes the key of the fact table) |
| order_id | Business order number |
| order_date, ship_date | Dates |
| ship_mode | Shipping method |
| customer_id, customer_name, segment | Customer attributes |
| country, city, state, postal_code, region | Location attributes (`postal_code` is text, 5 characters, to keep leading zeros) |
| product_id, category, sub_category, product_name | Product attributes |
| sales | Sales amount |

Optional columns exist for sources that provide them: `quantity`, `discount_rate` (0 to 1), `profit`.

`REJECTED_RECORDS` stores `source_name`, `record_data` (the rejected row as JSON in a CLOB), `reason` and `rejected_at`.

### 5.3 Star Schema

- **FACT_SALES**: grain is one row per `row_id`. It holds foreign keys to the four dimensions and the sales measure. Both `order_date_key` and `ship_date_key` reference `DIM_DATE` (a role-playing dimension).
- **DIM_CUSTOMER**, **DIM_PRODUCT**, **DIM_GEOGRAPHY**, **DIM_DATE**: each has a surrogate primary key plus a UNIQUE business key.

### 5.4 Design decisions

| Decision | Reason |
|---|---|
| Surrogate keys plus UNIQUE business keys | Stable joins and protection against duplicate dimension members |
| Unknown member (`-1`) in every dimension | Rows with missing attributes never break foreign keys |
| `MERGE` statements for all loads | Loads are idempotent: re-running the pipeline does not create duplicates |
| Postal code stored as text | Preserves leading zeros (e.g. `05401`) |
| `DIM_DATE` seeded for 2010–2030 | Covers all order and ship dates in the data with room to spare |
| Oracle reserved words avoided | Columns such as `year_num` and `month_num` are used instead of `year`, `month` |

### 5.5 Indexes

Indexes are created in `sql/create_indexes.sql` on the fact table foreign keys and on the columns used by the analytical views, so joins and aggregations stay fast.

### 5.6 Analytical views

| View | Answers |
|---|---|
| `vw_daily_sales` | Sales per day |
| `vw_monthly_revenue` | Revenue per year and month |
| `vw_sales_by_category` | Sales by category and sub-category |
| `vw_top_products` | Best-selling products |
| `vw_customer_value` | Value per customer |
| `vw_sales_by_region` | Sales by region |
| `vw_shipping_performance` | Shipping time by ship mode |

### 5.7 Data quality checks

The view `vw_dq_checks` runs 10 checks. Each returns `CHECK_NAME`, `FAILED_ROWS` and `STATUS` (`PASS` or `FAIL`).

| # | Check |
|---|---|
| 1 | orphan_customer_fk |
| 2 | orphan_product_fk |
| 3 | orphan_geography_fk |
| 4 | orphan_date_fk |
| 5 | duplicate_row_id |
| 6 | negative_or_null_sales |
| 7 | ship_date_before_order_date |
| 8 | staging_rows_missing_in_fact |
| 9 | unknown_keys_over_5pct |
| 10 | fact_table_empty |

The pipeline's final task fails if this query returns any row:

```sql
SELECT check_name, failed_rows FROM vw_dq_checks WHERE status = 'FAIL';
```

## 6. SQL Scripts

All scripts are in `sql/`.

| File | Run | Purpose |
|---|---|---|
| `drop_all.sql` | Optional | Removes all objects for a clean rebuild |
| `create_staging.sql` | Once | Staging tables and `VW_STG_SALES_CLEAN` |
| `create_warehouse.sql` | Once | Dimensions and fact table |
| `seed_data.sql` | Once | `DIM_DATE` rows and the Unknown (-1) members |
| `create_indexes.sql` | Once | Indexes |
| `create_views.sql` | Once | The 7 analytical views |
| `quality_checks.sql` | Once | `vw_dq_checks` |
| `load_dimensions.sql` | Every run | `MERGE` into the three dimensions |
| `load_sales.sql` | Every run | `MERGE` into `FACT_SALES` |

**One-time setup order:** `drop_all` (optional) → `create_staging` → `create_warehouse` → `seed_data` → `create_indexes` → `create_views` → `quality_checks`.

**Every pipeline run:** load `STG_SALES` → `load_dimensions.sql` → `load_sales.sql` → quality check.

## 7. Pipeline (Airflow DAG)

DAG id: `ecommerce_dw_pipeline` (daily, no catch-up, 1 retry with a 5-minute delay).

| Task | What it does |
|---|---|
| `extract_data` | Reads the raw CSV and validates the schema |
| `validate_data` | Coerces types, applies the business rules and splits valid vs rejected rows |
| `transform_data` | Normalises the postal code and maps rows to the `STG_SALES` contract |
| `truncate_stg_sales` | Empties `STG_SALES` and `REJECTED_RECORDS` |
| `load_to_staging` | Loads the cleaned rows into `STG_SALES` and the rejections into `REJECTED_RECORDS` |
| `load_dimensions` | Runs `sql/load_dimensions.sql` |
| `load_external_products` | Best-effort merge of REST API + scraped products into `DIM_PRODUCT` |
| `load_sales` | Runs `sql/load_sales.sql` |
| `data_quality_check` | Fails the run if any check in `vw_dq_checks` is `FAIL` |

### Cleaning rules and rejection reasons

| Reason code | Meaning |
|---|---|
| MISSING_REQUIRED_FIELD | `order_id`, `customer_id`, `product_id` or `sales` is empty |
| INVALID_DATE_FORMAT | Order or ship date cannot be parsed (`dd/mm/yyyy`) |
| SHIP_DATE_BEFORE_ORDER_DATE | Ship date earlier than order date |
| INVALID_OR_NON_POSITIVE_SALES | Sales is missing, not numeric, or ≤ 0 |
| DUPLICATE_LOGICAL_RECORD | Same record repeated under a different `row_id` |

## 8. Setup and Run

### 8.1 Configuration (environment variables)

Secrets are never committed. Create a local `.env` file (see `.env.example`):

```
DB_USER=ecom
DB_PASSWORD=<your password>
DB_HOST=<database host>
DB_PORT=1521
DB_SERVICE=XEPDB1
DB_DSN=<host>:1521/XEPDB1
```

### 8.2 Create the database objects

1. Connect to Oracle (service `XEPDB1`) as user `ecom` in SQL Developer.
2. Run the one-time scripts from `sql/` in the order given in Section 6.

### 8.3 Run the pipeline with Docker

```
docker compose up -d --build
```

Open `http://localhost:8080`, log in with **admin / admin**, and trigger the DAG `ecommerce_dw_pipeline`.

The first startup also starts an Oracle XE container (`gvenzl/oracle-xe`) with user `ecom` / password `ecom` and service `XEPDB1`. Airflow is configured to wait until the database is healthy before starting.

> Before the first DAG run, create the database objects once (Section 6). From the Airflow container:
>
> ```
> docker compose exec airflow python -c "from src.load.db import get_engine, execute_sql_file; e=get_engine(); [execute_sql_file(e, f'/opt/airflow/sql/{s}') for s in ['create_staging.sql','create_warehouse.sql','seed_data.sql','create_indexes.sql','create_views.sql','quality_checks.sql']]"
> ```

### 8.4 Run the ETL step on its own (without Docker)

```
pip install -r requirements.txt
# set DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, DB_SERVICE and INPUT_CSV_PATH (or use a .env file), then:
python scripts/etl_to_staging.py
```

Then run `load_dimensions.sql`, `load_sales.sql`, and `SELECT * FROM vw_dq_checks;` in SQL Developer.

### 8.5 Run the tests

```
pip install -r requirements-dev.txt
pytest tests -v
flake8 src scripts tests dags --count --select=E9,F63,F7,F82 --show-source --statistics
```

## 9. Data Load Verification

The ETL was run end-to-end on the Superstore dataset (`train.csv`, 9,800 source rows).

| Table | Rows | Notes |
|---|---|---|
| STG_SALES | 9,799 | Clean rows loaded by the Pandas ETL |
| REJECTED_RECORDS | 1 | Reason: `DUPLICATE_LOGICAL_RECORD` (same order repeated under a different `row_id`) |
| DIM_CUSTOMER | 794 | 793 customers + 1 Unknown member (-1) |
| DIM_PRODUCT | 1,862 | 1,861 products + 1 Unknown member (-1) |
| DIM_GEOGRAPHY | 629 | 628 locations + 1 Unknown member (-1) |
| DIM_DATE | 7,671 | 2010-01-01 to 2030-12-31 + 1 Unknown member (-1) |
| FACT_SALES | 9,799 | One row per `row_id`, equal to STG_SALES |

Reconciliation: `STG_SALES (9,799) + REJECTED_RECORDS (1) = 9,800` source rows, so no row was lost.

Clean data rate: 9,799 / 9,800 = **99.99%** (target ≥ 95%).

All 10 checks in `vw_dq_checks` return **PASS** with 0 failed rows.

![Row counts](docs/check_data.png)
![Data quality checks](docs/dq_checks.png)

## 10. Performance

Measured in Oracle SQL Developer on the loaded dataset. Elapsed time includes fetching the rows to the client.

| View | Rows returned | Elapsed time |
|---|---|---|
| vw_monthly_revenue | 48 | 0.015 s |
| vw_top_products | 50 | 0.014 s |
| vw_sales_by_category | 17 | 0.049 s |

All queries run in well under one second, meeting the project KPI.

![Explain plan](docs/explain_plan.png)

## 11. KPIs

| KPI | Target | Status |
|---|---|---|
| Clean data rate | ≥ 95% | 99.99% (measured) |
| View query time | < 1 second | ≤ 0.049 s (measured) |
| Duplicates and missing foreign keys | Zero unhandled | 0 failed rows in all 10 checks (measured) |
| Scheduled DAG runs | 100% successful | TODO: measure after the Airflow runs |

## 12. Supporting New Data Sources

The database is not tied to one dataset. `STG_SALES` is a fixed contract, so a new source only needs to be mapped to its columns in the transformation step.

Rules for adding a source:

1. Map the source columns to the `STG_SALES` columns (Section 5.2). Keep the mapping in a config file, not hard-coded.
2. Generate a **globally unique `row_id`** for every row. `row_id` is the unique key of `FACT_SALES`, so two sources must never reuse the same value.
3. Send rows that fail validation to `REJECTED_RECORDS` with a clear reason and the `source_name`.
4. Do not change the SQL scripts. Dimensions are loaded by `MERGE`, so new customers, products and locations are added automatically.

## 13. Known Limitations and Next Steps

- `MERGE` adds and updates rows but never deletes. A row that disappears from staging stays in `FACT_SALES`. This happened once during testing (a duplicate row from an earlier load) and was removed manually. A planned check will flag any fact row that is missing from staging.
- The Superstore data has no quantity, discount or profit, so those optional columns stay empty.
- REST API and web scraping products are now merged into `DIM_PRODUCT` as a best-effort enrichment step (`load_external_products`). If an external source is unreachable it is logged as a warning and does not fail the pipeline.
- Airflow, Docker and CI screenshots still need to be captured for the final presentation.
