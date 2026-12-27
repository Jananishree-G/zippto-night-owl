"""Executive Overview — Royal Indigo, Emerald & Coral daylight palette."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.charts import render_chart_card
from dashboard.data_loader import (
    compute_control_arm_projection,
    compute_period_summary,
    fmt_inr,
    fmt_inr_compact,
    fmt_inr_signed,
    load_customers,
    load_experiment_assignment,
    load_json_output,
    load_store_nights,
)
from dashboard.ui_components import (
    render_copy_summary_action,
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
    render_verdict_card,
)

ROUTE = "Overview"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render Executive Overview using existing validated pipeline outputs."""
    store_nights = load_store_nights()
    customers = load_customers()
    experiment = load_experiment_assignment()
    econ = load_json_output("unit_economics_summary.json")
    exp_res = load_json_output("experiment_analysis.json")
    clean_log = load_json_output("cleaning_log.json", folder="processed")
    reconcil = load_json_output("reconciliation.json")["python_answers"]

    comb = econ["combined_since_launch"]
    night = econ["night_since_launch"]
    day = econ["day_since_launch"]
    night_share_pct = 100.0 * night["orders"] / comb["orders"]
    night_refund_pct = 100.0 * night["refunded_gmv"] / night["gross_gmv"]
    day_refund_pct = 100.0 * day["refunded_gmv"] / day["gross_gmv"]
    pm = exp_res["primary_metric"]
    inc_cm_1k = exp_res["incremental_per_1000_assigned_users"]["incremental_cm_before_store_cost_inr"]
    cond = exp_res["conditional_order_level_metrics"]
    margin_drop = cond["control"]["avg_cm_before_store"] - cond["free_delivery"]["avg_cm_before_store"]
    repeat_rate_pct = reconcil["Q08_night_repeat_rate_pct"]

    proj_df = compute_control_arm_projection(delivered, store_nights, customers, experiment).set_index("City")
    blr_proj = float(proj_df.loc["Bengaluru", "Proj. CM / Order"])
    mum_proj = float(proj_df.loc["Mumbai", "Proj. CM / Order"])
    hyd_cm = float(econ["city_night"]["Hyderabad"]["cm_per_order"])
    gur_cm = float(econ["city_night"]["Gurugram"]["cm_per_order"])

    # Header + Copy Executive Summary button
    h_left, h_right = st.columns([4.4, 1.15], vertical_alignment="bottom")
    with h_left:
        render_page_header(
            "Executive Overview · Weeks 9–16 IST",
            "Zippto Night Owl",
            "Late-night delivery profitability, demand signals, and the strategic verdict for 00:00–04:00 IST operations.",
        )
    with h_right:
        exec_summary_md = (
            f"# Zippto Night Owl — Executive Summary\n\n"
            f"- **Decision:** Continue Selectively (stop free delivery, keep Bengaluru & Mumbai, consolidate/pause Hyderabad & Gurugram)\n"
            f"- **Delivered Orders (16 wks):** {len(delivered):,} ({comb['orders']:,} since launch; {night_share_pct:.2f}% night)\n"
            f"- **Net GMV (Since Launch):** {fmt_inr(comb['net_gmv'])} (Gross: {fmt_inr(comb['gross_gmv'])})\n"
            f"- **Contribution Margin / Order:** Night {fmt_inr_signed(night['cm_per_order'])} ({fmt_inr_compact(night['total_cm'])}) | Day {fmt_inr_signed(day['cm_per_order'])} ({fmt_inr_compact(day['total_cm'])})\n"
            f"- **Night Repeat Rate:** {repeat_rate_pct:.2f}% | **Refund Rate:** Night {night_refund_pct:.2f}% vs Day {day_refund_pct:.2f}%\n"
            f"- **Experiment Lift:** +{pm['pct_lift']:.2f}% orders/user ({pm['free_delivery_rate']:.4f} vs {pm['control_rate']:.4f}), but {fmt_inr_signed(inc_cm_1k, 0)} CM per 1,000 assigned users before store cost\n"
        )
        render_copy_summary_action(exec_summary_md, key="exec_overview")

    render_verdict_card(
        badge="Continue Selectively",
        headline="Keep high-density night markets, end the free-delivery subsidy, and right-size low-density hubs.",
        bullets=[
            f"**Stop free delivery immediately** — removes a {fmt_inr(margin_drop)}/order subsidy that destroys {fmt_inr(abs(inc_cm_1k), 0)} per 1,000 assigned users before store cost.",
            f"**Hub consolidation for Hyderabad & Gurugram** — low density drives losses of {fmt_inr(hyd_cm)}/ord and {fmt_inr(gur_cm)}/ord against the ₹2,300/night fixed store cost.",
            f"**Revert to ₹25 delivery fee in Bengaluru & Mumbai** — turns Bengaluru profitable ({fmt_inr_signed(blr_proj)}/ord) and brings Mumbai near breakeven ({fmt_inr_signed(mum_proj)}/ord).",
        ],
        stat_label="Night CM / Order",
        stat_value=fmt_inr_signed(night["cm_per_order"]),
        tone="neg",
        rationale_title="View strategic rationale & supporting numbers",
        rationale_md=(
            f"Night delivery has proven product-market fit (**{night_share_pct:.2f}%** of post-launch orders and "
            f"**{repeat_rate_pct:.2f}%** repeat rate among night orderers) with no daytime cannibalization (*p* = 0.275). "
            f"Losses are driven by pricing and store-density economics rather than lack of demand. "
            f"In the randomized experiment, Control-arm orders (₹25 fee) earned **{fmt_inr_signed(cond['control']['avg_cm_before_store'])}/order** "
            f"before fixed store cost versus **{fmt_inr_signed(cond['free_delivery']['avg_cm_before_store'])}/order** under free delivery."
        ),
    )

    render_section_header("Headline Performance", "Global · Since Launch (Weeks 9–16)")
    render_kpi_row([
        ("Total Delivered (16 Wks)", f"{len(delivered):,}", f"{comb['orders']:,} since launch", "neutral"),
        ("Gross GMV (Since Launch)", fmt_inr_compact(comb["gross_gmv"]), fmt_inr(comb["gross_gmv"], 0), "accent"),
        ("Net GMV (Since Launch)", fmt_inr_compact(comb["net_gmv"]), f"After {fmt_inr_compact(comb['refunded_gmv'])} refunds", "accent"),
        ("Night Order Share", f"{night_share_pct:.2f}%", f"{night['orders']:,} night · {day['orders']:,} day", "accent"),
    ])
    render_kpi_row([
        ("Night CM / Order", fmt_inr_signed(night["cm_per_order"]), f"Total: {fmt_inr_compact(night['total_cm'])}", "neg"),
        ("Day CM / Order", fmt_inr_signed(day["cm_per_order"]), f"Total: {fmt_inr_compact(day['total_cm'])}", "pos"),
        ("Night Refund Rate", f"{night_refund_pct:.2f}%", f"Day: {day_refund_pct:.2f}% of GMV", "warn"),
        ("Free-Delivery Lift", f"+{pm['pct_lift']:.2f}%", f"{fmt_inr_signed(inc_cm_1k, 0)} CM / 1k users", "neg"),
    ])

    # Quick operational highlight strip (9th headline metric: repeat rate + breakeven)
    render_kpi_row([
        ("Night Repeat Rate", f"{repeat_rate_pct:.2f}%", f"{reconcil['Q08_night_repeat_rate_pct']:.2f}% placed 2+ orders", "pos"),
        ("Control Unit CM (₹25 Fee)", fmt_inr_signed(cond["control"]["avg_cm_before_store"]), "Before ₹2,300 store cost", "pos"),
        ("Free-Deliv Unit CM (₹0)", fmt_inr_signed(cond["free_delivery"]["avg_cm_before_store"]), "Before ₹2,300 store cost", "warn"),
        ("Profitable Store-Nights", f"{econ['store_night_profitability_summary']['profitable_store_nights']} / {econ['store_night_profitability_summary']['total_store_nights']}", f"{econ['store_night_profitability_summary']['pct_profitable_store_nights']:.1f}% overall", "neutral"),
    ])

    render_section_header("Financial & Demand Trajectory", f"Filtered · {len(filtered):,} orders")
    if filtered.empty:
        render_empty_state(
            "No orders match the active filters",
            "Open the Filters drawer to broaden City, Week, Period, Hour, or Experiment Group selections, or click Reset Filters.",
        )
        return

    col_left, col_right = st.columns([1.35, 1])
    with col_left:
        wk_mask = (
            delivered["city"].isin(meta["cities"])
            & delivered["period"].isin(meta["periods"])
            & delivered["experiment_group"].isin(meta["exp_groups"])
        )
        wk = (
            delivered.loc[wk_mask]
            .groupby(["week_num", "period"], as_index=False)
            .agg(orders=("order_id", "count"))
        )
        fig_wk = go.Figure()
        for p_name, color in [("Day", t["bar_muted"]), ("Night", t["accent"])]:
            sub = wk[wk["period"] == p_name]
            if not sub.empty:
                fig_wk.add_bar(
                    x=sub["week_num"],
                    y=sub["orders"],
                    name=f"{p_name} orders",
                    marker_color=color,
                    hovertemplate="Week %{x}<br>" + p_name + ": %{y:,}<extra></extra>",
                )
        fig_wk.update_layout(barmode="stack", xaxis_title="Week Number (Week 1 = 3 Aug 2026)", yaxis_title="Delivered Orders")
        fig_wk.add_vline(
            x=8.5, line_dash="dash", line_color=t["neg"], line_width=1.6,
            annotation_text="Night Launch (W9)", annotation_position="top right",
            annotation_font=dict(size=10.5, color=t["neg"], family="DM Sans, sans-serif"),
        )
        render_chart_card(fig_wk, "16-Week Order Volume Trajectory", "Selected Cities & Arms", route=ROUTE, height=365, hovermode="x unified")

    with col_right:
        comp = (
            filtered.groupby("period", as_index=False)
            .agg(
                net_rev=("net_revenue", "sum"),
                total_cost=("total_cost", "sum"),
                total_cm=("contribution_margin", "sum"),
            )
            .sort_values("period", ascending=False)
        )
        fig_cm = go.Figure()
        for metric_col, label, base_color in [
            ("net_rev", "Net Revenue", t["accent"]),
            ("total_cost", "Total Cost", "#6E7B85"),
            ("total_cm", "Contribution Margin", t["pos"]),
        ]:
            colors = (
                [t["pos"] if v >= 0 else t["neg"] for v in comp[metric_col]]
                if metric_col == "total_cm"
                else base_color
            )
            fig_cm.add_bar(
                x=comp["period"],
                y=comp[metric_col],
                name=label,
                marker_color=colors,
                text=[fmt_inr_compact(v) for v in comp[metric_col]],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{x} · " + label + ": ₹%{y:,.0f}<extra></extra>",
            )
        fig_cm.update_layout(barmode="group", yaxis_title="INR (₹)")
        render_chart_card(fig_cm, "Revenue, Cost & Contribution Margin", f"W{meta['weeks'][0]}–W{meta['weeks'][1]}", route=ROUTE, height=365)

    with st.expander("Filtered period summary & data cleaning audit", expanded=False):
        render_table_with_export(
            compute_period_summary(filtered),
            filename="zippto_executive_period_summary.csv",
            title="Period KPI Summary (Filtered)",
            fmt={
                "Orders": "{:,}", "Gross GMV": "₹{:,.0f}", "Net GMV": "₹{:,.0f}",
                "AOV": "₹{:,.2f}", "On-Time %": "{:.2f}%", "Refund Rate %": "{:.2f}%",
                "CM / Order": "₹{:+,.2f}", "Total CM": "₹{:+,.0f}",
            },
            key_suffix="exec",
        )
        dup_a = clean_log["duplicate_audit"]
        test_a = clean_log["test_order_audit"]
        utc_a = clean_log["utc_timestamp_audit"]
        st.caption(
            f"Data schema & audit: {clean_log['raw_row_count']:,} raw rows → "
            f"{dup_a['total_duplicate_rows_removed']:,} duplicates removed, "
            f"{test_a['unique_test_rows_removed_after_dedup']:,} unique test orders excluded, "
            f"{utc_a['raw_rows_ending_in_Z']:,} UTC timestamps converted to IST, "
            f"{clean_log['refund_audit']['unique_refund_rows']:,} refund rows linked by order_id."
        )
