"""Phase 4b: Execute all SQL files against DuckDB and reconcile Q1–Q12 vs Python.

Exports:
- outputs/sql_results.json  (structured results for every query across all SQL files)
- outputs/sql_results.md    (human-readable verification tables)
- outputs/reconciliation.json (exact SQL vs Python reconciliation for Q1–Q12)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import (
    CLEAN_DELIVERED_PATH,
    CLEAN_EXPERIMENT_PATH,
    CLEANING_LOG_PATH,
    DB_PATH,
    OUTPUTS_DIR,
    RAW_COST_SHEET_PATH,
    RAW_STORES_PATH,
    SQL_DIR,
)


def parse_named_queries(sql_path: Path) -> list[tuple[str, str]]:
    """Split a SQL file into (query_label, sql_text) chunks using '-- CODE:' headers."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*([A-Z]+\d+:\s*.*)$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    queries: list[tuple[str, str]] = []
    for i, m in enumerate(matches):
        label = m.group(1).strip()
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block_sql = text[start:end].strip()
        # Ensure we actually have a SELECT/WITH statement
        if re.search(r"\b(SELECT|WITH)\b", block_sql, re.IGNORECASE):
            queries.append((label, block_sql))
    return queries


def compute_python_answers() -> dict:
    """Independently compute Q1–Q12 in Pandas for strict reconciliation vs DuckDB SQL."""
    delivered = pd.read_parquet(CLEAN_DELIVERED_PATH)
    exp = pd.read_parquet(CLEAN_EXPERIMENT_PATH)
    stores = pd.read_csv(RAW_STORES_PATH)
    with open(CLEANING_LOG_PATH, encoding="utf-8") as f:
        clean_log = json.load(f)
    with open(RAW_COST_SHEET_PATH, encoding="utf-8") as f:
        cost_sheet = json.load(f)

    sl = delivered[delivered["since_launch"]].copy()
    sl_night = sl[sl["is_night"]]
    sl_day = sl[~sl["is_night"]]

    # Q2 Net GMV by city since launch
    q2_city = (
        sl.groupby("city", as_index=False)["net_gmv"]
        .sum()
        .sort_values("net_gmv", ascending=False)
        .reset_index(drop=True)
    )
    q2_map = {row["city"]: round(float(row["net_gmv"]), 2) for _, row in q2_city.iterrows()}

    # Q6 Unit economics (exact formula using store-nights spine)
    n_days_launch = int(sl["order_date_ist"].nunique())
    n_night_stores = int(stores["night_enabled"].sum())
    total_store_cost = n_days_launch * n_night_stores * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    night_cm_per_order = (
        sl_night["net_revenue"].sum()
        - sl_night["rider_cost_per_order"].sum()
        - sl_night["packaging_cost"].sum()
        - total_store_cost
    ) / len(sl_night)
    day_cm_per_order = (
        sl_day["net_revenue"].sum()
        - sl_day["rider_cost_per_order"].sum()
        - sl_day["packaging_cost"].sum()
    ) / len(sl_day)

    # Q7 Worst city night CM per order
    city_cm = {}
    for city, grp in sl_night.groupby("city"):
        city_night_stores = int(stores.loc[(stores["city"] == city) & stores["night_enabled"]].shape[0])
        city_store_cost = city_night_stores * n_days_launch * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
        cm_po = (
            grp["net_revenue"].sum()
            - grp["rider_cost_per_order"].sum()
            - grp["packaging_cost"].sum()
            - city_store_cost
        ) / len(grp)
        city_cm[city] = round(float(cm_po), 2)
    worst_city = min(city_cm, key=city_cm.get)

    # Q8 Night repeat rate
    cust_night_cnt = sl_night.groupby("customer_id").size()
    repeat_rate = 100.0 * (cust_night_cnt >= 2).sum() / len(cust_night_cnt)

    # Q12 Experiment (denominator = ALL assigned users in experiment_assignment)
    exp_orders = exp[["customer_id", "experiment_group"]].merge(
        cust_night_cnt.rename("night_orders").reset_index(),
        on="customer_id",
        how="left",
    )
    exp_orders["night_orders"] = exp_orders["night_orders"].fillna(0)
    ctrl = exp_orders.loc[exp_orders["experiment_group"] == "control", "night_orders"]
    trt = exp_orders.loc[exp_orders["experiment_group"] == "free_delivery", "night_orders"]
    ctrl_rate = float(ctrl.mean())
    trt_rate = float(trt.mean())
    lift_pct = 100.0 * (trt_rate / ctrl_rate - 1.0)

    return {
        "Q01_delivered_all_16w": int(len(delivered)),
        "Q02_net_gmv_by_city": q2_map,
        "Q03_night_share_pct": round(float(100.0 * len(sl_night) / len(sl)), 2),
        "Q04_aov_night": round(float(sl_night["gmv"].mean()), 2),
        "Q04_aov_day": round(float(sl_day["gmv"].mean()), 2),
        "Q05_ontime_night_pct": round(float(100.0 * sl_night["is_on_time"].mean()), 2),
        "Q05_ontime_day_pct": round(float(100.0 * sl_day["is_on_time"].mean()), 2),
        "Q06_cm_night_per_order": round(float(night_cm_per_order), 2),
        "Q06_cm_day_per_order": round(float(day_cm_per_order), 2),
        "Q07_worst_city": worst_city,
        "Q07_city_cm_night": city_cm,
        "Q08_night_repeat_rate_pct": round(float(repeat_rate), 2),
        "Q09_refund_rate_night_pct": round(float(100.0 * sl_night["refund_gmv_abs"].sum() / sl_night["gmv"].sum()), 2),
        "Q09_refund_rate_day_pct": round(float(100.0 * sl_day["refund_gmv_abs"].sum() / sl_day["gmv"].sum()), 2),
        "Q10_dups_removed": int(clean_log["duplicate_audit"]["total_duplicate_rows_removed"]),
        "Q11_utc_raw_rows": int(clean_log["utc_timestamp_audit"]["raw_rows_ending_in_Z"]),
        "Q12_exp_control_rate": round(ctrl_rate, 4),
        "Q12_exp_free_delivery_rate": round(trt_rate, 4),
        "Q12_exp_lift_pct": round(float(lift_pct), 2),
        "Q12_exp_control_users": int(len(ctrl)),
        "Q12_exp_free_delivery_users": int(len(trt)),
        "Q12_exp_control_orders": int(ctrl.sum()),
        "Q12_exp_free_delivery_orders": int(trt.sum()),
    }


def reconcile(sql_q: dict[str, list[dict]], py: dict) -> dict:
    """Compare SQL outputs vs independent Python outputs for Q1–Q12."""
    checks = []

    def add_check(metric: str, sql_val, py_val, tol: float = 0.01) -> None:
        if isinstance(sql_val, (int, float)) and isinstance(py_val, (int, float)):
            ok = abs(float(sql_val) - float(py_val)) <= tol
            diff = round(float(sql_val) - float(py_val), 6)
        else:
            ok = str(sql_val) == str(py_val)
            diff = None
        checks.append({
            "metric": metric,
            "sql": sql_val,
            "python": py_val,
            "diff": diff,
            "match": bool(ok),
        })

    def get_df(prefix: str) -> pd.DataFrame:
        for k, rows in sql_q.items():
            if k.startswith(prefix):
                return pd.DataFrame(rows)
        raise KeyError(f"Query {prefix} not found")

    add_check("Q01_delivered_all_16w", int(get_df("Q01:")["delivered_orders_all_16_weeks"].iloc[0]), py["Q01_delivered_all_16w"], 0)

    q2_df = get_df("Q02:")
    for _, row in q2_df.iterrows():
        c = row["city"]
        add_check(f"Q02_net_gmv_{c}", round(float(row["net_gmv_inr"]), 2), py["Q02_net_gmv_by_city"][c], 0.05)

    add_check("Q03_night_share_pct", float(get_df("Q03:")["night_order_share_pct"].iloc[0]), py["Q03_night_share_pct"], 0.01)

    q4 = get_df("Q04:").set_index("period")
    add_check("Q04_aov_night", float(q4.loc["Night", "aov_gmv_inr"]), py["Q04_aov_night"], 0.01)
    add_check("Q04_aov_day", float(q4.loc["Day", "aov_gmv_inr"]), py["Q04_aov_day"], 0.01)

    q5 = get_df("Q05:").set_index("period")
    add_check("Q05_ontime_night_pct", float(q5.loc["Night", "on_time_pct"]), py["Q05_ontime_night_pct"], 0.01)
    add_check("Q05_ontime_day_pct", float(q5.loc["Day", "on_time_pct"]), py["Q05_ontime_day_pct"], 0.01)

    q6 = get_df("Q06:").set_index("period")
    add_check("Q06_cm_night_per_order", float(q6.loc["Night", "contribution_margin_per_order"]), py["Q06_cm_night_per_order"], 0.01)
    add_check("Q06_cm_day_per_order", float(q6.loc["Day", "contribution_margin_per_order"]), py["Q06_cm_day_per_order"], 0.01)

    q7 = get_df("Q07:")
    add_check("Q07_worst_city", str(q7.iloc[0]["city"]), py["Q07_worst_city"])
    for _, row in q7.iterrows():
        c = row["city"]
        add_check(f"Q07_cm_night_{c}", float(row["cm_per_night_order"]), py["Q07_city_cm_night"][c], 0.01)

    add_check("Q08_night_repeat_rate_pct", float(get_df("Q08:")["night_repeat_rate_pct"].iloc[0]), py["Q08_night_repeat_rate_pct"], 0.01)

    q9 = get_df("Q09:").set_index("period")
    add_check("Q09_refund_rate_night_pct", float(q9.loc["Night", "refund_rate_gmv_pct"]), py["Q09_refund_rate_night_pct"], 0.01)
    add_check("Q09_refund_rate_day_pct", float(q9.loc["Day", "refund_rate_gmv_pct"]), py["Q09_refund_rate_day_pct"], 0.01)

    add_check("Q10_dups_removed", int(get_df("Q10:")["duplicate_order_rows_removed"].iloc[0]), py["Q10_dups_removed"], 0)
    add_check("Q11_utc_raw_rows", int(get_df("Q11:")["raw_utc_rows_by_z_suffix"].iloc[0]), py["Q11_utc_raw_rows"], 0)

    q12 = get_df("Q12:").set_index("experiment_group")
    add_check("Q12_exp_control_rate", float(q12.loc["control", "night_orders_per_assigned_user"]), py["Q12_exp_control_rate"], 0.0001)
    add_check("Q12_exp_free_delivery_rate", float(q12.loc["free_delivery", "night_orders_per_assigned_user"]), py["Q12_exp_free_delivery_rate"], 0.0001)
    add_check("Q12_exp_lift_pct", float(q12.loc["free_delivery", "pct_lift_vs_control"]), py["Q12_exp_lift_pct"], 0.02)

    all_match = all(c["match"] for c in checks)
    return {"all_match": all_match, "total_checks": len(checks), "failed": [c for c in checks if not c["match"]], "checks": checks}


def df_to_json_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to clean JSON-serializable records."""
    df_clean = df.copy()
    for col in df_clean.columns:
        if pd.api.types.is_datetime64_any_dtype(df_clean[col]):
            df_clean[col] = df_clean[col].astype(str)
    records = df_clean.to_dict(orient="records")
    # Convert numpy scalars and NaN
    out = []
    for r in records:
        clean_r = {}
        for k, v in r.items():
            if isinstance(v, (np.integer,)):
                clean_r[k] = int(v)
            elif isinstance(v, (np.floating,)):
                clean_r[k] = None if np.isnan(v) else float(v)
            elif isinstance(v, (np.bool_,)):
                clean_r[k] = bool(v)
            elif pd.isna(v):
                clean_r[k] = None
            else:
                clean_r[k] = v
        out.append(clean_r)
    return out


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)

    sql_files = sorted(SQL_DIR.glob("*.sql"))
    all_results: dict[str, dict[str, list[dict]]] = {}
    md_lines = [
        "# SQL Query Execution Results — Zippto Night Owl",
        "",
        "Generated automatically by `src/run_sql.py` against `data/processed/zippto_night_owl.duckdb`.",
        "",
    ]

    for sql_file in sql_files:
        queries = parse_named_queries(sql_file)
        file_results: dict[str, list[dict]] = {}
        md_lines.append(f"## {sql_file.name}")
        md_lines.append("")
        for label, sql_text in queries:
            df = con.execute(sql_text).fetchdf()
            file_results[label] = df_to_json_records(df)
            md_lines.append(f"### {label}")
            md_lines.append("")
            md_lines.append(df.to_markdown(index=False))
            md_lines.append("")
        all_results[sql_file.name] = file_results

    con.close()

    # Reconcile Q1–Q12 SQL vs Python
    py_answers = compute_python_answers()
    recon = reconcile(all_results["02_answer_all_12_questions.sql"], py_answers)

    with open(OUTPUTS_DIR / "sql_results.json", "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, default=str)
    with open(OUTPUTS_DIR / "sql_results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    with open(OUTPUTS_DIR / "reconciliation.json", "w", encoding="utf-8") as f:
        json.dump({"python_answers": py_answers, "reconciliation": recon}, f, indent=2, default=str)

    # Save Q1–Q12 summary CSV for quick inspection
    q_file = all_results["02_answer_all_12_questions.sql"]
    print(f"Executed {sum(len(v) for v in all_results.values())} SQL queries across {len(sql_files)} files.")
    print(f"SQL vs Python reconciliation: {recon['total_checks'] - len(recon['failed'])}/{recon['total_checks']} passed.")
    if not recon["all_match"]:
        print("MISMATCHES FOUND:")
        for fail in recon["failed"]:
            print(" ", fail)
        sys.exit(1)

    print("\n=== ALL 12 ANSWERS (SQL RECONCILED) ===")
    for k, rows in q_file.items():
        print(f"\n[{k}]")
        print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
