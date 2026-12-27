"""Automated Pytest validation suite for Zippto Night Owl pipeline, SQL & analytics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.clean_data import clean_orders_pipeline, convert_timestamps_to_ist, standardize_city
from src.config import (
    CHARTS_DIR,
    CLEAN_CUSTOMERS_PATH,
    CLEAN_DELIVERED_PATH,
    CLEAN_EXPERIMENT_PATH,
    CLEAN_ORDERS_PATH,
    CLEAN_REFUNDS_PATH,
    CLEAN_STORES_PATH,
    CLEANING_LOG_PATH,
    DATA_PROCESSED_DIR,
    DB_PATH,
    OUTPUTS_DIR,
    RAW_COST_SHEET_PATH,
    RAW_CUSTOMERS_PATH,
    RAW_EXPERIMENT_PATH,
    RAW_ORDERS_PATH,
    RAW_RIDER_COST_PATH,
    RAW_RIDERS_PATH,
    RAW_STORES_PATH,
    REPORTS_DIR,
)


# ---------------------------------------------------------------------------
# 1. Unit tests for cleaning helpers
# ---------------------------------------------------------------------------

def test_standardize_city_all_known_variants():
    s = pd.Series([
        "Bengaluru", "bengaluru ", "Bangalore", "BLR",
        "Mumbai", "Bombay", "mumbai",
        "Gurugram", "Gurgaon", "gurugram",
        "Hyderabad", "hyderabad ", "Hyd",
    ])
    expected = [
        "Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru",
        "Mumbai", "Mumbai", "Mumbai",
        "Gurugram", "Gurugram", "Gurugram",
        "Hyderabad", "Hyderabad", "Hyderabad",
    ]
    assert standardize_city(s).tolist() == expected


def test_standardize_city_raises_on_unknown():
    with pytest.raises(ValueError, match="Unmapped city"):
        standardize_city(pd.Series(["Pune"]))


def test_convert_timestamps_to_ist_rules():
    df = pd.DataFrame({
        "source_system": ["legacy_pos", "app"],
        "created_at": ["2026-09-27T18:30:00Z", "2026-09-28 00:00:00"],
    })
    out = convert_timestamps_to_ist(df)
    # 18:30 UTC == 00:00 IST next day!
    assert out.loc[0, "created_at_ist"] == pd.Timestamp("2026-09-28 00:00:00")
    assert bool(out.loc[0, "was_utc"]) is True
    # App timestamp stays untouched!
    assert out.loc[1, "created_at_ist"] == pd.Timestamp("2026-09-28 00:00:00")
    assert bool(out.loc[1, "was_utc"]) is False


def test_convert_timestamps_raises_on_source_z_mismatch():
    df = pd.DataFrame({
        "source_system": ["app"],
        "created_at": ["2026-09-28T00:00:00Z"],
    })
    with pytest.raises(ValueError, match="disagrees with trailing"):
        convert_timestamps_to_ist(df)


def test_zero_order_store_night_included_in_cost_spine():
    """Synthetic test proving zero-order store-nights remain in the store_nights spine."""
    raw_orders = pd.DataFrame([{
        "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
        "city": "BLR", "created_at": "2026-09-28 01:00:00", "source_system": "app",
        "status": "DELIVERED", "gmv": 500.0, "discount": 0.0, "delivery_fee": 25.0,
        "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
    }])
    stores = pd.DataFrame([
        {"store_id": "S1", "city": "Bengaluru", "night_enabled": True},
        {"store_id": "S2", "city": "Bengaluru", "night_enabled": True},  # 0 orders!
    ])
    riders = pd.DataFrame([{"rider_id": "R1", "city": "Bengaluru"}])
    customers = pd.DataFrame([{"customer_id": "C1", "city": "Bengaluru", "signup_date": "2026-01-01"}])
    exp = pd.DataFrame([{"customer_id": "C1", "experiment_group": "control", "assigned_at": "2026-09-28"}])
    rc = pd.DataFrame([{"hour": h, "rider_cost_per_order": 58.0} for h in range(24)])
    cs = {"gross_margin_on_goods": 0.22, "packaging_cost_per_order": 7.0, "night_store_cost_per_store_per_night_inr": 2300.0}

    res = clean_orders_pipeline(raw_orders, stores, riders, customers, exp, rc, cs)
    sn = res["store_nights"]
    assert len(sn) == 2
    assert int(sn["is_zero_order_store_night"].sum()) == 1
    assert sn["night_store_cost_inr"].sum() == pytest.approx(4600.0)


# ---------------------------------------------------------------------------
# 2. Data integrity & processed dataset tests
# ---------------------------------------------------------------------------

def test_raw_files_exist():
    for p in [
        RAW_ORDERS_PATH, RAW_CUSTOMERS_PATH, RAW_STORES_PATH,
        RAW_RIDERS_PATH, RAW_EXPERIMENT_PATH, RAW_COST_SHEET_PATH, RAW_RIDER_COST_PATH,
    ]:
        assert p.exists(), f"Missing raw file: {p}"


def test_clean_orders_invariants():
    clean = pd.read_parquet(CLEAN_ORDERS_PATH)
    assert len(clean) == 335_647
    assert clean["order_id"].is_unique
    assert not clean["is_test"].any()
    assert set(clean["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert set(clean["status"].unique()) == {"DELIVERED", "REFUNDED", "CANCELLED"}
    assert clean.loc[clean["status"] == "REFUNDED", "gmv"].lt(0).all()
    assert clean.loc[clean["status"] != "REFUNDED", "discount"].le(
        clean.loc[clean["status"] != "REFUNDED", "gmv"]
    ).all()


def test_delivered_table_and_night_classification():
    d = pd.read_parquet(CLEAN_DELIVERED_PATH)
    assert len(d) == 316_981
    assert (d["status"] == "DELIVERED").all()
    assert d["delivered_minutes"].notna().all()
    # Night iff hour in {0, 1, 2, 3}
    assert (d["is_night"] == d["order_hour_ist"].isin([0, 1, 2, 3])).all()
    # No night orders before launch
    assert (d["is_night"] & ~d["since_launch"]).sum() == 0
    assert int((d["is_night"] & d["since_launch"]).sum()) == 29_343
    assert int((~d["is_night"] & d["since_launch"]).sum()) == 144_383


def test_refund_linkage_integrity():
    refs = pd.read_parquet(CLEAN_REFUNDS_PATH)
    d = pd.read_parquet(CLEAN_DELIVERED_PATH)
    assert len(refs) == 10_005
    assert refs["orig_created_at_ist"].notna().all()
    assert refs["orig_order_id"].isin(set(d["order_id"])).all()
    assert refs["refund_delay_hours"].median() == pytest.approx(6.0)
    assert refs["gmv"].sum() == pytest.approx(-d["refund_gmv_abs"].sum(), abs=0.01)


def test_unit_economics_and_store_cost_conservation():
    d = pd.read_parquet(CLEAN_DELIVERED_PATH)
    sn = pd.read_parquet(DATA_PROCESSED_DIR / "store_nights.parquet")
    assert len(sn) == 896  # 16 night-enabled stores x 56 nights
    assert sn["night_store_cost_inr"].sum() == pytest.approx(2_060_800.0)
    assert d["night_store_cost_alloc"].sum() == pytest.approx(2_060_800.0, abs=0.01)

    # Check exact net_revenue and contribution_margin formulas
    expected_rev = 0.22 * (d["gmv"] - d["discount"]) + d["delivery_fee"]
    expected_cm = expected_rev - d["rider_cost_per_order"] - d["packaging_cost"] - d["night_store_cost_alloc"]
    assert (d["net_revenue"] - expected_rev).abs().max() < 1e-6
    assert (d["contribution_margin"] - expected_cm).abs().max() < 1e-6


def test_experiment_denominators_and_lift():
    exp_res = json.loads((OUTPUTS_DIR / "experiment_analysis.json").read_text(encoding="utf-8"))
    exp_df = pd.read_parquet(CLEAN_EXPERIMENT_PATH)
    assert len(exp_df) == 42_000
    pm = exp_res["primary_metric"]
    assert pm["free_delivery_users"] == 21_098
    assert pm["control_users"] == 20_902
    assert pm["free_delivery_users"] + pm["control_users"] == 42_000
    expected_ctrl = pm["control_night_orders"] / pm["control_users"]
    expected_trt = pm["free_delivery_night_orders"] / pm["free_delivery_users"]
    assert pm["control_rate"] == pytest.approx(expected_ctrl, abs=1e-4)
    assert pm["free_delivery_rate"] == pytest.approx(expected_trt, abs=1e-4)
    assert pm["pct_lift"] == pytest.approx(100.0 * (expected_trt / expected_ctrl - 1.0), abs=0.02)
    assert exp_res["balance_checks"]["srm_flag"] is False


def test_sql_database_and_python_reconciliation():
    assert DB_PATH.exists()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    con.close()
    for t in ["raw_orders", "orders_clean", "orders_delivered", "orders_refunds", "store_nights", "customers", "stores", "riders", "experiment_assignment", "cost_rider_by_hour", "cost_params"]:
        assert t in tables

    recon = json.loads((OUTPUTS_DIR / "reconciliation.json").read_text(encoding="utf-8"))["reconciliation"]
    assert recon["all_match"] is True
    assert recon["total_checks"] == 25
    assert len(recon["failed"]) == 0


def test_deliverables_exist():
    required_files = [
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "requirements.txt",
        PROJECT_ROOT / ".gitignore",
        CLEANING_LOG_PATH,
        OUTPUTS_DIR / "sql_results.md",
        OUTPUTS_DIR / "unit_economics_summary.json",
        OUTPUTS_DIR / "experiment_analysis.json",
        OUTPUTS_DIR / "bonus_analysis.json",
        REPORTS_DIR / "cfo_memo.md",
        REPORTS_DIR / "final_report.md",
        REPORTS_DIR / "data_dictionary.md",
        REPORTS_DIR / "data_quality_report.md",
        REPORTS_DIR / "judging_criteria_checklist.md",
    ]
    for f in required_files:
        assert f.exists() and f.stat().st_size > 100, f"Missing or empty deliverable: {f}"

    charts = list(CHARTS_DIR.glob("*.png"))
    assert len(charts) == 6
