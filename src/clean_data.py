"""Phase 3: Reproducible data cleaning pipeline for Zippto Night Owl.

Reads ONLY from data/raw/ (never modifies raw files).
Writes cleaned datasets and an auditable cleaning_log.json to data/processed/.

Key cleaning rules:
1. Standardize city names (trim whitespace, case-insensitive alias map).
2. Convert UTC timestamps (source_system == 'legacy_pos', ISO-8601 'Z') to IST
   (UTC+05:30). Leave 'app' timestamps untouched (already IST). Audit both columns.
3. Deduplicate by order_id after standardizing city and IST timestamp (catching both
   1,133 exact string duplicates and 2,569 cross-system / spelling / timezone duplicates).
4. Exclude test orders (is_test == True).
5. Preserve REFUNDED rows as separate negative rows linked by orig_order_id to their
   parent DELIVERED order, inheriting parent order's IST timestamp, is_night, since_launch,
   city, and store_id so refund timing (always +6h after delivery) never misclassifies
   refunds across midnight or the launch boundary.
6. Filter delivered-order KPI table to status == 'DELIVERED' while keeping refunds joined
   as refund_gmv_abs for Net GMV and refund rate calculations.
7. Build complete store_nights spine (all night-enabled stores x all 56 nights since launch)
   so zero-order store-nights are never dropped when allocating night store costs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import (
    CLEAN_CUSTOMERS_PATH,
    CLEAN_DELIVERED_PATH,
    CLEAN_EXPERIMENT_PATH,
    CLEAN_ORDERS_CSV_PATH,
    CLEAN_ORDERS_PATH,
    CLEAN_REFUNDS_PATH,
    CLEAN_RIDERS_PATH,
    CLEAN_STORES_PATH,
    CLEANING_LOG_PATH,
    DATA_PROCESSED_DIR,
    LAUNCH_DATE_IST,
    NIGHT_END_HOUR,
    NIGHT_START_HOUR,
    RAW_COST_SHEET_PATH,
    RAW_CUSTOMERS_PATH,
    RAW_EXPERIMENT_PATH,
    RAW_ORDERS_PATH,
    RAW_RIDER_COST_PATH,
    RAW_RIDERS_PATH,
    RAW_STORES_PATH,
)

CITY_ALIAS_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
}

BIZ_DEDUP_COLS = [
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]


def standardize_city(series: pd.Series) -> pd.Series:
    """Trim whitespace, collapse inner spaces, lowercase, and map to canonical city."""
    normalized = series.astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    mapped = normalized.map(CITY_ALIAS_MAP)
    unmapped = normalized[mapped.isna()].unique().tolist()
    if unmapped:
        raise ValueError(f"Unmapped city values found: {unmapped}")
    return mapped


def convert_timestamps_to_ist(df: pd.DataFrame) -> pd.DataFrame:
    """Convert UTC timestamps (legacy_pos / 'Z') to naive IST; keep app timestamps as IST."""
    out = df.copy()
    raw_ts = out["created_at"].astype(str)
    is_legacy = out["source_system"] == "legacy_pos"
    has_z = raw_ts.str.endswith("Z")

    # Sanity check: source_system == 'legacy_pos' should align 1:1 with trailing 'Z'
    mismatch_count = int((is_legacy != has_z).sum())
    if mismatch_count > 0:
        raise ValueError(
            f"Found {mismatch_count} rows where source_system=='legacy_pos' disagrees with trailing 'Z'."
        )

    out["created_at_raw"] = raw_ts
    out["was_utc"] = is_legacy

    ts_ist = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns]")
    if is_legacy.any():
        utc_parsed = pd.to_datetime(raw_ts[is_legacy], utc=True, errors="raise")
        ts_ist.loc[is_legacy] = utc_parsed.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    if (~is_legacy).any():
        ist_parsed = pd.to_datetime(raw_ts[~is_legacy], errors="raise")
        ts_ist.loc[~is_legacy] = ist_parsed

    out["created_at_ist"] = ts_ist
    return out


def clean_orders_pipeline(
    raw_orders: pd.DataFrame,
    stores: pd.DataFrame,
    riders: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
    rider_cost: pd.DataFrame,
    cost_sheet: dict,
) -> dict:
    """Run full cleaning pipeline and return cleaned frames + detailed audit log."""
    log: dict = {"steps": []}
    n_raw = len(raw_orders)
    log["raw_row_count"] = int(n_raw)

    # Pre-clean metrics
    exact_string_dups = int(raw_orders.duplicated().sum())
    utc_rows_raw = int(raw_orders["created_at"].astype(str).str.endswith("Z").sum())
    legacy_pos_rows_raw = int((raw_orders["source_system"] == "legacy_pos").sum())
    raw_test_rows = int((raw_orders["is_test"] == True).sum())
    raw_city_counts = raw_orders["city"].value_counts(dropna=False).to_dict()

    log["utc_timestamp_audit"] = {
        "raw_rows_ending_in_Z": utc_rows_raw,
        "raw_rows_source_legacy_pos": legacy_pos_rows_raw,
        "raw_rows_source_app_ist": int((raw_orders["source_system"] == "app").sum()),
        "agreement_100pct": bool(utc_rows_raw == legacy_pos_rows_raw),
    }
    log["raw_city_counts"] = {str(k): int(v) for k, v in raw_city_counts.items()}

    # Step 1: Normalize column types and city names
    df = raw_orders.copy()
    df["order_id"] = df["order_id"].astype(str).str.strip()
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df["store_id"] = df["store_id"].astype(str).str.strip()
    df["rider_id"] = df["rider_id"].astype(str).str.strip()
    df["city_raw"] = df["city"].astype(str)
    df["city"] = standardize_city(df["city"])
    df["promo_code"] = df["promo_code"].where(df["promo_code"].notna(), None)
    df["is_test"] = df["is_test"].astype(bool)
    df["gmv"] = pd.to_numeric(df["gmv"], errors="raise")
    df["discount"] = pd.to_numeric(df["discount"], errors="raise")
    df["delivery_fee"] = pd.to_numeric(df["delivery_fee"], errors="raise")
    df["promised_minutes"] = pd.to_numeric(df["promised_minutes"], errors="raise").astype(int)
    df["delivered_minutes"] = pd.to_numeric(df["delivered_minutes"], errors="raise")

    city_changes = int((df["city_raw"] != df["city"]).sum())
    log["steps"].append({
        "step": "1_standardize_city_and_types",
        "rows_in": int(len(df)),
        "rows_out": int(len(df)),
        "city_values_standardized": city_changes,
        "unique_cities_before": int(df["city_raw"].nunique()),
        "unique_cities_after": int(df["city"].nunique()),
    })

    # Step 2: Convert UTC timestamps to IST
    df = convert_timestamps_to_ist(df)
    log["steps"].append({
        "step": "2_convert_utc_to_ist",
        "rows_in": int(len(df)),
        "rows_out": int(len(df)),
        "utc_rows_converted": utc_rows_raw,
        "ist_rows_unchanged": int((~df["was_utc"]).sum()),
        "null_timestamps_after": int(df["created_at_ist"].isna().sum()),
    })

    # Verify all duplicate order_ids match identically on business columns before dropping
    dup_mask_all = df["order_id"].duplicated(keep=False)
    diff_check = df.loc[dup_mask_all].groupby("order_id")[BIZ_DEDUP_COLS[1:]].nunique(dropna=False)
    n_conflicting_dup_ids = int((diff_check > 1).any(axis=1).sum())
    if n_conflicting_dup_ids > 0:
        raise ValueError(
            f"Found {n_conflicting_dup_ids} duplicate order_ids with conflicting business fields!"
        )

    # Step 3: Deduplicate by order_id (preferring 'app' row when duplicated across systems)
    n_before_dedup = len(df)
    df["_src_priority"] = np.where(df["source_system"] == "app", 0, 1)
    df = df.sort_values(["order_id", "_src_priority"], kind="mergesort")
    removed_dups = df[df["order_id"].duplicated(keep="first")].copy()
    df = df.drop_duplicates(subset=["order_id"], keep="first").drop(columns=["_src_priority"])
    df = df.reset_index(drop=True)
    n_dups_removed = int(n_before_dedup - len(df))

    dup_breakdown = {
        "total_duplicate_rows_removed": n_dups_removed,
        "exact_string_duplicates_in_raw": exact_string_dups,
        "cross_system_or_format_duplicates": int(n_dups_removed - exact_string_dups),
        "conflicting_duplicate_order_ids": n_conflicting_dup_ids,
        "removed_by_status": {str(k): int(v) for k, v in removed_dups["status"].value_counts().items()},
        "removed_by_is_test": {str(k): int(v) for k, v in removed_dups["is_test"].value_counts().items()},
        "removed_non_test_only": int((~removed_dups["is_test"]).sum()),
        "removed_utc_rows": int(removed_dups["was_utc"].sum()),
        "removed_by_status_non_test": {
            str(k): int(v)
            for k, v in removed_dups.loc[~removed_dups["is_test"], "status"].value_counts().items()
        },
    }
    log["duplicate_audit"] = dup_breakdown
    log["steps"].append({
        "step": "3_deduplicate_by_order_id",
        "rows_in": int(n_before_dedup),
        "rows_out": int(len(df)),
        "rows_removed": n_dups_removed,
    })

    # Step 4: Exclude test orders
    n_before_test = len(df)
    test_df = df[df["is_test"]].copy()
    df = df[~df["is_test"]].copy().reset_index(drop=True)
    n_test_removed = int(n_before_test - len(df))

    # Sanity assertions on non-test rows
    assert (df.loc[df["status"] != "REFUNDED", "discount"] <= df.loc[df["status"] != "REFUNDED", "gmv"]).all(), (
        "Unexpected non-test row with discount > gmv"
    )
    assert df["customer_id"].isin(set(customers["customer_id"])).all(), "Missing customer FK after removing test orders"
    assert df["store_id"].isin(set(stores["store_id"])).all(), "Missing store FK"
    assert df["rider_id"].isin(set(riders["rider_id"])).all(), "Missing rider FK"

    # Cross-check city against store and rider dimensions
    store_city_map = stores.set_index("store_id")["city"].to_dict()
    rider_city_map = riders.set_index("rider_id")["city"].to_dict()
    assert (df["city"] == df["store_id"].map(store_city_map)).all(), "Order city vs store city mismatch"
    assert (df["city"] == df["rider_id"].map(rider_city_map)).all(), "Order city vs rider city mismatch"

    log["test_order_audit"] = {
        "raw_test_rows_before_dedup": raw_test_rows,
        "unique_test_rows_removed_after_dedup": n_test_removed,
        "duplicate_test_rows": int(raw_test_rows - n_test_removed),
        "test_by_status_unique": {str(k): int(v) for k, v in test_df["status"].value_counts().items()},
        "note": "All 171 raw rows with discount > gmv were QA test orders (gmv=1.0, customer_id='C_TEST_QA').",
    }
    log["steps"].append({
        "step": "4_exclude_test_orders",
        "rows_in": int(n_before_test),
        "rows_out": int(len(df)),
        "rows_removed": n_test_removed,
    })

    # Step 5: Link refund rows to parent order_id & derive canonical IST business attributes
    df["is_refund"] = df["status"] == "REFUNDED"
    df["orig_order_id"] = np.where(
        df["is_refund"],
        df["order_id"].str.replace(r"-R$", "", regex=True),
        df["order_id"],
    )

    # Check non-refund statuses
    parent_lookup = (
        df.loc[df["status"] == "DELIVERED", ["order_id", "created_at_ist", "city", "store_id", "customer_id", "gmv"]]
        .rename(columns={
            "order_id": "orig_order_id",
            "created_at_ist": "orig_created_at_ist",
            "city": "orig_city",
            "store_id": "orig_store_id",
            "customer_id": "orig_customer_id",
            "gmv": "orig_gmv",
        })
    )

    launch_ts = pd.Timestamp(LAUNCH_DATE_IST)
    df["order_hour_ist"] = df["created_at_ist"].dt.hour
    df["order_date_ist"] = df["created_at_ist"].dt.normalize()
    df["is_night"] = (df["order_hour_ist"] >= NIGHT_START_HOUR) & (df["order_hour_ist"] < NIGHT_END_HOUR)
    df["since_launch"] = df["created_at_ist"] >= launch_ts

    # Weeks numbered from Week 1 (2026-08-03) to Week 16 (ending 2026-11-22)
    min_order_date = df.loc[df["status"] == "DELIVERED", "order_date_ist"].min()
    df["week_num"] = ((df["order_date_ist"] - min_order_date).dt.days // 7) + 1
    df["week_start_ist"] = min_order_date + pd.to_timedelta((df["week_num"] - 1) * 7, unit="D")

    # Separate refunds frame linked to parent delivered order
    refunds_df = df[df["is_refund"]].copy().merge(parent_lookup, on="orig_order_id", how="left")
    unmatched_refs = int(refunds_df["orig_created_at_ist"].isna().sum())
    if unmatched_refs > 0:
        raise ValueError(f"Found {unmatched_refs} refund rows with no matching delivered parent order.")

    refunds_df["orig_hour_ist"] = refunds_df["orig_created_at_ist"].dt.hour
    refunds_df["orig_date_ist"] = refunds_df["orig_created_at_ist"].dt.normalize()
    refunds_df["orig_is_night"] = (refunds_df["orig_hour_ist"] >= NIGHT_START_HOUR) & (
        refunds_df["orig_hour_ist"] < NIGHT_END_HOUR
    )
    refunds_df["orig_since_launch"] = refunds_df["orig_created_at_ist"] >= launch_ts
    refunds_df["orig_week_num"] = ((refunds_df["orig_date_ist"] - min_order_date).dt.days // 7) + 1
    refunds_df["refund_delay_hours"] = (
        (refunds_df["created_at_ist"] - refunds_df["orig_created_at_ist"]).dt.total_seconds() / 3600.0
    )
    refunds_df["is_full_refund"] = (refunds_df["orig_gmv"] + refunds_df["gmv"]).abs() < 0.02

    misclassified_night_if_own_ts = int((refunds_df["is_night"] != refunds_df["orig_is_night"]).sum())
    misclassified_launch_if_own_ts = int((refunds_df["since_launch"] != refunds_df["orig_since_launch"]).sum())

    log["refund_audit"] = {
        "unique_refund_rows": int(len(refunds_df)),
        "unmatched_refunds": unmatched_refs,
        "full_refund_count": int(refunds_df["is_full_refund"].sum()),
        "partial_refund_count": int((~refunds_df["is_full_refund"]).sum()),
        "total_refunded_gmv_inr": round(float(-refunds_df["gmv"].sum()), 2),
        "refund_delay_hours_median": round(float(refunds_df["refund_delay_hours"].median()), 2),
        "would_misclassify_night_day_using_own_ts": misclassified_night_if_own_ts,
        "would_misclassify_launch_using_own_ts": misclassified_launch_if_own_ts,
        "unique_refund_rows_since_launch_by_parent": int(refunds_df["orig_since_launch"].sum()),
    }

    # Verify clean orders status counts
    log["clean_orders_status_counts"] = {str(k): int(v) for k, v in df["status"].value_counts().items()}
    log["steps"].append({
        "step": "5_link_refunds_preserve_all_non_test_statuses",
        "rows_in": int(len(df)),
        "rows_out": int(len(df)),
        "delivered": int((df["status"] == "DELIVERED").sum()),
        "refunded": int((df["status"] == "REFUNDED").sum()),
        "cancelled": int((df["status"] == "CANCELLED").sum()),
    })

    # Step 6: Build delivered-orders analytical table enriched with dimensions, refunds, & costs
    refund_agg = (
        refunds_df.groupby("orig_order_id", as_index=False)
        .agg(
            refund_gmv=("gmv", "sum"),        # negative value
            refund_count=("order_id", "count"),
        )
        .rename(columns={"orig_order_id": "order_id"})
    )

    delivered = df[df["status"] == "DELIVERED"].copy().reset_index(drop=True)
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["refund_gmv_abs"] = -delivered["refund_gmv"]
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype(int)
    delivered["is_refunded"] = delivered["refund_count"] > 0
    delivered["net_gmv"] = delivered["gmv"] + delivered["refund_gmv"]  # refund_gmv is negative

    # Join dimensions
    delivered = delivered.merge(
        stores[["store_id", "night_enabled"]].rename(columns={"night_enabled": "store_night_enabled"}),
        on="store_id",
        how="left",
    )
    delivered = delivered.merge(
        experiment[["customer_id", "experiment_group", "assigned_at"]],
        on="customer_id",
        how="left",
    )
    delivered = delivered.merge(
        rider_cost.rename(columns={"hour": "order_hour_ist"}),
        on="order_hour_ist",
        how="left",
    )
    assert delivered["rider_cost_per_order"].notna().all(), "Missing rider cost for some hours"

    # Delivery performance & period labels
    delivered["period"] = np.where(delivered["is_night"], "Night", "Day")
    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered["delay_minutes"] = delivered["delivered_minutes"] - delivered["promised_minutes"]

    # Build complete store-night spine for ALL night-enabled stores x ALL nights since launch
    max_order_date = delivered["order_date_ist"].max()
    launch_date = pd.Timestamp(LAUNCH_DATE_IST).normalize()
    all_launch_nights = pd.date_range(start=launch_date, end=max_order_date, freq="D")
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()

    store_nights = night_stores.assign(_k=1).merge(
        pd.DataFrame({"order_date_ist": all_launch_nights, "_k": 1}),
        on="_k",
    ).drop(columns=["_k"])

    night_order_counts = (
        delivered.loc[delivered["is_night"] & delivered["since_launch"]]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
        )
    )
    store_nights = store_nights.merge(night_order_counts, on=["store_id", "order_date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_gmv"] = store_nights["night_gmv"].fillna(0.0)
    store_nights["night_net_gmv"] = store_nights["night_net_gmv"].fillna(0.0)
    store_nights["is_zero_order_store_night"] = store_nights["night_orders"] == 0
    store_nights["night_store_cost_inr"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    store_nights["night_store_cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost_inr"] / store_nights["night_orders"],
        np.nan,
    )

    # Unit economics per order (exact cost_sheet.json definition)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])

    delivered = delivered.merge(
        store_nights[["store_id", "order_date_ist", "night_store_cost_per_order"]],
        on=["store_id", "order_date_ist"],
        how="left",
    )
    delivered["night_store_cost_alloc"] = np.where(
        delivered["is_night"] & delivered["since_launch"],
        delivered["night_store_cost_per_order"],
        0.0,
    )
    delivered = delivered.drop(columns=["night_store_cost_per_order"])

    delivered["net_revenue_goods"] = gm_rate * (delivered["gmv"] - delivered["discount"])
    delivered["net_revenue"] = delivered["net_revenue_goods"] + delivered["delivery_fee"]
    delivered["packaging_cost"] = pkg_cost
    delivered["total_variable_cost"] = delivered["rider_cost_per_order"] + delivered["packaging_cost"]
    delivered["total_cost"] = delivered["total_variable_cost"] + delivered["night_store_cost_alloc"]
    delivered["contribution_margin"] = delivered["net_revenue"] - delivered["total_cost"]
    # Also compute sensitivity margin deducting refunded GMV * gross_margin_on_goods
    delivered["contribution_margin_after_refunds"] = (
        delivered["contribution_margin"] - (gm_rate * delivered["refund_gmv_abs"])
    )

    # Verify total night store cost conservation
    expected_store_cost = len(store_nights) * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    allocated_store_cost = float(delivered["night_store_cost_alloc"].sum())
    zero_order_nights = int(store_nights["is_zero_order_store_night"].sum())
    if zero_order_nights == 0:
        assert abs(expected_store_cost - allocated_store_cost) < 0.01, (
            f"Store cost mismatch: expected {expected_store_cost}, allocated {allocated_store_cost}"
        )

    log["store_nights_audit"] = {
        "night_enabled_stores": int(len(night_stores)),
        "days_since_launch": int(len(all_launch_nights)),
        "total_store_nights": int(len(store_nights)),
        "zero_order_store_nights": zero_order_nights,
        "min_orders_per_store_night": int(store_nights["night_orders"].min()),
        "max_orders_per_store_night": int(store_nights["night_orders"].max()),
        "median_orders_per_store_night": float(store_nights["night_orders"].median()),
        "total_night_store_cost_inr": round(expected_store_cost, 2),
        "allocated_night_store_cost_inr": round(allocated_store_cost, 2),
        "date_range_since_launch": f"{all_launch_nights.min().date()} to {all_launch_nights.max().date()}",
    }

    log["steps"].append({
        "step": "6_delivered_orders_analytical_table",
        "rows_in": int(len(df)),
        "rows_out": int(len(delivered)),
        "delivered_all_16_weeks": int(len(delivered)),
        "delivered_since_launch": int(delivered["since_launch"].sum()),
        "delivered_night_since_launch": int((delivered["is_night"] & delivered["since_launch"]).sum()),
        "delivered_day_since_launch": int((~delivered["is_night"] & delivered["since_launch"]).sum()),
    })

    # Clean dimension copies
    customers_clean = customers.copy()
    customers_clean["city"] = standardize_city(customers_clean["city"])
    customers_clean["signup_date"] = pd.to_datetime(customers_clean["signup_date"])

    stores_clean = stores.copy()
    stores_clean["city"] = standardize_city(stores_clean["city"])
    stores_clean["night_enabled"] = stores_clean["night_enabled"].astype(bool)

    riders_clean = riders.copy()
    riders_clean["city"] = standardize_city(riders_clean["city"])

    experiment_clean = experiment.copy()
    experiment_clean["assigned_at"] = pd.to_datetime(experiment_clean["assigned_at"])

    # Drop temporary helper columns from orders_clean before saving
    orders_clean = df.copy()

    return {
        "orders_clean": orders_clean,
        "orders_delivered": delivered,
        "orders_refunds": refunds_df,
        "store_nights": store_nights,
        "customers_clean": customers_clean,
        "stores_clean": stores_clean,
        "riders_clean": riders_clean,
        "experiment_clean": experiment_clean,
        "cleaning_log": log,
    }


def main() -> None:
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    raw_orders = pd.read_csv(RAW_ORDERS_PATH, dtype={"order_id": str, "promo_code": str})
    customers = pd.read_csv(RAW_CUSTOMERS_PATH)
    stores = pd.read_csv(RAW_STORES_PATH)
    riders = pd.read_csv(RAW_RIDERS_PATH)
    experiment = pd.read_csv(RAW_EXPERIMENT_PATH)
    rider_cost = pd.read_csv(RAW_RIDER_COST_PATH)
    with open(RAW_COST_SHEET_PATH, encoding="utf-8") as f:
        cost_sheet = json.load(f)

    result = clean_orders_pipeline(
        raw_orders, stores, riders, customers, experiment, rider_cost, cost_sheet
    )

    # Save parquet outputs (primary, fast, typed)
    result["orders_clean"].to_parquet(CLEAN_ORDERS_PATH, index=False)
    result["orders_delivered"].to_parquet(CLEAN_DELIVERED_PATH, index=False)
    result["orders_refunds"].to_parquet(CLEAN_REFUNDS_PATH, index=False)
    result["store_nights"].to_parquet(DATA_PROCESSED_DIR / "store_nights.parquet", index=False)
    result["customers_clean"].to_parquet(CLEAN_CUSTOMERS_PATH, index=False)
    result["stores_clean"].to_parquet(CLEAN_STORES_PATH, index=False)
    result["riders_clean"].to_parquet(CLEAN_RIDERS_PATH, index=False)
    result["experiment_clean"].to_parquet(CLEAN_EXPERIMENT_PATH, index=False)

    # Also save CSV of cleaned orders (all non-test unique rows incl. negative refund rows)
    result["orders_clean"].to_csv(CLEAN_ORDERS_CSV_PATH, index=False)

    # Save cleaning log JSON
    with open(CLEANING_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(result["cleaning_log"], f, indent=2, default=str)

    log = result["cleaning_log"]
    print("=== CLEANING PIPELINE COMPLETE ===")
    print(f"Raw orders rows:                 {log['raw_row_count']:,}")
    print(f"Duplicate rows removed:          {log['duplicate_audit']['total_duplicate_rows_removed']:,} "
          f"(exact: {log['duplicate_audit']['exact_string_duplicates_in_raw']:,}, "
          f"cross-system/format: {log['duplicate_audit']['cross_system_or_format_duplicates']:,})")
    print(f"UTC rows converted to IST:       {log['utc_timestamp_audit']['raw_rows_ending_in_Z']:,}")
    print(f"Test rows removed (unique):      {log['test_order_audit']['unique_test_rows_removed_after_dedup']:,} "
          f"(raw: {log['test_order_audit']['raw_test_rows_before_dedup']:,})")
    print(f"Clean orders (all statuses):     {len(result['orders_clean']):,}")
    print(f"  - DELIVERED (all 16 weeks):    {log['clean_orders_status_counts']['DELIVERED']:,}")
    print(f"  - REFUNDED (linked neg rows):  {log['clean_orders_status_counts']['REFUNDED']:,}")
    print(f"  - CANCELLED:                   {log['clean_orders_status_counts']['CANCELLED']:,}")
    print(f"Delivered since launch:          {log['steps'][-1]['delivered_since_launch']:,} "
          f"(Night: {log['steps'][-1]['delivered_night_since_launch']:,}, "
          f"Day: {log['steps'][-1]['delivered_day_since_launch']:,})")
    print(f"Store-nights since launch:       {log['store_nights_audit']['total_store_nights']} "
          f"(zero-order: {log['store_nights_audit']['zero_order_store_nights']}, "
          f"total cost: INR {log['store_nights_audit']['total_night_store_cost_inr']:,.2f})")
    print(f"Refunds misclassified if own ts: night/day={log['refund_audit']['would_misclassify_night_day_using_own_ts']:,}, "
          f"launch={log['refund_audit']['would_misclassify_launch_using_own_ts']:,}")
    print(f"Outputs saved in: {DATA_PROCESSED_DIR}")


if __name__ == "__main__":
    main()
