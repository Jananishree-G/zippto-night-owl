"""Phase 1: Forensic audit of all raw files in data/raw/.

Never modifies raw data. Writes structured audit summary to outputs/raw_audit.json
and prints a concise human-readable summary.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import (
    OUTPUTS_DIR,
    RAW_COST_SHEET_PATH,
    RAW_CUSTOMERS_PATH,
    RAW_EXPERIMENT_PATH,
    RAW_ORDERS_PATH,
    RAW_RIDER_COST_PATH,
    RAW_RIDERS_PATH,
    RAW_STORES_PATH,
)


def summarize_table(name: str, df: pd.DataFrame) -> dict:
    return {
        "name": name,
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "missing_counts": {c: int(df[c].isna().sum()) for c in df.columns},
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "nunique": {c: int(df[c].nunique(dropna=True)) for c in df.columns},
    }


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(RAW_ORDERS_PATH, dtype={"order_id": str, "promo_code": str})
    customers = pd.read_csv(RAW_CUSTOMERS_PATH)
    stores = pd.read_csv(RAW_STORES_PATH)
    riders = pd.read_csv(RAW_RIDERS_PATH)
    exp = pd.read_csv(RAW_EXPERIMENT_PATH)
    rider_cost = pd.read_csv(RAW_RIDER_COST_PATH)
    with open(RAW_COST_SHEET_PATH, encoding="utf-8") as f:
        cost_sheet = json.load(f)

    audit: dict = {
        "tables": {
            "orders": summarize_table("orders", orders),
            "customers": summarize_table("customers", customers),
            "stores": summarize_table("stores", stores),
            "riders": summarize_table("riders", riders),
            "experiment_assignment": summarize_table("experiment_assignment", exp),
            "cost_rider_by_hour": summarize_table("cost_rider_by_hour", rider_cost),
        },
        "cost_sheet": cost_sheet,
    }

    # --- Orders deep checks ---
    audit["orders_checks"] = {
        "status_counts": orders["status"].value_counts(dropna=False).to_dict(),
        "source_system_counts": orders["source_system"].value_counts(dropna=False).to_dict(),
        "is_test_counts": {str(k): int(v) for k, v in orders["is_test"].value_counts(dropna=False).items()},
        "city_raw_counts": orders["city"].value_counts(dropna=False).to_dict(),
        "promo_code_counts": {str(k): int(v) for k, v in orders["promo_code"].value_counts(dropna=False).items()},
        "promised_minutes_counts": {str(k): int(v) for k, v in orders["promised_minutes"].value_counts(dropna=False).items()},
        "delivery_fee_counts": {str(k): int(v) for k, v in orders["delivery_fee"].value_counts(dropna=False).items()},
        "exact_dup_all_cols": int(orders.duplicated().sum()),
        "dup_order_id_all": int(orders["order_id"].duplicated().sum()),
        "dup_order_id_keep_false": int(orders["order_id"].duplicated(keep=False).sum()),
    }

    # Check whether duplicate order_ids have identical row content
    dup_ids = orders.loc[orders["order_id"].duplicated(keep=False), "order_id"].unique()
    dup_df = orders[orders["order_id"].isin(dup_ids)]
    n_diff_within_id = 0
    sample_diffs = []
    if len(dup_ids) > 0:
        nunique_per_id = dup_df.groupby("order_id").nunique(dropna=False)
        diff_mask = (nunique_per_id > 1).any(axis=1)
        n_diff_within_id = int(diff_mask.sum())
        if n_diff_within_id > 0:
            sample_ids = diff_mask[diff_mask].index[:3].tolist()
            sample_diffs = dup_df[dup_df["order_id"].isin(sample_ids)].to_dict(orient="records")

    audit["orders_checks"]["duplicate_id_analysis"] = {
        "unique_order_ids_with_dups": int(len(dup_ids)),
        "rows_in_dup_ids": int(len(dup_df)),
        "dup_ids_with_differing_fields": n_diff_within_id,
        "sample_diffs": sample_diffs,
        "dup_by_status": dup_df.loc[dup_df["order_id"].duplicated(keep="first"), "status"].value_counts(dropna=False).to_dict(),
        "dup_by_is_test": {
            str(k): int(v)
            for k, v in dup_df.loc[dup_df["order_id"].duplicated(keep="first"), "is_test"].value_counts(dropna=False).items()
        },
        "dup_by_source_system": dup_df.loc[dup_df["order_id"].duplicated(keep="first"), "source_system"].value_counts(dropna=False).to_dict(),
    }

    # Check timestamp conventions: 'Z' suffix vs source_system
    created_str = orders["created_at"].astype(str)
    has_z = created_str.str.endswith("Z")
    has_t = created_str.str.contains("T", regex=False)
    has_plus = created_str.str.contains("+", regex=False)
    crosstab_ts = pd.crosstab(
        orders["source_system"].fillna("<NA>"),
        pd.Series(
            has_z.map({True: "ends_with_Z", False: "no_Z"})
            + "|"
            + has_t.map({True: "has_T", False: "no_T"})
            + "|"
            + has_plus.map({True: "has_plus", False: "no_plus"}),
            name="ts_format",
        ),
        margins=True,
    )
    audit["orders_checks"]["timestamp_format_crosstab"] = crosstab_ts.to_dict()
    audit["orders_checks"]["rows_ending_in_Z"] = int(has_z.sum())
    audit["orders_checks"]["rows_with_legacy_pos"] = int((orders["source_system"] == "legacy_pos").sum())

    # Check timestamp format samples
    audit["orders_checks"]["ts_samples_by_source"] = {
        str(src): orders.loc[orders["source_system"] == src, "created_at"].head(3).tolist()
        for src in orders["source_system"].dropna().unique()
    }

    # Check timestamp distribution by hour (raw vs converted) for legacy_pos vs app
    # to confirm UTC+05:30 hypothesis empirically!
    app_ts = pd.to_datetime(orders.loc[orders["source_system"] == "app", "created_at"], errors="coerce")
    leg_ts_raw = pd.to_datetime(orders.loc[orders["source_system"] == "legacy_pos", "created_at"], utc=True, errors="coerce")
    leg_ts_ist = leg_ts_raw.dt.tz_convert("Asia/Kolkata")
    audit["orders_checks"]["hourly_dist_check"] = {
        "app_hour_counts": {int(k): int(v) for k, v in app_ts.dt.hour.value_counts().sort_index().items()},
        "legacy_pos_utc_hour_counts": {int(k): int(v) for k, v in leg_ts_raw.dt.hour.value_counts().sort_index().items()},
        "legacy_pos_ist_hour_counts": {int(k): int(v) for k, v in leg_ts_ist.dt.hour.value_counts().sort_index().items()},
        "app_min_ts": str(app_ts.min()),
        "app_max_ts": str(app_ts.max()),
        "legacy_ist_min_ts": str(leg_ts_ist.min()),
        "legacy_ist_max_ts": str(leg_ts_ist.max()),
        "app_nat_count": int(app_ts.isna().sum()),
        "legacy_nat_count": int(leg_ts_raw.isna().sum()),
    }

    # Check test orders details
    test_orders = orders[orders["is_test"] == True]
    audit["orders_checks"]["test_orders"] = {
        "count": int(len(test_orders)),
        "by_status": test_orders["status"].value_counts(dropna=False).to_dict(),
        "by_source_system": test_orders["source_system"].value_counts(dropna=False).to_dict(),
        "by_city_raw": test_orders["city"].value_counts(dropna=False).to_dict(),
        "order_id_samples": test_orders["order_id"].head(5).tolist(),
        "customer_id_samples": test_orders["customer_id"].head(5).tolist(),
        "in_customers_table": int(test_orders["customer_id"].isin(set(customers["customer_id"])).sum()),
        "non_test_with_TEST_in_id": int(orders[(orders["is_test"] != True) & orders["order_id"].str.contains("TEST", case=False, na=False)].shape[0]),
        "non_test_with_TEST_in_cust": int(orders[(orders["is_test"] != True) & orders["customer_id"].astype(str).str.contains("TEST", case=False, na=False)].shape[0]),
        "test_rows_ending_in_Z": int(test_orders["created_at"].astype(str).str.endswith("Z").sum()),
    }

    # Check refunds
    refunds = orders[orders["status"] == "REFUNDED"]
    ref_base_ids = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    orig_delivered = orders[orders["status"] == "DELIVERED"]
    orig_ids_set = set(orig_delivered["order_id"])
    orig_all_nonref_set = set(orders.loc[orders["status"] != "REFUNDED", "order_id"])
    audit["orders_checks"]["refunds"] = {
        "count": int(len(refunds)),
        "all_end_with_dash_R": bool(refunds["order_id"].str.endswith("-R").all()),
        "non_refund_with_dash_R": int(orders[(orders["status"] != "REFUNDED") & orders["order_id"].str.endswith("-R")].shape[0]),
        "dup_refund_order_id": int(refunds["order_id"].duplicated().sum()),
        "matched_to_delivered": int(ref_base_ids.isin(orig_ids_set).sum()),
        "matched_to_any_non_refund": int(ref_base_ids.isin(orig_all_nonref_set).sum()),
        "unmatched_to_delivered": int((~ref_base_ids.isin(orig_ids_set)).sum()),
        "unmatched_status_breakdown": orders[orders["order_id"].isin(ref_base_ids[~ref_base_ids.isin(orig_ids_set)])]["status"].value_counts().to_dict(),
        "refund_is_test_counts": {str(k): int(v) for k, v in refunds["is_test"].value_counts(dropna=False).items()},
        "refund_source_system_counts": refunds["source_system"].value_counts(dropna=False).to_dict(),
        "refund_gmv_min": float(refunds["gmv"].min()),
        "refund_gmv_max": float(refunds["gmv"].max()),
        "refund_discount_nonzero": int((refunds["discount"] != 0).sum()),
        "refund_delivery_fee_nonzero": int((refunds["delivery_fee"] != 0).sum()),
        "refund_delivered_min_nonnull": int(refunds["delivered_minutes"].notna().sum()),
        "refund_gmv_positive_count": int((refunds["gmv"] > 0).sum()),
    }

    # Compare refund gmv vs original order gmv
    dedup_deliv = orig_delivered.drop_duplicates(subset=["order_id"])
    dedup_ref = refunds.drop_duplicates(subset=["order_id"]).copy()
    dedup_ref["orig_order_id"] = dedup_ref["order_id"].str.replace(r"-R$", "", regex=True)
    ref_join = dedup_ref.merge(
        dedup_deliv[["order_id", "gmv", "discount", "delivery_fee", "created_at", "source_system", "is_test"]],
        left_on="orig_order_id",
        right_on="order_id",
        suffixes=("_ref", "_orig"),
        how="left",
    )
    ref_join["gmv_diff"] = ref_join["gmv_orig"] + ref_join["gmv_ref"]
    audit["orders_checks"]["refunds"]["exact_full_refund_count"] = int((ref_join["gmv_diff"].abs() < 0.02).sum())
    audit["orders_checks"]["refunds"]["partial_refund_count"] = int((ref_join["gmv_diff"].abs() >= 0.02).sum())
    audit["orders_checks"]["refunds"]["gmv_diff_stats"] = {
        "min": float(ref_join["gmv_diff"].min()),
        "max": float(ref_join["gmv_diff"].max()),
        "median": float(ref_join["gmv_diff"].median()),
    }

    # Numeric ranges for non-refunds
    nonref = orders[orders["status"] != "REFUNDED"]
    audit["orders_checks"]["non_refund_numeric_summary"] = {
        col: {
            "min": float(nonref[col].min()),
            "p50": float(nonref[col].median()),
            "mean": float(nonref[col].mean()),
            "max": float(nonref[col].max()),
            "nulls": int(nonref[col].isna().sum()),
            "negatives": int((nonref[col] < 0).sum()),
            "zeros": int((nonref[col] == 0).sum()),
        }
        for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]
    }
    audit["orders_checks"]["discount_gt_gmv_count"] = int((nonref["discount"] > nonref["gmv"]).sum())
    audit["orders_checks"]["delivered_missing_delivered_min"] = int(
        orders.loc[orders["status"] == "DELIVERED", "delivered_minutes"].isna().sum()
    )

    # Check FK integrity & dimension tables
    cust_ids = set(customers["customer_id"])
    store_ids = set(stores["store_id"])
    rider_ids = set(riders["rider_id"])
    exp_ids = set(exp["customer_id"])

    audit["dimensions"] = {
        "customers_city_counts": customers["city"].value_counts(dropna=False).to_dict(),
        "customers_signup_min": str(customers["signup_date"].min()),
        "customers_signup_max": str(customers["signup_date"].max()),
        "customers_dup_id": int(customers["customer_id"].duplicated().sum()),
        "stores_by_city_night": stores.groupby(["city", "night_enabled"]).size().reset_index(name="n").to_dict(orient="records"),
        "stores_dup_id": int(stores["store_id"].duplicated().sum()),
        "riders_city_counts": riders["city"].value_counts(dropna=False).to_dict(),
        "riders_dup_id": int(riders["rider_id"].duplicated().sum()),
        "exp_group_counts": exp["experiment_group"].value_counts(dropna=False).to_dict(),
        "exp_assigned_at_counts": exp["assigned_at"].value_counts(dropna=False).to_dict(),
        "exp_dup_customer_id": int(exp["customer_id"].duplicated().sum()),
        "exp_not_in_customers": int(len(exp_ids - cust_ids)),
        "customers_not_in_exp": int(len(cust_ids - exp_ids)),
    }

    audit["fk_integrity"] = {
        "orders_customer_missing_fk": int((~orders["customer_id"].isin(cust_ids)).sum()),
        "orders_store_missing_fk": int((~orders["store_id"].isin(store_ids)).sum()),
        "orders_rider_missing_fk": int((~orders["rider_id"].isin(rider_ids)).sum()),
    }

    # Check city mismatches between orders (standardized) and store / rider / customer
    std_city = orders["city"].astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    # Just raw normalized map for check
    store_city = stores.set_index("store_id")["city"].to_dict()
    rider_city = riders.set_index("rider_id")["city"].to_dict()
    cust_city = customers.set_index("customer_id")["city"].to_dict()
    audit["fk_integrity"]["unique_trimmed_lower_cities"] = sorted(std_city.unique().tolist())
    city_map = {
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
    mapped_city = std_city.map(lambda c: city_map.get(c, f"UNMAPPED:{c}"))
    audit["fk_integrity"]["unmapped_cities"] = sorted(
        [c for c in mapped_city.unique().tolist() if c.startswith("UNMAPPED:")]
    )
    audit["fk_integrity"]["order_vs_store_city_mismatch"] = int((mapped_city != orders["store_id"].map(store_city)).sum())
    audit["fk_integrity"]["order_vs_rider_city_mismatch"] = int((mapped_city != orders["rider_id"].map(rider_city)).sum())
    audit["fk_integrity"]["order_vs_customer_city_mismatch"] = int((mapped_city != orders["customer_id"].map(cust_city)).sum())

    # Check unique cities raw list
    audit["orders_checks"]["city_raw_exact_repr"] = [
        {"city": repr(k), "count": int(v)}
        for k, v in orders["city"].value_counts(dropna=False).items()
    ]

    # Check store-level night orders before vs after launch
    orders_tmp = orders.copy()
    is_utc = orders_tmp["source_system"] == "legacy_pos"
    ts_utc = pd.to_datetime(orders_tmp.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ts_ist = pd.to_datetime(orders_tmp.loc[~is_utc, "created_at"])
    orders_tmp["created_at_ist"] = pd.Series(pd.NaT, index=orders_tmp.index, dtype="datetime64[ns]")
    orders_tmp.loc[is_utc, "created_at_ist"] = ts_utc
    orders_tmp.loc[~is_utc, "created_at_ist"] = ts_ist
    orders_tmp["store_night_enabled"] = orders_tmp["store_id"].map(stores.set_index("store_id")["night_enabled"])
    orders_tmp["hour_ist"] = orders_tmp["created_at_ist"].dt.hour
    orders_tmp["is_night"] = orders_tmp["hour_ist"].between(0, 3)
    orders_tmp["since_launch"] = orders_tmp["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")

    deliv_dedup = orders_tmp[(orders_tmp["status"] == "DELIVERED") & (~orders_tmp["is_test"])].drop_duplicates("order_id")
    audit["night_delivery_sanity"] = {
        "night_orders_pre_launch": int((deliv_dedup["is_night"] & ~deliv_dedup["since_launch"]).sum()),
        "night_orders_since_launch": int((deliv_dedup["is_night"] & deliv_dedup["since_launch"]).sum()),
        "night_orders_at_non_night_store": int((deliv_dedup["is_night"] & deliv_dedup["since_launch"] & ~deliv_dedup["store_night_enabled"]).sum()),
        "min_date_ist": str(deliv_dedup["created_at_ist"].min()),
        "max_date_ist": str(deliv_dedup["created_at_ist"].max()),
        "num_days_total": int(deliv_dedup["created_at_ist"].dt.normalize().nunique()),
        "num_days_since_launch": int(deliv_dedup.loc[deliv_dedup["since_launch"], "created_at_ist"].dt.normalize().nunique()),
        "num_night_enabled_stores": int(stores["night_enabled"].sum()),
        "active_store_nights_since_launch": int(
            deliv_dedup.loc[deliv_dedup["is_night"] & deliv_dedup["since_launch"]]
            .assign(d=lambda d: d["created_at_ist"].dt.normalize())
            .groupby(["store_id", "d"]).ngroups
        ),
        "hour_4_orders_since_launch": int(((deliv_dedup["hour_ist"] == 4) & deliv_dedup["since_launch"]).sum()),
        "hour_0_to_3_orders_since_launch": int((deliv_dedup["hour_ist"].between(0, 3) & deliv_dedup["since_launch"]).sum()),
        "hour_4_by_night_enabled": {
            str(k): int(v)
            for k, v in deliv_dedup.loc[(deliv_dedup["hour_ist"] == 4) & deliv_dedup["since_launch"], "store_night_enabled"].value_counts().items()
        },
        "hour_5_orders_since_launch": int(((deliv_dedup["hour_ist"] == 5) & deliv_dedup["since_launch"]).sum()),
        "all_hours_since_launch": {
            int(k): int(v)
            for k, v in deliv_dedup.loc[deliv_dedup["since_launch"], "hour_ist"].value_counts().sort_index().items()
        },
    }

    # Check if there are any night orders at exact 04:00:00
    audit["night_delivery_sanity"]["exact_04_00_00_count"] = int(
        (
            (deliv_dedup["created_at_ist"].dt.hour == 4)
            & (deliv_dedup["created_at_ist"].dt.minute == 0)
            & (deliv_dedup["created_at_ist"].dt.second == 0)
        ).sum()
    )

    out_path = OUTPUTS_DIR / "raw_audit.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, default=str)

    print(f"Audit written to {out_path}")
    print(f"Orders rows: {len(orders):,} | Exact dups: {audit['orders_checks']['exact_dup_all_cols']:,} | Dup order_ids: {audit['orders_checks']['dup_order_id_all']:,}")
    print(f"Status counts: {audit['orders_checks']['status_counts']}")
    print(f"Test orders: {audit['orders_checks']['test_orders']['count']:,}")
    print(f"UTC ('Z') rows: {audit['orders_checks']['rows_ending_in_Z']:,} | legacy_pos rows: {audit['orders_checks']['rows_with_legacy_pos']:,}")
    print(f"Unmapped cities: {audit['fk_integrity']['unmapped_cities']}")
    print(f"Order vs Store/Rider/Cust city mismatches: {audit['fk_integrity']['order_vs_store_city_mismatch']}, {audit['fk_integrity']['order_vs_rider_city_mismatch']}, {audit['fk_integrity']['order_vs_customer_city_mismatch']}")
    print(f"Date range IST: {audit['night_delivery_sanity']['min_date_ist']} to {audit['night_delivery_sanity']['max_date_ist']}")
    print(f"Days total: {audit['night_delivery_sanity']['num_days_total']} | Days since launch: {audit['night_delivery_sanity']['num_days_since_launch']}")
    print(f"Night-enabled stores: {audit['night_delivery_sanity']['num_night_enabled_stores']} | Active store-nights since launch: {audit['night_delivery_sanity']['active_store_nights_since_launch']}")
    print(f"Night orders pre-launch: {audit['night_delivery_sanity']['night_orders_pre_launch']} | since launch: {audit['night_delivery_sanity']['night_orders_since_launch']}")


if __name__ == "__main__":
    main()
