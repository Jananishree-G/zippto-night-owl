"""Shared data loaders, currency formatters, sidebar filters, and analytical helpers.

Keeps business calculations and data access separate from Streamlit page rendering.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.ui import PALETTE

DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
RAW_COST_SHEET = PROJECT_ROOT / "data" / "raw" / "cost_sheet.json"

FREQUENCY_BUCKET_ORDER = ["1 order", "2 orders", "3 orders", "4–5 orders", "6+ orders"]


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_inr(val: float, decimals: int = 2) -> str:
    """Format an exact INR amount with commas."""
    sign = "-" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{decimals}f}"


def fmt_inr_signed(val: float, decimals: int = 2) -> str:
    """Format an INR amount with an explicit + or - sign."""
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    return f"{sign}₹{abs(val):,.{decimals}f}"


def fmt_inr_compact(val: float) -> str:
    """Format an INR amount in Indian compact notation (Cr / L / K)."""
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:.2f} L"
    if av >= 1e3:
        return f"{sign}₹{av / 1e3:.1f} K"
    return f"{sign}₹{av:,.0f}"


def fmt_p_value(p: float) -> str:
    """Format p-values cleanly for executive tables."""
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


# ---------------------------------------------------------------------------
# Cached data loaders
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def load_delivered() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PROCESSED / "orders_delivered.parquet")
    df["order_date_ist"] = pd.to_datetime(df["order_date_ist"])
    return df


@st.cache_data(show_spinner=False)
def load_store_nights() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PROCESSED / "store_nights.parquet")
    df["order_date_ist"] = pd.to_datetime(df["order_date_ist"])
    return df


@st.cache_data(show_spinner=False)
def load_customers() -> pd.DataFrame:
    return pd.read_parquet(DATA_PROCESSED / "customers_clean.parquet")


@st.cache_data(show_spinner=False)
def load_experiment_assignment() -> pd.DataFrame:
    return pd.read_parquet(DATA_PROCESSED / "experiment_assignment_clean.parquet")


@st.cache_data(show_spinner=False)
def load_cost_sheet() -> dict:
    with open(RAW_COST_SHEET, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_json_output(filename: str, folder: str = "outputs") -> dict:
    base = OUTPUTS_DIR if folder == "outputs" else DATA_PROCESSED
    with open(base / filename, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_csv_output(filename: str) -> pd.DataFrame:
    return pd.read_csv(OUTPUTS_DIR / filename)


# ---------------------------------------------------------------------------
# Shared sidebar filter component
# ---------------------------------------------------------------------------

def render_sidebar_brand(subtitle: str = "Analytics Filters") -> None:
    """Render minimal dark-sidebar brand header."""
    st.sidebar.markdown(
        f"""
        <div class="sidebar-brand">ZIPPTO</div>
        <div class="sidebar-title">Night Owl Intelligence</div>
        <div class="sidebar-note">{subtitle}</div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.divider()


def render_sidebar_filters(
    df: pd.DataFrame,
    default_since_launch: bool = True,
    show_period: bool = True,
    show_hour: bool = True,
    show_exp: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """Render shared sidebar filters and return (filtered_df, filter_meta)."""
    render_sidebar_brand("Filters update charts marked Filtered on this page.")

    cities = sorted(df["city"].dropna().unique().tolist())
    sel_cities = st.sidebar.multiselect("City", cities, default=cities)

    min_week = 9 if default_since_launch else int(df["week_num"].min())
    max_week = int(df["week_num"].max())
    sel_weeks = st.sidebar.slider(
        "Week range (Launch = Week 9)",
        min_value=int(df["week_num"].min()),
        max_value=max_week,
        value=(min_week, max_week),
    )

    sel_periods = ["Night", "Day"]
    if show_period:
        sel_periods = st.sidebar.multiselect(
            "Order period (IST)", ["Night", "Day"], default=["Night", "Day"]
        )

    sel_hours = (0, 23)
    if show_hour:
        sel_hours = st.sidebar.slider("Order hour (IST)", min_value=0, max_value=23, value=(0, 23))

    exp_opts = ["control", "free_delivery"]
    sel_exp = exp_opts
    if show_exp:
        sel_exp = st.sidebar.multiselect(
            "Experiment group",
            exp_opts,
            default=exp_opts,
            format_func=lambda g: "Free Delivery (₹0)" if g == "free_delivery" else "Control (₹25)",
        )

    mask = (
        df["city"].isin(sel_cities)
        & df["week_num"].between(sel_weeks[0], sel_weeks[1])
        & df["period"].isin(sel_periods)
        & df["order_hour_ist"].between(sel_hours[0], sel_hours[1])
        & df["experiment_group"].isin(sel_exp)
    )
    filtered = df.loc[mask].copy()

    st.sidebar.divider()
    st.sidebar.markdown(
        f"""
        <div class="sidebar-note">
            <strong style="color:{PALETTE["sidebar_text"]};">Scope:</strong> {len(filtered):,} of {len(df):,} delivered orders<br/>
            <strong style="color:{PALETTE["sidebar_text"]};">Night:</strong> 00:00–03:59 IST<br/>
            <strong style="color:{PALETTE["sidebar_text"]};">Launch:</strong> 28 Sep 2026 (Week 9)
        </div>
        """,
        unsafe_allow_html=True,
    )

    meta = {
        "cities": sel_cities,
        "weeks": sel_weeks,
        "periods": sel_periods,
        "hours": sel_hours,
        "exp_groups": sel_exp,
    }
    return filtered, meta


# ---------------------------------------------------------------------------
# Pure analytical helpers (no Streamlit calls inside)
# ---------------------------------------------------------------------------

def compute_period_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate core KPIs by period (Night / Day) for any filtered delivered slice."""
    rows = []
    for period, grp in df.groupby("period"):
        gross_gmv = float(grp["gmv"].sum())
        refunded = float(grp["refund_gmv_abs"].sum())
        rows.append({
            "Period": period,
            "Orders": int(len(grp)),
            "Gross GMV": gross_gmv,
            "Net GMV": float(grp["net_gmv"].sum()),
            "AOV": float(grp["gmv"].mean()),
            "On-Time %": float(100.0 * grp["is_on_time"].mean()),
            "Refund Rate %": float(100.0 * refunded / gross_gmv) if gross_gmv > 0 else 0.0,
            "CM / Order": float(grp["contribution_margin"].mean()),
            "Total CM": float(grp["contribution_margin"].sum()),
        })
    return pd.DataFrame(rows).sort_values("Period", ascending=False).reset_index(drop=True)


def compute_hourly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate demand, SLA, and unit economics by IST hour."""
    return (
        df.groupby(["order_hour_ist", "period"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            aov=("gmv", "mean"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            avg_delivered_min=("delivered_minutes", "mean"),
            avg_promised_min=("promised_minutes", "mean"),
            net_rev=("net_revenue", "mean"),
            rider_cost=("rider_cost_per_order", "mean"),
            pkg_cost=("packaging_cost", "mean"),
            store_cost=("night_store_cost_alloc", "mean"),
            cm_per_order=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
        )
        .sort_values("order_hour_ist")
        .reset_index(drop=True)
    )


def compute_control_arm_projection(
    delivered: pd.DataFrame,
    store_nights: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
) -> pd.DataFrame:
    """Project city-level night P&L if all assigned users paid the Control ₹25 fee.

    Scales observed Control-arm orders and unit contribution margin (before fixed store cost)
    in each city by (total city users / control city users), then subtracts the city's actual
    fixed store-night cost. Avoids any zero-elasticity assumption.
    """
    sl_night_ctrl = delivered[
        delivered["since_launch"]
        & delivered["is_night"]
        & (delivered["experiment_group"] == "control")
    ]
    sl_night_all = delivered[delivered["since_launch"] & delivered["is_night"]]
    ec = experiment[["customer_id", "experiment_group"]].merge(
        customers[["customer_id", "city"]], on="customer_id", how="left"
    )
    city_store_costs = store_nights.groupby("city").agg(
        store_nights=("store_id", "count"),
        fixed_store_cost=("night_store_cost_inr", "sum"),
    )

    rows = []
    for city in sorted(ec["city"].unique()):
        total_users = int((ec["city"] == city).sum())
        ctrl_users = int(((ec["city"] == city) & (ec["experiment_group"] == "control")).sum())
        scale = total_users / ctrl_users if ctrl_users > 0 else 0.0

        cn = sl_night_ctrl[sl_night_ctrl["city"] == city]
        ca = sl_night_all[sl_night_all["city"] == city]
        sn_count = int(city_store_costs.loc[city, "store_nights"])
        fixed_cost = float(city_store_costs.loc[city, "fixed_store_cost"])

        proj_orders = len(cn) * scale
        proj_cm_before_store = float((cn["net_revenue"] - cn["total_variable_cost"]).sum()) * scale
        proj_unit_cm = proj_cm_before_store / proj_orders if proj_orders > 0 else 0.0
        proj_total_cm = proj_cm_before_store - fixed_cost
        proj_cm_per_order = proj_total_cm / proj_orders if proj_orders > 0 else 0.0
        current_cm = float(ca["contribution_margin"].sum())
        breakeven_orders = (fixed_cost / sn_count) / proj_unit_cm if proj_unit_cm > 0 else float("nan")

        if proj_total_cm > 0:
            action = "Keep"
        elif proj_cm_per_order > -5:
            action = "Keep & optimize"
        else:
            action = "Consolidate (4→2) / pause"

        rows.append({
            "City": city,
            "Current Night CM": current_cm,
            "Proj. Orders / SN": proj_orders / sn_count if sn_count > 0 else 0.0,
            "Breakeven / SN": breakeven_orders,
            "Proj. CM @ ₹25 Fee": proj_total_cm,
            "Proj. CM / Order": proj_cm_per_order,
            "Recommendation": action,
        })

    return pd.DataFrame(rows).sort_values("Proj. CM @ ₹25 Fee", ascending=False).reset_index(drop=True)


def compute_frequency_buckets(night_orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (customer_level_df, frequency_bucket_summary_df) for night orders."""
    cust = night_orders.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
    )

    def _label(count: int) -> str:
        if count == 1:
            return "1 order"
        if count == 2:
            return "2 orders"
        if count == 3:
            return "3 orders"
        if count <= 5:
            return "4–5 orders"
        return "6+ orders"

    cust["bucket"] = pd.Categorical(
        cust["night_orders"].map(_label),
        categories=FREQUENCY_BUCKET_ORDER,
        ordered=True,
    )
    summary = (
        cust.groupby("bucket", observed=False, as_index=False)
        .agg(customers=("customer_id", "count"), orders=("night_orders", "sum"), gmv=("night_gmv", "sum"))
    )
    total_cust = max(int(summary["customers"].sum()), 1)
    total_ord = max(int(summary["orders"].sum()), 1)
    summary["pct_customers"] = 100.0 * summary["customers"] / total_cust
    summary["pct_orders"] = 100.0 * summary["orders"] / total_ord
    return cust, summary


def build_grounded_qa_bank(
    reconcil: dict,
    econ: dict,
    exp: dict,
    clean_log: dict,
    fc_meta: dict,
) -> list[dict]:
    """Build strictly data-grounded Q&A entries from validated pipeline JSON outputs."""
    night = econ["night_since_launch"]
    day = econ["day_since_launch"]
    pm = exp["primary_metric"]
    inc = exp["incremental_per_1000_assigned_users"]
    city_gmv = reconcil["Q02_net_gmv_by_city"]
    city_cm = reconcil["Q07_city_cm_night"]
    dup_a = clean_log["duplicate_audit"]
    ref_a = clean_log["refund_audit"]
    test_a = clean_log["test_order_audit"]
    utc_a = clean_log["utc_timestamp_audit"]
    status_c = clean_log["clean_orders_status_counts"]

    ranked_gmv = " · ".join(
        f"{i + 1}. {c}: {fmt_inr(v)}" for i, (c, v) in enumerate(city_gmv.items())
    )
    worst_city = reconcil["Q07_worst_city"]

    return [
        {
            "question": "Is late-night delivery making or losing money?",
            "answer": (
                f"Losing money: {fmt_inr(night['cm_per_order'])} per order "
                f"({fmt_inr_compact(night['total_cm'])} total across {night['orders']:,} night orders since launch). "
                f"Day orders earn {fmt_inr_signed(day['cm_per_order'])} per order ({fmt_inr_compact(day['total_cm'])} total)."
            ),
            "supporting": (
                f"Night Net Revenue/order: {fmt_inr(night['net_revenue_per_order'])} · "
                f"Rider: {fmt_inr(night['rider_cost_per_order'])} · Packaging: {fmt_inr(night['packaging_cost_per_order'])} · "
                f"Store cost: {fmt_inr(night['night_store_cost_per_order'])} · "
                f"After refund goods margin (22%): {fmt_inr(night['cm_after_refunds_per_order'])}/order."
            ),
            "limitation": "Uses supplied cost_sheet.json assumptions; excludes marketing spend and store CapEx.",
            "keywords": ["profit", "loss", "margin", "money", "night", "cm", "contribution"],
        },
        {
            "question": "Should Zippto continue free delivery at night?",
            "answer": (
                f"No. Free delivery increased night orders per assigned user by +{pm['pct_lift']:.2f}% "
                f"({pm['free_delivery_rate']:.4f} vs {pm['control_rate']:.4f}, p = {fmt_p_value(pm['welch_p_value'])}), "
                f"but destroyed {fmt_inr(abs(inc['incremental_cm_before_store_cost_inr']), 0)} per 1,000 assigned users "
                "in unit margin before fixed store cost."
            ),
            "supporting": (
                f"Bootstrap 95% CI on lift: [{pm['bootstrap_95ci_pct_lift'][0]:.2f}%, {pm['bootstrap_95ci_pct_lift'][1]:.2f}%] · "
                f"Free-delivery users: {pm['free_delivery_users']:,} · Control users: {pm['control_users']:,}."
            ),
            "limitation": "Measures an 8-week post-launch window; minor 2.95-day tenure imbalance noted in balance checks.",
            "keywords": ["free delivery", "experiment", "a/b", "lift", "promo", "offer", "subsidy"],
        },
        {
            "question": "Which city has the most negative night contribution margin?",
            "answer": (
                f"{worst_city} at {fmt_inr(city_cm[worst_city])} per night order "
                f"({fmt_inr_compact(econ['city_night'][worst_city]['total_cm'])} total)."
            ),
            "supporting": " · ".join(f"{c}: {fmt_inr_signed(v)}/ord" for c, v in city_cm.items()),
            "limitation": "Fixed night store cost (₹2,300/store-night) drives the spread; variable unit margins are nearly identical across cities.",
            "keywords": ["worst", "city", "hyderabad", "gurugram", "mumbai", "bengaluru", "negative"],
        },
        {
            "question": "What is the Net GMV ranking by city since launch?",
            "answer": ranked_gmv,
            "supporting": f"Total post-launch Net GMV across all 4 cities: {fmt_inr(econ['combined_since_launch']['net_gmv'])}.",
            "limitation": "Refunds are matched to parent delivered order_id so the +6h refund lag does not distort period attribution.",
            "keywords": ["gmv", "net gmv", "rank", "city", "revenue", "bengaluru", "mumbai"],
        },
        {
            "question": "How many delivered orders remain after cleaning?",
            "answer": f"{reconcil['Q01_delivered_all_16w']:,} delivered orders across all 16 weeks ({econ['combined_since_launch']['orders']:,} since launch).",
            "supporting": (
                f"Raw rows: {clean_log['raw_row_count']:,} · Duplicates removed: {dup_a['total_duplicate_rows_removed']:,} · "
                f"Unique test orders excluded: {test_a['unique_test_rows_removed_after_dedup']:,} · "
                f"Refunds retained separately: {status_c['REFUNDED']:,} · Cancelled: {status_c['CANCELLED']:,}."
            ),
            "limitation": "Delivered-order KPIs filter status = 'DELIVERED' while keeping negative refund rows linked by order_id.",
            "keywords": ["delivered", "orders", "clean", "total", "rows", "duplicate", "test"],
        },
        {
            "question": "What are the AOV, on-time %, and refund rate (Night vs Day)?",
            "answer": (
                f"AOV: Night {fmt_inr(reconcil['Q04_aov_night'])} vs Day {fmt_inr(reconcil['Q04_aov_day'])} · "
                f"On-time: Night {reconcil['Q05_ontime_night_pct']:.2f}% vs Day {reconcil['Q05_ontime_day_pct']:.2f}% · "
                f"Refund rate (% GMV): Night {reconcil['Q09_refund_rate_night_pct']:.2f}% vs Day {reconcil['Q09_refund_rate_day_pct']:.2f}%."
            ),
            "supporting": (
                f"Night has a 15-min SLA promise (avg 12.51 min delivered) vs Day's 10-min promise (avg 9.12 min). "
                f"Night repeat rate: {reconcil['Q08_night_repeat_rate_pct']:.2f}%."
            ),
            "limitation": "On-time % is not directly comparable across Night and Day because promised SLA minutes differ.",
            "keywords": ["aov", "on-time", "ontime", "sla", "refund", "repeat", "basket", "minute"],
        },
        {
            "question": "How many duplicate and UTC rows were found in the raw data?",
            "answer": (
                f"{dup_a['total_duplicate_rows_removed']:,} duplicate order rows removed; "
                f"{utc_a['raw_rows_ending_in_Z']:,} raw rows ({100.0 * utc_a['raw_rows_ending_in_Z'] / clean_log['raw_row_count']:.2f}%) stamped in UTC."
            ),
            "supporting": (
                f"Duplicates breakdown: {dup_a['exact_string_duplicates_in_raw']:,} exact string + "
                f"{dup_a['cross_system_or_format_duplicates']:,} cross-system/format. "
                f"Linking refunds by order_id avoided misclassifying {ref_a['would_misclassify_night_day_using_own_ts']:,} night/day refunds."
            ),
            "limitation": "All 102,224 UTC rows align 1:1 with source_system = 'legacy_pos' and trailing 'Z'.",
            "keywords": ["utc", "timezone", "time zone", "duplicate", "legacy", "lag", "quality"],
        },
        {
            "question": "What is the 4-week night order forecast?",
            "answer": f"{fc_meta['total_4w_forecast_orders']:,.0f} projected night orders across Weeks 17–20 (~{fc_meta['total_4w_forecast_orders'] / 4:,.0f}/week).",
            "supporting": (
                f"Method: Day-of-Week seasonal mean baseline · Holdout MAPE (W15–16): {fc_meta['backtest_mape_pct']:.2f}% · "
                f"Linear trend: {fc_meta['linear_trend_orders_per_day']:.3f} orders/day (p = {fmt_p_value(fc_meta['linear_trend_p_value'])})."
            ),
            "limitation": " ".join(fc_meta["limitations"][:2]),
            "keywords": ["forecast", "predict", "next 4", "future", "week 17", "trend"],
        },
    ]
