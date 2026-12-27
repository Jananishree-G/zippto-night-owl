"""Phase 5: Deep Unit Economics, Experiment Statistical Analysis, Bonus Analyses & Charts.

Outputs saved to:
- outputs/experiment_analysis.json
- outputs/unit_economics_summary.json
- outputs/bonus_analysis.json
- outputs/charts/*.png (publication-quality matplotlib charts for reports & CFO memo)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import (
    CHARTS_DIR,
    CLEAN_CUSTOMERS_PATH,
    CLEAN_DELIVERED_PATH,
    CLEAN_EXPERIMENT_PATH,
    OUTPUTS_DIR,
    RAW_COST_SHEET_PATH,
)

# Consistent professional palette
COLOR_NIGHT = "#6366F1"      # indigo
COLOR_DAY = "#F59E0B"        # amber
COLOR_NEG = "#EF4444"        # red
COLOR_POS = "#10B981"        # emerald
COLOR_CTRL = "#64748B"       # slate
COLOR_TREAT = "#FF6B35"      # zippto orange
BG_COLOR = "#FFFFFF"
GRID_COLOR = "#E2E8F0"

plt.rcParams.update({
    "figure.facecolor": BG_COLOR,
    "axes.facecolor": BG_COLOR,
    "axes.edgecolor": "#CBD5E1",
    "axes.grid": True,
    "grid.color": GRID_COLOR,
    "grid.linewidth": 0.6,
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
})


def bootstrap_lift_ci(
    treat_vals: np.ndarray,
    ctrl_vals: np.ndarray,
    n_boot: int = 5000,
    seed: int = 42,
) -> tuple[float, float, float, float]:
    """Non-parametric percentile bootstrap for diff and relative % lift."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(treat_vals), len(ctrl_vals)
    # Vectorized chunked bootstrap for speed + low memory
    chunk = 500
    diffs = []
    lifts = []
    for start in range(0, n_boot, chunk):
        b = min(chunk, n_boot - start)
        t_mean = rng.choice(treat_vals, size=(b, n_t), replace=True).mean(axis=1)
        c_mean = rng.choice(ctrl_vals, size=(b, n_c), replace=True).mean(axis=1)
        diffs.append(t_mean - c_mean)
        lifts.append(100.0 * (t_mean / c_mean - 1.0))
    diffs_arr = np.concatenate(diffs)
    lifts_arr = np.concatenate(lifts)
    return (
        float(np.percentile(diffs_arr, 2.5)),
        float(np.percentile(diffs_arr, 97.5)),
        float(np.percentile(lifts_arr, 2.5)),
        float(np.percentile(lifts_arr, 97.5)),
    )


def analyze_experiment(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    exp: pd.DataFrame,
) -> dict:
    """Customer-level randomized experiment analysis (free_delivery vs control)."""
    sl = delivered[delivered["since_launch"]].copy()
    pre = delivered[~delivered["since_launch"]].copy()

    # Build complete user-level table (ALL 42,000 assigned users!)
    user_base = exp[["customer_id", "experiment_group", "assigned_at"]].merge(
        customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left"
    )
    user_base["tenure_days_at_launch"] = (
        pd.Timestamp("2026-09-28") - user_base["signup_date"]
    ).dt.days

    # Pre-launch covariates for balance check
    pre_agg = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    # Post-launch outcomes
    post_night = sl[sl["is_night"]].groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_discount=("discount", "sum"),
        night_delivery_fee=("delivery_fee", "sum"),
        night_net_revenue=("net_revenue", "sum"),
        night_var_cost=("total_variable_cost", "sum"),
        night_cm_after_store=("contribution_margin", "sum"),
        night_cm_before_store=("net_revenue", "sum"),
        night_refund_gmv=("refund_gmv_abs", "sum"),
    )
    post_night["night_cm_before_store"] = post_night["night_cm_before_store"] - post_night["night_var_cost"]

    post_day = sl[~sl["is_night"]].groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_cm=("contribution_margin", "sum"),
    )

    u = (
        user_base.merge(pre_agg, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
        .merge(post_day, on="customer_id", how="left")
    )
    fill_cols = [
        "pre_orders", "pre_gmv", "night_orders", "night_gmv", "night_net_gmv",
        "night_discount", "night_delivery_fee", "night_net_revenue", "night_var_cost",
        "night_cm_after_store", "night_cm_before_store", "night_refund_gmv",
        "day_orders", "day_gmv", "day_cm",
    ]
    for c in fill_cols:
        u[c] = u[c].fillna(0.0)
    u["has_night_order"] = (u["night_orders"] >= 1).astype(int)
    u["is_repeat_night"] = (u["night_orders"] >= 2).astype(int)
    u["total_orders"] = u["night_orders"] + u["day_orders"]
    u["total_cm"] = u["night_cm_after_store"] + u["day_cm"]

    treat = u[u["experiment_group"] == "free_delivery"]
    ctrl = u[u["experiment_group"] == "control"]

    # 1. Sample Ratio Mismatch (SRM) check (expected 50/50 split)
    srm_stat, srm_p = stats.chisquare([len(treat), len(ctrl)])

    # 2. Randomization balance checks
    city_ct = pd.crosstab(u["experiment_group"], u["city"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    balance = {
        "srm_50_50_chi2": round(float(srm_stat), 4),
        "srm_50_50_pvalue": round(float(srm_p), 4),
        "srm_flag": bool(srm_p < 0.01),
        "city_mix_chi2": round(float(city_chi2), 4),
        "city_mix_pvalue": round(float(city_p), 4),
        "pre_orders_per_user": {
            "free_delivery": round(float(treat["pre_orders"].mean()), 4),
            "control": round(float(ctrl["pre_orders"].mean()), 4),
            "welch_p": round(float(stats.ttest_ind(treat["pre_orders"], ctrl["pre_orders"], equal_var=False).pvalue), 4),
        },
        "pre_gmv_per_user": {
            "free_delivery": round(float(treat["pre_gmv"].mean()), 2),
            "control": round(float(ctrl["pre_gmv"].mean()), 2),
            "welch_p": round(float(stats.ttest_ind(treat["pre_gmv"], ctrl["pre_gmv"], equal_var=False).pvalue), 4),
        },
        "tenure_days": {
            "free_delivery": round(float(treat["tenure_days_at_launch"].mean()), 2),
            "control": round(float(ctrl["tenure_days_at_launch"].mean()), 2),
            "welch_p": round(float(stats.ttest_ind(treat["tenure_days_at_launch"], ctrl["tenure_days_at_launch"], equal_var=False).pvalue), 4),
        },
        "city_share_pct": (city_ct.div(city_ct.sum(axis=1), axis=0) * 100.0).round(2).to_dict(orient="index"),
    }

    # 3. Primary metric: Night orders per assigned user (user-level!)
    t_vals = treat["night_orders"].to_numpy()
    c_vals = ctrl["night_orders"].to_numpy()
    t_mean, c_mean = float(t_vals.mean()), float(c_vals.mean())
    diff_mean = t_mean - c_mean
    lift_pct = 100.0 * (t_mean / c_mean - 1.0)

    welch = stats.ttest_ind(t_vals, c_vals, equal_var=False)
    mwu = stats.mannwhitneyu(t_vals, c_vals, alternative="two-sided")

    # Welch analytical 95% CI for diff in means
    se_diff = float(np.sqrt(t_vals.var(ddof=1) / len(t_vals) + c_vals.var(ddof=1) / len(c_vals)))
    ci_diff_lo_w = diff_mean - 1.96 * se_diff
    ci_diff_hi_w = diff_mean + 1.96 * se_diff

    # Bootstrap 95% CIs (robust to zero-inflated / skewed count distribution)
    b_diff_lo, b_diff_hi, b_lift_lo, b_lift_hi = bootstrap_lift_ci(t_vals, c_vals, n_boot=5000, seed=42)

    # 4. Supporting user-level metrics
    def compare_metric(col: str, digits: int = 4) -> dict:
        tv, cv = treat[col].to_numpy(), ctrl[col].to_numpy()
        tm, cm = float(tv.mean()), float(cv.mean())
        res = stats.ttest_ind(tv, cv, equal_var=False)
        se = float(np.sqrt(tv.var(ddof=1) / len(tv) + cv.var(ddof=1) / len(cv)))
        lift = 100.0 * (tm / cm - 1.0) if cm != 0 else None
        return {
            "free_delivery_mean": round(tm, digits),
            "control_mean": round(cm, digits),
            "diff": round(tm - cm, digits),
            "ci95_diff": [round((tm - cm) - 1.96 * se, digits), round((tm - cm) + 1.96 * se, digits)],
            "pct_lift": round(lift, 2) if lift is not None else None,
            "welch_t": round(float(res.statistic), 4),
            "welch_p": float(res.pvalue),
            "free_delivery_total": round(float(tv.sum()), 2),
            "control_total": round(float(cv.sum()), 2),
        }

    supporting = {
        "has_night_order_rate": compare_metric("has_night_order", 4),
        "repeat_night_user_rate": compare_metric("is_repeat_night", 4),
        "night_gmv_per_user": compare_metric("night_gmv", 2),
        "night_net_gmv_per_user": compare_metric("night_net_gmv", 2),
        "night_net_revenue_per_user": compare_metric("night_net_revenue", 2),
        "night_cm_before_store_per_user": compare_metric("night_cm_before_store", 2),
        "night_cm_after_store_per_user": compare_metric("night_cm_after_store", 2),
        "day_orders_per_user": compare_metric("day_orders", 4),
        "day_gmv_per_user": compare_metric("day_gmv", 2),
        "total_orders_per_user": compare_metric("total_orders", 4),
        "total_cm_per_user": compare_metric("total_cm", 2),
    }

    # Order-level AOV & repeat rate among night orderers (labeled conditional / non-randomized denominator)
    sl_n = sl[sl["is_night"]]
    conditional_order_stats = {}
    for grp_name, gdf in sl_n.groupby("experiment_group"):
        user_cnts = gdf.groupby("customer_id").size()
        conditional_order_stats[grp_name] = {
            "night_orders": int(len(gdf)),
            "night_customers": int(len(user_cnts)),
            "aov_gmv": round(float(gdf["gmv"].mean()), 2),
            "avg_discount": round(float(gdf["discount"].mean()), 2),
            "avg_delivery_fee": round(float(gdf["delivery_fee"].mean()), 2),
            "avg_net_revenue": round(float(gdf["net_revenue"].mean()), 2),
            "avg_rider_cost": round(float(gdf["rider_cost_per_order"].mean()), 2),
            "avg_var_cost": round(float(gdf["total_variable_cost"].mean()), 2),
            "avg_cm_before_store": round(float((gdf["net_revenue"] - gdf["total_variable_cost"]).mean()), 2),
            "avg_cm_after_store": round(float(gdf["contribution_margin"].mean()), 2),
            "total_cm_before_store": round(float((gdf["net_revenue"] - gdf["total_variable_cost"]).sum()), 2),
            "total_cm_after_store": round(float(gdf["contribution_margin"].sum()), 2),
            "repeat_rate_among_night_orderers_pct": round(float(100.0 * (user_cnts >= 2).mean()), 2),
        }

    # City-stratified experiment lift
    city_results = []
    for city, cdf in u.groupby("city"):
        ct_t = cdf.loc[cdf["experiment_group"] == "free_delivery", "night_orders"].to_numpy()
        ct_c = cdf.loc[cdf["experiment_group"] == "control", "night_orders"].to_numpy()
        tm, cm = float(ct_t.mean()), float(ct_c.mean())
        p_val = float(stats.ttest_ind(ct_t, ct_c, equal_var=False).pvalue)
        t_cm_bs = float(cdf.loc[cdf["experiment_group"] == "free_delivery", "night_cm_before_store"].sum())
        c_cm_bs = float(cdf.loc[cdf["experiment_group"] == "control", "night_cm_before_store"].sum())
        city_results.append({
            "city": city,
            "free_delivery_users": int(len(ct_t)),
            "control_users": int(len(ct_c)),
            "free_delivery_orders": int(ct_t.sum()),
            "control_orders": int(ct_c.sum()),
            "free_delivery_rate": round(tm, 4),
            "control_rate": round(cm, 4),
            "pct_lift": round(100.0 * (tm / cm - 1.0), 2),
            "welch_p": p_val,
            "free_delivery_cm_before_store_per_order": round(t_cm_bs / ct_t.sum(), 2),
            "control_cm_before_store_per_order": round(c_cm_bs / ct_c.sum(), 2),
        })

    # Incremental profit calculation (scaled per 1,000 assigned users so unequal group sizes don't distort!)
    inc_orders_per_1k = (t_mean - c_mean) * 1000.0
    inc_gmv_per_1k = (float(treat["night_gmv"].mean()) - float(ctrl["night_gmv"].mean())) * 1000.0
    inc_cm_before_store_per_1k = (
        float(treat["night_cm_before_store"].mean()) - float(ctrl["night_cm_before_store"].mean())
    ) * 1000.0
    inc_cm_after_store_per_1k = (
        float(treat["night_cm_after_store"].mean()) - float(ctrl["night_cm_after_store"].mean())
    ) * 1000.0

    # Save user-level experiment table for dashboard if needed
    u.to_parquet(OUTPUTS_DIR / "experiment_user_level.parquet", index=False)

    return {
        "primary_metric": {
            "metric": "night_orders_per_assigned_user_since_launch",
            "free_delivery_users": int(len(treat)),
            "control_users": int(len(ctrl)),
            "free_delivery_night_orders": int(t_vals.sum()),
            "control_night_orders": int(c_vals.sum()),
            "free_delivery_rate": round(t_mean, 4),
            "control_rate": round(c_mean, 4),
            "absolute_diff": round(diff_mean, 4),
            "pct_lift": round(lift_pct, 2),
            "welch_t_stat": round(float(welch.statistic), 4),
            "welch_p_value": float(welch.pvalue),
            "mann_whitney_u_stat": float(mwu.statistic),
            "mann_whitney_p_value": float(mwu.pvalue),
            "welch_95ci_diff": [round(ci_diff_lo_w, 4), round(ci_diff_hi_w, 4)],
            "bootstrap_95ci_diff": [round(b_diff_lo, 4), round(b_diff_hi, 4)],
            "bootstrap_95ci_pct_lift": [round(b_lift_lo, 2), round(b_lift_hi, 2)],
            "statistically_significant_alpha_0_05": bool(welch.pvalue < 0.05),
        },
        "balance_checks": balance,
        "supporting_user_level_metrics": supporting,
        "conditional_order_level_metrics": conditional_order_stats,
        "incremental_per_1000_assigned_users": {
            "incremental_night_orders": round(inc_orders_per_1k, 2),
            "incremental_night_gmv_inr": round(inc_gmv_per_1k, 2),
            "incremental_cm_before_store_cost_inr": round(inc_cm_before_store_per_1k, 2),
            "incremental_cm_after_store_cost_inr": round(inc_cm_after_store_per_1k, 2),
        },
        "city_stratified": city_results,
    }


def analyze_unit_economics(delivered: pd.DataFrame, cost_sheet: dict) -> dict:
    """Detailed financial P&L summary & sensitivity analyses."""
    sl = delivered[delivered["since_launch"]].copy()
    sl_n = sl[sl["is_night"]]
    sl_d = sl[~sl["is_night"]]

    def pnl_block(df: pd.DataFrame) -> dict:
        n = len(df)
        return {
            "orders": int(n),
            "gross_gmv": round(float(df["gmv"].sum()), 2),
            "refunded_gmv": round(float(df["refund_gmv_abs"].sum()), 2),
            "net_gmv": round(float(df["net_gmv"].sum()), 2),
            "aov_gmv": round(float(df["gmv"].mean()), 2),
            "total_discount": round(float(df["discount"].sum()), 2),
            "goods_margin_22pct": round(float(df["net_revenue_goods"].sum()), 2),
            "delivery_fee": round(float(df["delivery_fee"].sum()), 2),
            "net_revenue": round(float(df["net_revenue"].sum()), 2),
            "net_revenue_per_order": round(float(df["net_revenue"].mean()), 2),
            "rider_cost": round(float(df["rider_cost_per_order"].sum()), 2),
            "rider_cost_per_order": round(float(df["rider_cost_per_order"].mean()), 2),
            "packaging_cost": round(float(df["packaging_cost"].sum()), 2),
            "packaging_cost_per_order": round(float(df["packaging_cost"].mean()), 2),
            "night_store_cost": round(float(df["night_store_cost_alloc"].sum()), 2),
            "night_store_cost_per_order": round(float(df["night_store_cost_alloc"].mean()), 2),
            "total_cost": round(float(df["total_cost"].sum()), 2),
            "total_cost_per_order": round(float(df["total_cost"].mean()), 2),
            "total_cm": round(float(df["contribution_margin"].sum()), 2),
            "cm_per_order": round(float(df["contribution_margin"].mean()), 2),
            "total_cm_after_refunds": round(float(df["contribution_margin_after_refunds"].sum()), 2),
            "cm_after_refunds_per_order": round(float(df["contribution_margin_after_refunds"].mean()), 2),
            "cm_before_store_cost_per_order": round(float((df["net_revenue"] - df["total_variable_cost"]).mean()), 2),
            "total_cm_before_store_cost": round(float((df["net_revenue"] - df["total_variable_cost"]).sum()), 2),
        }

    # City-level night P&L
    city_night = {}
    for city, grp in sl_n.groupby("city"):
        city_night[city] = pnl_block(grp)

    # What-if levers (analytical scenarios using actual data)
    # Scenario A: Stop free delivery (all night orders pay ₹25 like control)
    n_free = int((sl_n["delivery_fee"] == 0).sum())
    extra_fee_stop_free = n_free * 25.0
    # Scenario B: Stop NIGHT15 promo (save discount * 0.22 margin)
    night15_margin_saved = float(0.22 * sl_n.loc[sl_n["promo_code"] == "NIGHT15", "discount"].sum())
    # Scenario C: Close negative cities only vs close all night delivery
    # Store-night profitability distribution
    store_nights = pd.read_parquet(OUTPUTS_DIR.parent / "data" / "processed" / "store_nights.parquet")
    sn_cm = sl_n.groupby(["store_id", "order_date_ist"], as_index=False)["contribution_margin"].sum()
    sn_full = store_nights.merge(sn_cm, on=["store_id", "order_date_ist"], how="left")
    sn_full["contribution_margin"] = sn_full["contribution_margin"].fillna(-sn_full["night_store_cost_inr"])
    sn_full["profitable_night"] = sn_full["contribution_margin"] > 0

    # Hourly night profitability
    hourly_night = []
    for hr, grp in sl_n.groupby("order_hour_ist"):
        hourly_night.append({
            "hour_ist": int(hr),
            "orders": int(len(grp)),
            "aov_gmv": round(float(grp["gmv"].mean()), 2),
            "net_rev_per_order": round(float(grp["net_revenue"].mean()), 2),
            "rider_cost_per_order": round(float(grp["rider_cost_per_order"].mean()), 2),
            "store_cost_per_order": round(float(grp["night_store_cost_alloc"].mean()), 2),
            "cm_per_order": round(float(grp["contribution_margin"].mean()), 2),
            "total_cm": round(float(grp["contribution_margin"].sum()), 2),
        })

    # City-level store-night profitable %
    sn_city = (
        sn_full.groupby("city", as_index=False)
        .agg(
            store_nights=("store_id", "count"),
            profitable_store_nights=("profitable_night", "sum"),
            avg_orders_per_store_night=("night_orders", "mean"),
            avg_cm_per_store_night=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
        )
    )
    sn_city["pct_profitable_store_nights"] = (100.0 * sn_city["profitable_store_nights"] / sn_city["store_nights"]).round(2)

    return {
        "night_since_launch": pnl_block(sl_n),
        "day_since_launch": pnl_block(sl_d),
        "combined_since_launch": pnl_block(sl),
        "city_night": city_night,
        "hourly_night": hourly_night,
        "store_night_profitability_summary": {
            "total_store_nights": int(len(sn_full)),
            "profitable_store_nights": int(sn_full["profitable_night"].sum()),
            "pct_profitable_store_nights": round(float(100.0 * sn_full["profitable_night"].mean()), 2),
            "by_city": sn_city.round(2).to_dict(orient="records"),
        },
        "scenario_static_sensitivities": {
            "stop_free_delivery_at_constant_volume_extra_rev_inr": round(extra_fee_stop_free, 2),
            "stop_free_delivery_at_constant_volume_new_night_cm_inr": round(
                float(sl_n["contribution_margin"].sum()) + extra_fee_stop_free, 2
            ),
            "stop_free_delivery_at_constant_volume_new_cm_per_order": round(
                (float(sl_n["contribution_margin"].sum()) + extra_fee_stop_free) / len(sl_n), 2
            ),
            "note_stop_free_delivery": (
                "Upper-bound static arithmetic assuming zero volume drop. In reality, "
                "experiment evidence shows charging ₹25 lowers night orders vs free delivery — "
                "compare against the actual control-arm CM/order!"
            ),
            "remove_night15_promo_margin_saved_inr": round(night15_margin_saved, 2),
            "profitable_cities_only_night_cm_inr": round(
                sum(v["total_cm"] for v in city_night.values() if v["total_cm"] > 0), 2
            ),
            "losing_cities_night_cm_inr": round(
                sum(v["total_cm"] for v in city_night.values() if v["total_cm"] <= 0), 2
            ),
        },
    }


def analyze_bonus(delivered: pd.DataFrame, customers: pd.DataFrame) -> dict:
    """Bonus 1 (observational night vs day-only) + Bonus 2 (4-week forecast with backtest)."""
    sl = delivered[delivered["since_launch"]].copy()
    pre = delivered[~delivered["since_launch"]].copy()

    # Bonus 1: Observational comparison of daytime behaviour
    cust_post = sl.groupby("customer_id", as_index=False).agg(
        night_orders_post=("is_night", "sum"),
        day_orders_post=("is_night", lambda s: (~s).sum()),
        day_gmv_post=("gmv", lambda s: s.loc[~sl.loc[s.index, "is_night"]].sum()),
        night_gmv_post=("gmv", lambda s: s.loc[sl.loc[s.index, "is_night"]].sum()),
    )
    cust_pre = pre.groupby("customer_id", as_index=False).agg(
        day_orders_pre=("order_id", "count"),
        day_gmv_pre=("gmv", "sum"),
    )
    cb = customers[["customer_id", "city"]].merge(cust_post, on="customer_id", how="left").merge(
        cust_pre, on="customer_id", how="left"
    )
    for col in ["night_orders_post", "day_orders_post", "day_gmv_post", "night_gmv_post", "day_orders_pre", "day_gmv_pre"]:
        cb[col] = cb[col].fillna(0.0)
    cb["segment"] = np.where(cb["night_orders_post"] >= 1, "Night Orderers", "Day-Only / No Night")

    obs_summary = []
    for seg, gdf in cb.groupby("segment"):
        obs_summary.append({
            "segment": seg,
            "customers": int(len(gdf)),
            "avg_pre_launch_day_orders": round(float(gdf["day_orders_pre"].mean()), 2),
            "avg_pre_launch_day_gmv": round(float(gdf["day_gmv_pre"].mean()), 2),
            "avg_post_launch_day_orders": round(float(gdf["day_orders_post"].mean()), 2),
            "avg_post_launch_day_gmv": round(float(gdf["day_gmv_post"].mean()), 2),
            "day_orders_change_pct": round(
                float(100.0 * (gdf["day_orders_post"].mean() / gdf["day_orders_pre"].mean() - 1.0)), 2
            ),
        })

    # Bonus 2: 4-week forecast for Night & Total orders (Weeks 17–20) using Weeks 9–16 daily series
    # Baseline model: Seasonal Naive (Day-of-Week average over recent 4 weeks) + linear trend check
    # Validated via 2-week rolling holdout backtest (train Weeks 9–14, test Weeks 15–16)
    daily_night = (
        sl[sl["is_night"]]
        .groupby("order_date_ist", as_index=False)
        .agg(orders=("order_id", "count"), cm=("contribution_margin", "sum"))
        .sort_values("order_date_ist")
    )
    daily_night["dow"] = daily_night["order_date_ist"].dt.dayofweek
    daily_night["t"] = np.arange(len(daily_night))

    # Backtest: train first 42 days (Weeks 9–14), test last 14 days (Weeks 15–16)
    train = daily_night.iloc[:42].copy()
    test = daily_night.iloc[42:].copy()
    dow_means_tr = train.groupby("dow")["orders"].mean()
    test_pred = test["dow"].map(dow_means_tr).to_numpy()
    test_actual = test["orders"].to_numpy()
    resid_tr = train["orders"].to_numpy() - train["dow"].map(dow_means_tr).to_numpy()
    resid_std = float(np.std(resid_tr, ddof=7))

    mae = float(np.mean(np.abs(test_actual - test_pred)))
    rmse = float(np.sqrt(np.mean((test_actual - test_pred) ** 2)))
    mape = float(100.0 * np.mean(np.abs(test_actual - test_pred) / test_actual))

    # Fit on all 56 post-launch days (Weeks 9–16) to forecast next 28 days (Weeks 17–20)
    # Check linear trend slope for night orders
    slope, intercept, r_val, p_val, _ = stats.linregress(daily_night["t"], daily_night["orders"])
    dow_means_full = daily_night.groupby("dow")["orders"].mean()
    resid_full = daily_night["orders"].to_numpy() - daily_night["dow"].map(dow_means_full).to_numpy()
    sigma_full = float(np.std(resid_full, ddof=7))

    future_dates = pd.date_range(
        start=daily_night["order_date_ist"].max() + pd.Timedelta(days=1),
        periods=28,
        freq="D",
    )
    fc_rows = []
    for i, dt in enumerate(future_dates):
        yhat = float(dow_means_full.loc[dt.dayofweek])
        # Widening uncertainty slightly with forecast horizon (sqrt(1 + h/56))
        h_std = sigma_full * np.sqrt(1.0 + (i + 1) / 56.0)
        fc_rows.append({
            "date": str(dt.date()),
            "week_num": 17 + (i // 7),
            "day_of_week": dt.day_name(),
            "forecast_night_orders": round(yhat, 1),
            "lower_95": round(max(0.0, yhat - 1.96 * h_std), 1),
            "upper_95": round(yhat + 1.96 * h_std, 1),
        })

    fc_df = pd.DataFrame(fc_rows)
    weekly_fc = (
        fc_df.groupby("week_num", as_index=False)
        .agg(
            forecast_orders=("forecast_night_orders", "sum"),
            lower_95=("forecast_night_orders", lambda s: round(s.sum() - 1.96 * sigma_full * np.sqrt(7), 0)),
            upper_95=("forecast_night_orders", lambda s: round(s.sum() + 1.96 * sigma_full * np.sqrt(7), 0)),
        )
    )
    # Save daily series + forecast for dashboard
    daily_out = daily_night[["order_date_ist", "orders", "cm"]].rename(
        columns={"order_date_ist": "date", "orders": "actual_night_orders", "cm": "actual_night_cm"}
    )
    daily_out["date"] = daily_out["date"].dt.strftime("%Y-%m-%d")
    daily_out.to_csv(OUTPUTS_DIR / "daily_night_actuals.csv", index=False)
    fc_df.to_csv(OUTPUTS_DIR / "forecast_4w_night.csv", index=False)

    return {
        "bonus_1_observational_daytime": {
            "warning": "OBSERVATIONAL ONLY — NOT CAUSAL. Night orderers may already be heavier app users.",
            "segments": obs_summary,
        },
        "bonus_2_forecast_4w_night": {
            "method": "Day-of-Week Seasonal Mean Baseline (trained on 56 post-launch days, Weeks 9–16)",
            "linear_trend_orders_per_day": round(float(slope), 3),
            "linear_trend_p_value": round(float(p_val), 4),
            "backtest_window": "Weeks 15–16 (14-day holdout after training Weeks 9–14)",
            "backtest_mae_orders_per_day": round(mae, 2),
            "backtest_rmse_orders_per_day": round(rmse, 2),
            "backtest_mape_pct": round(mape, 2),
            "total_4w_forecast_orders": round(float(fc_df["forecast_night_orders"].sum()), 0),
            "weekly_forecast": weekly_fc.to_dict(orient="records"),
            "limitations": [
                "Only 8 post-launch weeks (56 days) exist — insufficient to capture monthly/holiday/seasonality effects.",
                "Assumes constant pricing, free-delivery exposure, promo cadence, and 16 active night stores.",
                "Does not model competitive actions, weather shocks, or festival spikes (e.g., year-end).",
            ],
        },
    }


def generate_charts(delivered: pd.DataFrame, exp_res: dict, econ_res: dict, bonus_res: dict) -> None:
    """Create crisp, publication-ready PNG charts saved to outputs/charts/."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    sl = delivered[delivered["since_launch"]].copy()
    sl_n = sl[sl["is_night"]]

    # Chart 1: Hourly Order Volume & Contribution Margin per Order (Dual Axis)
    hourly = (
        sl.groupby(["order_hour_ist", "period"], as_index=False)
        .agg(orders=("order_id", "count"), cm_per_order=("contribution_margin", "mean"))
        .sort_values("order_hour_ist")
    )
    fig, ax1 = plt.subplots(figsize=(11, 5.2))
    bar_colors = [COLOR_NIGHT if p == "Night" else "#CBD5E1" for p in hourly["period"]]
    ax1.bar(hourly["order_hour_ist"], hourly["orders"], color=bar_colors, width=0.72, edgecolor="none", label="Delivered Orders")
    ax1.set_xlabel("Order Hour (IST)")
    ax1.set_ylabel("Delivered Orders (Weeks 9–16)", color="#334155")
    ax1.set_xticks(range(0, 24))
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))

    ax2 = ax1.twinx()
    ax2.plot(hourly["order_hour_ist"], hourly["cm_per_order"], color=COLOR_NEG, marker="o", linewidth=2.2, markersize=5, label="CM / Order (₹)")
    ax2.axhline(0, color="#475569", linestyle="--", linewidth=1)
    ax2.set_ylabel("Contribution Margin per Order (₹)", color=COLOR_NEG)
    ax2.grid(False)

    ax1.set_title("Hourly Demand vs. Unit Profitability (Since Launch: Weeks 9–16 IST)", pad=14)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="white")
    plt.figtext(0.12, 0.01, "Note: Indigo bars = Night window (00:00–03:59 IST). No delivered orders occur in hours 04–05 IST.", fontsize=8.5, color="#64748B")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(CHARTS_DIR / "01_hourly_orders_and_cm.png", dpi=160)
    plt.close()

    # Chart 2: Night vs Day Unit Economics Waterfall / Breakdown per Order
    n_b = econ_res["night_since_launch"]
    d_b = econ_res["day_since_launch"]
    categories = ["Net Revenue\n/ Order", "Rider Cost\n/ Order", "Packaging\n/ Order", "Night Store\nCost / Order", "Contribution\nMargin / Order"]
    night_vals = [n_b["net_revenue_per_order"], -n_b["rider_cost_per_order"], -n_b["packaging_cost_per_order"], -n_b["night_store_cost_per_order"], n_b["cm_per_order"]]
    day_vals = [d_b["net_revenue_per_order"], -d_b["rider_cost_per_order"], -d_b["packaging_cost_per_order"], 0.0, d_b["cm_per_order"]]

    x = np.arange(len(categories))
    w = 0.36
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    b1 = ax.bar(x - w / 2, night_vals, w, label="Night (00:00–04:00 IST)", color=COLOR_NIGHT)
    b2 = ax.bar(x + w / 2, day_vals, w, label="Day (04:00–24:00 IST)", color=COLOR_DAY)
    ax.axhline(0, color="#334155", linewidth=1)
    for bars in (b1, b2):
        for bar in bars:
            val = bar.get_height()
            va = "bottom" if val >= 0 else "top"
            offset = 2.5 if val >= 0 else -2.5
            ax.text(bar.get_x() + bar.get_width() / 2, val + offset, f"₹{val:.1f}", ha="center", va=va, fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(categories)
    ax.set_ylabel("₹ per Delivered Order")
    ax.set_title("Unit Economics Breakdown: Night vs. Day Orders (Since Launch)", pad=14)
    ax.set_ylim(-100, 175)
    ax.legend(loc="upper right", frameon=True, facecolor="white")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "02_unit_economics_night_vs_day.png", dpi=160)
    plt.close()

    # Chart 3: City-Wise Night Contribution Margin per Order & Total CM
    city_df = pd.DataFrame(
        [{"city": k, **v} for k, v in econ_res["city_night"].items()]
    ).sort_values("cm_per_order")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8))
    c_colors = [COLOR_POS if v >= 0 else COLOR_NEG for v in city_df["cm_per_order"]]
    ax1.barh(city_df["city"], city_df["cm_per_order"], color=c_colors, height=0.58)
    ax1.axvline(0, color="#334155", linewidth=1)
    for i, (_, row) in enumerate(city_df.iterrows()):
        val = row["cm_per_order"]
        ha = "left" if val >= 0 else "right"
        dx = 0.8 if val >= 0 else -0.8
        ax1.text(val + dx, i, f"₹{val:+.2f}", va="center", ha=ha, fontweight="bold", fontsize=9.5)
    ax1.set_title("Night CM per Order by City (₹)")
    ax1.set_xlabel("₹ per Night Order")
    ax1.set_xlim(city_df["cm_per_order"].min() - 10, max(10, city_df["cm_per_order"].max() + 10))

    c_colors2 = [COLOR_POS if v >= 0 else COLOR_NEG for v in city_df["total_cm"]]
    ax2.barh(city_df["city"], city_df["total_cm"] / 1e5, color=c_colors2, height=0.58)
    ax2.axvline(0, color="#334155", linewidth=1)
    for i, (_, row) in enumerate(city_df.iterrows()):
        val = row["total_cm"] / 1e5
        ha = "left" if val >= 0 else "right"
        dx = 0.08 if val >= 0 else -0.08
        ax2.text(val + dx, i, f"₹{val:+.2f}L", va="center", ha=ha, fontweight="bold", fontsize=9.5)
    ax2.set_title("Total Night Contribution Margin (₹ Lakhs)")
    ax2.set_xlabel("₹ Lakhs (Weeks 9–16)")
    ax2.set_xlim(city_df["total_cm"].min() / 1e5 - 1.2, max(0.8, city_df["total_cm"].max() / 1e5 + 1.2))
    fig.suptitle("Night Delivery Profitability by City (Since Launch)", fontsize=13.5, fontweight="bold", y=1.01)
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "03_city_night_profitability.png", dpi=160, bbox_inches="tight")
    plt.close()

    # Chart 4: Weekly Order Volume Trend (All 16 Weeks)
    weekly = (
        delivered.groupby("week_num", as_index=False)
        .agg(
            day_orders=("is_night", lambda s: (~s).sum()),
            night_orders=("is_night", "sum"),
        )
        .sort_values("week_num")
    )
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.bar(weekly["week_num"], weekly["day_orders"], label="Day Orders", color=COLOR_DAY, alpha=0.88)
    ax.bar(weekly["week_num"], weekly["night_orders"], bottom=weekly["day_orders"], label="Night Orders (00:00–04:00 IST)", color=COLOR_NIGHT)
    ax.axvline(8.5, color=COLOR_NEG, linestyle="--", linewidth=1.6, label="Night Launch (Week 9: 28 Sep 2026)")
    ax.set_xticks(weekly["week_num"])
    ax.set_xlabel("Week Number (Week 1 = 3 Aug 2026)")
    ax.set_ylabel("Delivered Orders")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax.set_title("Weekly Delivered Orders: Pre-Launch vs. Post-Launch (16 Weeks)", pad=12)
    ax.legend(loc="upper left", frameon=True, facecolor="white")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "04_weekly_orders_trend.png", dpi=160)
    plt.close()

    # Chart 5: Free-Delivery Experiment (Volume Lift vs Unit Economics)
    pm = exp_res["primary_metric"]
    cond = exp_res["conditional_order_level_metrics"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.8))
    groups = ["Control\n(₹25 Fee)", "Free Delivery\n(₹0 Fee)"]
    rates = [pm["control_rate"], pm["free_delivery_rate"]]
    bars = ax1.bar(groups, rates, color=[COLOR_CTRL, COLOR_TREAT], width=0.52)
    for b in bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015, f"{b.get_height():.4f}", ha="center", fontweight="bold", fontsize=10.5)
    ci_lo, ci_hi = pm["bootstrap_95ci_pct_lift"]
    ax1.set_title(f"Night Orders / Assigned User\n(+{pm['pct_lift']:.2f}% Lift, 95% CI: [{ci_lo:.1f}%, {ci_hi:.1f}%])", fontsize=11.5)
    ax1.set_ylabel("Night Orders per Assigned User")
    ax1.set_ylim(0, max(rates) * 1.25)

    # Panel 2: CM per night order before fixed store cost (control vs free delivery)
    cm_bs = [cond["control"]["avg_cm_before_store"], cond["free_delivery"]["avg_cm_before_store"]]
    cm_as = [cond["control"]["avg_cm_after_store"], cond["free_delivery"]["avg_cm_after_store"]]
    x = np.arange(2)
    w = 0.34
    b1 = ax2.bar(x - w / 2, cm_bs, w, label="Before Store Cost (Unit CM)", color=COLOR_POS)
    b2 = ax2.bar(x + w / 2, cm_as, w, label="After Store Cost (Full CM)", color=COLOR_NEG)
    ax2.axhline(0, color="#334155", linewidth=1)
    for b_grp in (b1, b2):
        for b in b_grp:
            val = b.get_height()
            va = "bottom" if val >= 0 else "top"
            dy = 1.8 if val >= 0 else -1.8
            ax2.text(b.get_x() + b.get_width() / 2, val + dy, f"₹{val:+.1f}", ha="center", va=va, fontweight="bold", fontsize=9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(groups)
    ax2.set_ylabel("₹ per Night Order")
    ax2.set_title("Profitability Impact per Night Order\n(Control vs. Free Delivery)", fontsize=11.5)
    ax2.set_ylim(min(cm_as) - 18, max(cm_bs) + 22)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", fontsize=8.5)
    fig.suptitle("Free-Delivery Experiment: Volume Lift vs. Unit Profitability", fontsize=13.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "05_experiment_lift_vs_profit.png", dpi=160, bbox_inches="tight")
    plt.close()

    # Chart 6: 4-Week Night Orders Forecast with 95% Uncertainty Interval
    act = pd.read_csv(OUTPUTS_DIR / "daily_night_actuals.csv", parse_dates=["date"])
    fc = pd.read_csv(OUTPUTS_DIR / "forecast_4w_night.csv", parse_dates=["date"])
    fig, ax = plt.subplots(figsize=(11.2, 4.6))
    ax.plot(act["date"], act["actual_night_orders"], color=COLOR_NIGHT, linewidth=2, label="Actual Night Orders (Weeks 9–16)")
    ax.plot(fc["date"], fc["forecast_night_orders"], color=COLOR_TREAT, linewidth=2, linestyle="--", label="4-Week Forecast (DoW Baseline)")
    ax.fill_between(fc["date"], fc["lower_95"], fc["upper_95"], color=COLOR_TREAT, alpha=0.2, label="95% Prediction Interval")
    ax.axvline(act["date"].max(), color="#475569", linestyle=":", linewidth=1.2)
    ax.set_ylabel("Night Orders / Day")
    ax.set_xlabel("Date (IST)")
    bt = bonus_res["bonus_2_forecast_4w_night"]
    ax.set_title(
        f"Bonus: 4-Week Night Order Forecast (Weeks 17–20) | Holdout MAPE: {bt['backtest_mape_pct']:.1f}%",
        pad=12,
    )
    ax.legend(loc="upper left", frameon=True, facecolor="white")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "06_forecast_4w_night.png", dpi=160)
    plt.close()

    print(f"Saved 6 charts to {CHARTS_DIR}")


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(CLEAN_DELIVERED_PATH)
    customers = pd.read_parquet(CLEAN_CUSTOMERS_PATH)
    exp = pd.read_parquet(CLEAN_EXPERIMENT_PATH)
    with open(RAW_COST_SHEET_PATH, encoding="utf-8") as f:
        cost_sheet = json.load(f)

    econ_res = analyze_unit_economics(delivered, cost_sheet)
    exp_res = analyze_experiment(delivered, customers, exp)
    bonus_res = analyze_bonus(delivered, customers)

    with open(OUTPUTS_DIR / "unit_economics_summary.json", "w", encoding="utf-8") as f:
        json.dump(econ_res, f, indent=2, default=str)
    with open(OUTPUTS_DIR / "experiment_analysis.json", "w", encoding="utf-8") as f:
        json.dump(exp_res, f, indent=2, default=str)
    with open(OUTPUTS_DIR / "bonus_analysis.json", "w", encoding="utf-8") as f:
        json.dump(bonus_res, f, indent=2, default=str)

    generate_charts(delivered, exp_res, econ_res, bonus_res)

    print("\n=== UNIT ECONOMICS HIGHLIGHTS ===")
    print("Night CM/order:", econ_res["night_since_launch"]["cm_per_order"], "| Total:", econ_res["night_since_launch"]["total_cm"])
    print("Day CM/order:  ", econ_res["day_since_launch"]["cm_per_order"], "| Total:", econ_res["day_since_launch"]["total_cm"])
    print("Night CM/order (after refund margin):", econ_res["night_since_launch"]["cm_after_refunds_per_order"])
    print("Store-nights profitable:", econ_res["store_night_profitability_summary"]["profitable_store_nights"], "/",
          econ_res["store_night_profitability_summary"]["total_store_nights"],
          f"({econ_res['store_night_profitability_summary']['pct_profitable_store_nights']}%)")
    print("\n=== EXPERIMENT HIGHLIGHTS ===")
    pm = exp_res["primary_metric"]
    print(f"Control: {pm['control_rate']} ({pm['control_night_orders']:,} / {pm['control_users']:,})")
    print(f"Free Delivery: {pm['free_delivery_rate']} ({pm['free_delivery_night_orders']:,} / {pm['free_delivery_users']:,})")
    print(f"Lift: +{pm['pct_lift']}% | 95% Boot CI: {pm['bootstrap_95ci_pct_lift']} | Welch p={pm['welch_p_value']:.2e}")
    print(f"Incremental CM (before store cost) per 1k users: ₹{exp_res['incremental_per_1000_assigned_users']['incremental_cm_before_store_cost_inr']:,.2f}")
    print("\n=== BALANCE CHECKS ===")
    print(json.dumps(exp_res["balance_checks"], indent=2))


if __name__ == "__main__":
    main()
