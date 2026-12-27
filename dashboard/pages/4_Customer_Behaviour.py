"""Page 4: Customer Behaviour — Plum/Iris, Mint & Rose daylight palette."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.charts import render_chart_card
from dashboard.data_loader import (
    compute_frequency_buckets,
    fmt_inr,
    load_delivered,
    load_json_output,
)
from dashboard.ui_components import (
    render_callout_native,
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
)

ROUTE = "Customer Behaviour"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render Customer Behaviour view with subsidy-dependency & refund breakdown."""
    del delivered
    bonus = load_json_output("bonus_analysis.json")
    exp = load_json_output("experiment_analysis.json")

    render_page_header(
        "Retention & Cohorts · Forest Pine & Ochre",
        "Customer Behaviour",
        "Night repeat rates, new vs. returning order mix, refund exposure, and subsidy dependency.",
    )

    night_f = filtered[filtered["is_night"]].copy()
    if night_f.empty:
        render_empty_state(
            "No night orders match the active filters",
            "Ensure Night is included in Order Period and hours 00–03 IST are within the selected Hour range.",
        )
        return

    cust_night, buckets = compute_frequency_buckets(night_f)
    n_cust = len(cust_night)
    n_repeat = int((cust_night["night_orders"] >= 2).sum())
    n_onetime = n_cust - n_repeat
    repeat_rate = 100.0 * n_repeat / n_cust
    avg_freq = float(cust_night["night_orders"].mean())

    # Returning vs one-time order mix & refund rate
    repeat_ids = set(cust_night.loc[cust_night["night_orders"] >= 2, "customer_id"])
    night_f["user_type"] = night_f["customer_id"].apply(lambda c: "Repeat (2+ orders)" if c in repeat_ids else "One-Time (1 order)")
    seg_mix = night_f.groupby("user_type", as_index=False).agg(
        customers=("customer_id", "nunique"),
        orders=("order_id", "count"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
    )
    seg_mix["order_share_pct"] = 100.0 * seg_mix["orders"] / seg_mix["orders"].sum()
    seg_mix["refund_rate_pct"] = 100.0 * seg_mix["refunded_gmv"] / seg_mix["gross_gmv"]

    render_section_header("Night Customer Retention", f"Filtered · {n_cust:,} customers")
    render_kpi_row([
        ("Night Customers", f"{n_cust:,}", "At least 1 delivered night order", "accent"),
        ("Night Repeat Rate (Q8)", f"{repeat_rate:.2f}%", f"{n_repeat:,} placed 2+ orders", "pos"),
        ("One-Time Customers", f"{n_onetime:,}", f"{100.0 - repeat_rate:.2f}% of night base", "neutral"),
        ("Avg Night Orders / User", f"{avg_freq:.2f}", "Among active night customers", "accent"),
    ])

    col1, col2 = st.columns([1.4, 1])
    with col1:
        fig_b = go.Figure()
        fig_b.add_bar(
            x=buckets["bucket"], y=buckets["pct_customers"], name="% of Night Customers",
            marker_color=t["bar_muted"], text=[f"{v:.1f}%" for v in buckets["pct_customers"]],
            textposition="outside", cliponaxis=False, hovertemplate="%{x}<br>Customer Share: %{y:.2f}%<extra></extra>",
        )
        fig_b.add_bar(
            x=buckets["bucket"], y=buckets["pct_orders"], name="% of Night Orders",
            marker_color=t["accent"], text=[f"{v:.1f}%" for v in buckets["pct_orders"]],
            textposition="outside", cliponaxis=False, hovertemplate="%{x}<br>Order Share: %{y:.2f}%<extra></extra>",
        )
        fig_b.update_layout(barmode="group", yaxis_title="Share (%)")
        render_chart_card(fig_b, "Customer Share vs. Order Volume Share", f"W{meta['weeks'][0]}–W{meta['weeks'][1]}", route=ROUTE, height=360)

    with col2:
        fig_pie = go.Figure(go.Pie(
            labels=["Repeat (2+ orders)", "One-time (1 order)"],
            values=[n_repeat, n_onetime],
            hole=0.60,
            marker=dict(colors=[t["accent"], t["bar_muted"]]),
            textinfo="label+percent",
            textfont=dict(size=11.5, color=t["ink"]),
            hovertemplate="%{label}<br>%{value:,} customers (%{percent})<extra></extra>",
        ))
        render_chart_card(fig_pie, "Repeat vs. One-Time Split", "Filtered", route=ROUTE, height=360, show_legend=False)

    # Restored: Subsidy dependency & Refund exposure by customer segment
    render_section_header("Subsidy Dependency & Refund Exposure", "Global Experiment · Filtered Segments")
    c_s1, c_s2 = st.columns(2)
    with c_s1:
        cond = exp["conditional_order_level_metrics"]
        sub_df = pd.DataFrame([
            {
                "Group": "Control (₹25 fee)",
                "Night Customers": cond["control"]["night_customers"],
                "Orders": cond["control"]["night_orders"],
                "Orders / Night User": cond["control"]["night_orders"] / cond["control"]["night_customers"],
                "Repeat Rate %": cond["control"]["repeat_rate_among_night_orderers_pct"],
                "Avg AOV (₹)": cond["control"]["aov_gmv"],
            },
            {
                "Group": "Free Delivery (₹0)",
                "Night Customers": cond["free_delivery"]["night_customers"],
                "Orders": cond["free_delivery"]["night_orders"],
                "Orders / Night User": cond["free_delivery"]["night_orders"] / cond["free_delivery"]["night_customers"],
                "Repeat Rate %": cond["free_delivery"]["repeat_rate_among_night_orderers_pct"],
                "Avg AOV (₹)": cond["free_delivery"]["aov_gmv"],
            },
        ])
        render_table_with_export(
            sub_df,
            filename="zippto_subsidy_dependency.csv",
            title="Subsidy Dependency (Global W9–16, Conditional on Ordering)",
            fmt={"Night Customers": "{:,}", "Orders": "{:,}", "Orders / Night User": "{:.2f}", "Repeat Rate %": "{:.2f}%", "Avg AOV (₹)": "₹{:,.2f}"},
            key_suffix="subsidy",
        )
        st.caption(
            f"Note: Free delivery lifted repeat rate among night orderers by "
            f"{cond['free_delivery']['repeat_rate_among_night_orderers_pct'] - cond['control']['repeat_rate_among_night_orderers_pct']:+.2f} pp, "
            "while AOV stayed essentially flat — showing frequency subsidy, not basket expansion."
        )

    with c_s2:
        render_table_with_export(
            seg_mix.rename(columns={
                "user_type": "Segment", "customers": "Customers", "orders": "Orders",
                "gross_gmv": "Gross GMV", "refunded_gmv": "Refunded GMV",
                "order_share_pct": "Order Share %", "refund_rate_pct": "Refund Rate %",
            }),
            filename="zippto_repeat_vs_onetime_refunds.csv",
            title="Order Mix & Refund Rate (Repeat vs. One-Time)",
            fmt={"Customers": "{:,}", "Orders": "{:,}", "Gross GMV": "₹{:,.0f}", "Refunded GMV": "₹{:,.0f}", "Order Share %": "{:.2f}%", "Refund Rate %": "{:.2f}%"},
            key_suffix="seg_ref",
        )

    with st.expander("Frequency bucket detail table", expanded=False):
        render_table_with_export(
            buckets.rename(columns={
                "bucket": "Frequency Bucket", "customers": "Customers", "orders": "Night Orders",
                "gmv": "Gross GMV", "pct_customers": "% of Customers", "pct_orders": "% of Orders",
            }),
            filename="zippto_night_frequency_buckets.csv",
            title="Night Customer Frequency Distribution (Filtered)",
            fmt={"Customers": "{:,}", "Night Orders": "{:,}", "Gross GMV": "₹{:,.0f}", "% of Customers": "{:.2f}%", "% of Orders": "{:.2f}%"},
            key_suffix="freq",
        )

    render_section_header("Bonus: Daytime Behaviour (Night vs. Day-Only Users)", "Global · Observational")
    render_callout_native(
        "Observational only — not causal",
        "Compares daytime averages for users who placed at least one night order versus those who did not. Cannot prove causation.",
        tone="warn",
    )
    obs = pd.DataFrame(bonus["bonus_1_observational_daytime"]["segments"])
    col_o1, col_o2 = st.columns([1.05, 1.25])
    with col_o1:
        fig_obs = go.Figure()
        fig_obs.add_bar(
            x=obs["segment"], y=obs["avg_pre_launch_day_orders"], name="Pre-Launch (W1–8)",
            marker_color=t["bar_muted"], text=[f"{v:.2f}" for v in obs["avg_pre_launch_day_orders"]],
            textposition="outside", cliponaxis=False,
        )
        fig_obs.add_bar(
            x=obs["segment"], y=obs["avg_post_launch_day_orders"], name="Post-Launch (W9–16)",
            marker_color=t["accent"], text=[f"{v:.2f}" for v in obs["avg_post_launch_day_orders"]],
            textposition="outside", cliponaxis=False,
        )
        fig_obs.update_layout(barmode="group", yaxis_title="Avg Daytime Orders / Customer", yaxis_range=[0, 4.4])
        render_chart_card(fig_obs, "Daytime Orders per Customer", "Pre vs. Post Launch", route=ROUTE, height=325)

    with col_o2:
        render_table_with_export(
            obs.rename(columns={
                "segment": "Segment", "customers": "Customers",
                "avg_pre_launch_day_orders": "Pre Orders", "avg_pre_launch_day_gmv": "Pre GMV",
                "avg_post_launch_day_orders": "Post Orders", "avg_post_launch_day_gmv": "Post GMV",
                "day_orders_change_pct": "Change %",
            }),
            filename="zippto_observational_daytime_segments.csv",
            title="Daytime Activity by Segment (Global)",
            fmt={"Customers": "{:,}", "Pre Orders": "{:.2f}", "Pre GMV": "₹{:,.2f}", "Post Orders": "{:.2f}", "Post GMV": "₹{:,.2f}", "Change %": "{:+.2f}%"},
            key_suffix="obs",
        )
        st.caption(f"Daytime order values stayed flat across segments (night orderers avg GMV delta: {fmt_inr(obs['avg_post_launch_day_gmv'].iloc[1] - obs['avg_pre_launch_day_gmv'].iloc[1])}).")


def _run_standalone() -> None:
    from dashboard.shell import render_shell

    st.set_page_config(page_title="Customer Behaviour — Zippto Night Owl", layout="wide", initial_sidebar_state="collapsed")
    delivered = load_delivered()
    _, filtered, meta, t = render_shell(delivered, default_route=ROUTE)
    with st.container(key="zn_route_view"):
        render_view(delivered, filtered, meta, t)


if __name__ == "__main__":
    _run_standalone()
