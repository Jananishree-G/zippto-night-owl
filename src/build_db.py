"""Phase 4a: Build the DuckDB analytical database from raw and processed datasets.

Loads both untouched raw tables (for QA / Q10 / Q11) and cleaned analytical tables
into data/processed/zippto_night_owl.duckdb.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import (
    CLEAN_CUSTOMERS_PATH,
    CLEAN_DELIVERED_PATH,
    CLEAN_EXPERIMENT_PATH,
    CLEAN_ORDERS_PATH,
    CLEAN_REFUNDS_PATH,
    CLEAN_RIDERS_PATH,
    CLEAN_STORES_PATH,
    DATA_PROCESSED_DIR,
    DB_PATH,
    RAW_COST_SHEET_PATH,
    RAW_ORDERS_PATH,
    RAW_RIDER_COST_PATH,
)


def main() -> None:
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    with open(RAW_COST_SHEET_PATH, encoding="utf-8") as f:
        cost_sheet = json.load(f)

    con = duckdb.connect(str(DB_PATH))

    # Load raw orders directly (for pure-SQL Q10 / Q11 / audit queries)
    raw_orders = pd.read_csv(RAW_ORDERS_PATH, dtype={"order_id": str, "promo_code": str})
    raw_orders["promo_code"] = raw_orders["promo_code"].where(raw_orders["promo_code"].notna(), None)
    con.register("df_raw_orders", raw_orders)
    con.execute("CREATE TABLE raw_orders AS SELECT * FROM df_raw_orders")
    con.unregister("df_raw_orders")

    # Load cleaned parquet tables
    table_files = {
        "orders_clean": CLEAN_ORDERS_PATH,
        "orders_delivered": CLEAN_DELIVERED_PATH,
        "orders_refunds": CLEAN_REFUNDS_PATH,
        "store_nights": DATA_PROCESSED_DIR / "store_nights.parquet",
        "customers": CLEAN_CUSTOMERS_PATH,
        "stores": CLEAN_STORES_PATH,
        "riders": CLEAN_RIDERS_PATH,
        "experiment_assignment": CLEAN_EXPERIMENT_PATH,
    }
    for tbl, path in table_files.items():
        sql_path = str(path).replace("\\", "/")
        con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM read_parquet('{sql_path}')")

    # Load rider cost & cost sheet params
    rider_cost_path = str(RAW_RIDER_COST_PATH).replace("\\", "/")
    con.execute(f"CREATE TABLE cost_rider_by_hour AS SELECT * FROM read_csv_auto('{rider_cost_path}')")

    params_df = pd.DataFrame([{
        "gross_margin_on_goods": float(cost_sheet["gross_margin_on_goods"]),
        "packaging_cost_per_order": float(cost_sheet["packaging_cost_per_order"]),
        "night_store_cost_per_store_per_night_inr": float(cost_sheet["night_store_cost_per_store_per_night_inr"]),
    }])
    con.register("df_params", params_df)
    con.execute("CREATE TABLE cost_params AS SELECT * FROM df_params")
    con.unregister("df_params")

    # Verify table row counts
    tables = con.execute("SHOW TABLES").fetchall()
    print(f"Built DuckDB database: {DB_PATH}")
    for (tbl_name,) in tables:
        cnt = con.execute(f"SELECT COUNT(*) FROM {tbl_name}").fetchone()[0]
        print(f"  - {tbl_name:<25s}: {cnt:>9,} rows")

    con.close()


if __name__ == "__main__":
    main()
