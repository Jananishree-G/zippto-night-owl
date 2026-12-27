"""Project-wide paths and business definitions for Zippto Night Owl analysis."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Raw input files (read-only — never modified)
RAW_ORDERS_PATH = DATA_RAW_DIR / "orders.csv"
RAW_CUSTOMERS_PATH = DATA_RAW_DIR / "customers.csv"
RAW_STORES_PATH = DATA_RAW_DIR / "stores.csv"
RAW_RIDERS_PATH = DATA_RAW_DIR / "riders.csv"
RAW_EXPERIMENT_PATH = DATA_RAW_DIR / "experiment_assignment.csv"
RAW_COST_SHEET_PATH = DATA_RAW_DIR / "cost_sheet.json"
RAW_RIDER_COST_PATH = DATA_RAW_DIR / "cost_rider_by_hour.csv"

# Processed outputs
DB_PATH = DATA_PROCESSED_DIR / "zippto_night_owl.duckdb"
CLEAN_ORDERS_PATH = DATA_PROCESSED_DIR / "orders_clean.parquet"
CLEAN_ORDERS_CSV_PATH = DATA_PROCESSED_DIR / "orders_clean.csv"
CLEAN_DELIVERED_PATH = DATA_PROCESSED_DIR / "orders_delivered.parquet"
CLEAN_REFUNDS_PATH = DATA_PROCESSED_DIR / "orders_refunds.parquet"
CLEAN_CUSTOMERS_PATH = DATA_PROCESSED_DIR / "customers_clean.parquet"
CLEAN_STORES_PATH = DATA_PROCESSED_DIR / "stores_clean.parquet"
CLEAN_RIDERS_PATH = DATA_PROCESSED_DIR / "riders_clean.parquet"
CLEAN_EXPERIMENT_PATH = DATA_PROCESSED_DIR / "experiment_assignment_clean.parquet"
CLEANING_LOG_PATH = DATA_PROCESSED_DIR / "cleaning_log.json"

# Business definitions (from data/raw/questions.md)
IST_OFFSET_HOURS = 5
IST_OFFSET_MINUTES = 30
LAUNCH_DATE_IST = "2026-09-28 00:00:00"
NIGHT_START_HOUR = 0   # inclusive (00:00 IST)
NIGHT_END_HOUR = 4     # exclusive (up to 03:59:59 IST)
