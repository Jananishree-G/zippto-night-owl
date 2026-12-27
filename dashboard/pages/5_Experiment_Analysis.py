"""Page 5: Experiment Analysis — Slate Blue (Control) vs. Burnt Terracotta (Treatment)."""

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
    fmt_inr,
    fmt_inr_signed,
    fmt_p_value,
    load_delivered,
    load_json_output,
)
from dashboard.ui_components import (
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
    render_verdict_card,
)

ROUTE = "Experiment Analysis"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render Free-Delivery Experiment Analysis (always full 42,000-user ITT denominator)."""
    del delivered, filtered, meta
    exp = load_json_output("experiment_analysis.json")
    pm = exp["primary_metric"]
    bal = exp["balance_checks"]
    cond = exp["conditional_order_level_metrics"]
    inc = exp["incremental_per_1000_assigned_users"]
    sup = exp["supporting_user_level_metrics"]

    render_page_header(
        "Causal Evaluation · Slate Blue vs. Terracotta",
        "Free-Delivery Experiment",
        "Customer-level Intention-to-Treat (ITT) evaluation across all 42,000 assigned users (28 Sep – 22 Nov 2026).",
    )

    trial_t = 100.0 * sup["has_night_order_rate"]["free_delivery_mean"]
    trial_c = 100.0 * sup["has_night_order_rate"]["control_mean"]
    trial_p = sup["has_night_order_rate"]["welch_p"]
    margin_delta = cond["control"]["avg_cm_before_store"] - cond["free_delivery"]["avg_cm_before_store"]

    render_verdict_card(
        badge="Stop Free Delivery",
        headline="Statistically convincing volume lift — but destroys causal unit profitability.",
        bullets=[
            f"**Significant order lift:** +{pm['pct_lift']:.2f}% night orders per assigned user (p = {fmt_p_value(pm['welch_p_value'])}).",
            f"**Negative unit economics:** cuts margin by {fmt_inr(margin_delta)}/order, destroying {fmt_inr(abs(inc['incremental_cm_before_store_cost_inr']), 0)} per 1,000 users before store cost.",
            f"**No new-customer trial lift:** any-night-order rate stayed flat ({trial_t:.2f}% vs {trial_c:.2f}%, p = {trial_p:.3f}).",
        ],
        stat_label="Causal CM / 1k Users",
        stat_value=fmt_inr_signed(inc["incremental_cm_before_store_cost_inr"], 0),
        tone="neg",
        rationale_title="View experiment methodology & randomization details",
        rationale_md=(
            f"- **Randomization unit:** Customer level (`experiment_assignment.csv`, n = **{pm['free_delivery_users'] + pm['control_users']:,}** assigned users).\n"
            f"- **Arms:** Treatment = Free Delivery (₹0 night fee, n = {pm['free_delivery_users']:,}) vs Control = ₹25 night fee (n = {pm['control_users']:,}).\n"
            f"- **Window:** 28 Sep 2026 – 22 Nov 2026 IST (56 days post-launch).\n"
            f"- **Primary estimand:** Night orders per assigned user (including zero-order users); tested via Welch *t*-test, Mann-Whitney U, and 5,000-iteration bootstrap 95% CIs.\n"
            f"- **Why CM before store cost is the causal profit metric:** Fixed store costs do not scale with incremental orders; comparing allocated fixed cost would distort incremental profit."
        ),
    )

    ci_lo, ci_hi = pm["bootstrap_95ci_pct_lift"]
    render_section_header("Primary ITT Metric", "Global · All 42,000 Assigned Users")
    render_kpi_row([
        ("Free Delivery (₹0)", f"{pm['free_delivery_rate']:.4f}", f"{pm['free_delivery_night_orders']:,} / {pm['free_delivery_users']:,} users", "accent"),
        ("Control (₹25)", f"{pm['control_rate']:.4f}", f"{pm['control_night_orders']:,} / {pm['control_users']:,} users", "neutral"),
        ("Relative Lift", f"+{pm['pct_lift']:.2f}%", f"95% Boot CI: [{ci_lo:.1f}%, {ci_hi:.1f}%]", "pos"),
        ("Welch t-test p-value", fmt_p_value(pm["welch_p_value"]), f"t = {pm['welch_t_stat']:.2f} · MWU p = {pm['mann_whitney_p_value']:.4f}", "pos"),
    ])

    col1, col2 = st.columns(2)
    with col1:
        fig_vol = go.Figure(go.Bar(
            x=["Control (₹25 Fee)", "Free Delivery (₹0 Fee)"],
            y=[pm["control_rate"], pm["free_delivery_rate"]],
            marker_color=["#2C5F8A", "#C2593F"],
            text=[f"{pm['control_rate']:.4f}", f"{pm['free_delivery_rate']:.4f}"],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>Night Orders / User: %{y:.4f}<extra></extra>",
        ))
        fig_vol.update_layout(yaxis_title="Night Orders / Assigned User", yaxis_range=[0, pm["free_delivery_rate"] * 1.26])
        render_chart_card(fig_vol, "Volume Effect: Night Orders per Assigned User", "Slate Blue vs. Terracotta", route=ROUTE, height=350, show_legend=False)

    with col2:
        fig_econ = go.Figure()
        fig_econ.add_bar(
            x=["Control (₹25 Fee)", "Free Delivery (₹0 Fee)"],
            y=[cond["control"]["avg_cm_before_store"], cond["free_delivery"]["avg_cm_before_store"]],
            name="Before Store Cost (Causal)", marker_color="#1E7A56",
            text=[fmt_inr_signed(cond["control"]["avg_cm_before_store"]), fmt_inr_signed(cond["free_delivery"]["avg_cm_before_store"])],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{x} · Before store cost: ₹%{y:+,.2f}<extra></extra>",
        )
        fig_econ.add_bar(
            x=["Control (₹25 Fee)", "Free Delivery (₹0 Fee)"],
            y=[cond["control"]["avg_cm_after_store"], cond["free_delivery"]["avg_cm_after_store"]],
            name="After Store Cost (Allocated)", marker_color="#B94034",
            text=[fmt_inr_signed(cond["control"]["avg_cm_after_store"]), fmt_inr_signed(cond["free_delivery"]["avg_cm_after_store"])],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{x} · After store cost: ₹%{y:+,.2f}<extra></extra>",
        )
        fig_econ.update_layout(barmode="group", yaxis_title="₹ per Night Order")
        render_chart_card(fig_econ, "Profit Effect: Contribution Margin per Order", "Before vs. After Store Cost", route=ROUTE, height=350)

    render_section_header("Lift Heterogeneity by City", "Stratified User-Level ITT")
    cs = pd.DataFrame(exp["city_stratified"]).sort_values("pct_lift", ascending=False)
    fig_cs = go.Figure(go.Bar(
        x=cs["city"], y=cs["pct_lift"],
        marker_color=["#C2593F" if p < 0.05 else "#D8D1C5" for p in cs["welch_p"]],
        text=[f"+{v:.1f}% (p={p:.3g})" for v, p in zip(cs["pct_lift"], cs["welch_p"])],
        textposition="outside", cliponaxis=False,
        customdata=cs[["free_delivery_rate", "control_rate"]].to_numpy(),
        hovertemplate="%{x}<br>Lift: +%{y:.2f}%<br>Free: %{customdata[0]:.4f} vs Ctrl: %{customdata[1]:.4f}<extra></extra>",
    ))
    fig_cs.update_layout(yaxis_title="% Lift in Night Orders / User", yaxis_range=[0, float(cs["pct_lift"].max()) * 1.32])
    render_chart_card(fig_cs, "Night Order Lift by City", "Terracotta = p < 0.05", route=ROUTE, height=315, show_legend=False)

    tab_sup, tab_bal = st.tabs(["User-Level Supporting Metrics", "Randomization & SRM Balance Checks"])
    with tab_sup:
        sup_df = pd.DataFrame([
            {"Metric": "Any Night Order (%)", "Free Delivery": f"{100 * sup['has_night_order_rate']['free_delivery_mean']:.2f}%", "Control": f"{100 * sup['has_night_order_rate']['control_mean']:.2f}%", "Lift": f"{sup['has_night_order_rate']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["has_night_order_rate"]["welch_p"])},
            {"Metric": "2+ Night Orders (%)", "Free Delivery": f"{100 * sup['repeat_night_user_rate']['free_delivery_mean']:.2f}%", "Control": f"{100 * sup['repeat_night_user_rate']['control_mean']:.2f}%", "Lift": f"{sup['repeat_night_user_rate']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["repeat_night_user_rate"]["welch_p"])},
            {"Metric": "Night GMV / User", "Free Delivery": fmt_inr(sup["night_gmv_per_user"]["free_delivery_mean"]), "Control": fmt_inr(sup["night_gmv_per_user"]["control_mean"]), "Lift": f"{sup['night_gmv_per_user']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["night_gmv_per_user"]["welch_p"])},
            {"Metric": "Night Net Revenue / User", "Free Delivery": fmt_inr(sup["night_net_revenue_per_user"]["free_delivery_mean"]), "Control": fmt_inr(sup["night_net_revenue_per_user"]["control_mean"]), "Lift": f"{sup['night_net_revenue_per_user']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["night_net_revenue_per_user"]["welch_p"])},
            {"Metric": "Night CM Before Store / User", "Free Delivery": fmt_inr(sup["night_cm_before_store_per_user"]["free_delivery_mean"]), "Control": fmt_inr(sup["night_cm_before_store_per_user"]["control_mean"]), "Lift": f"{sup['night_cm_before_store_per_user']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["night_cm_before_store_per_user"]["welch_p"])},
            {"Metric": "Day Orders / User (Spillover)", "Free Delivery": f"{sup['day_orders_per_user']['free_delivery_mean']:.4f}", "Control": f"{sup['day_orders_per_user']['control_mean']:.4f}", "Lift": f"{sup['day_orders_per_user']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["day_orders_per_user"]["welch_p"])},
            {"Metric": "Total CM / User (Night + Day)", "Free Delivery": fmt_inr(sup["total_cm_per_user"]["free_delivery_mean"]), "Control": fmt_inr(sup["total_cm_per_user"]["control_mean"]), "Lift": f"{sup['total_cm_per_user']['pct_lift']:+.2f}%", "p-value": fmt_p_value(sup["total_cm_per_user"]["welch_p"])},
        ])
        render_table_with_export(sup_df, filename="zippto_experiment_supporting_metrics.csv", title="User-Level ITT Supporting Metrics", key_suffix="exp_sup")

    with tab_bal:
        city_blr_t = bal["city_share_pct"]["free_delivery"]["Bengaluru"]
        city_blr_c = bal["city_share_pct"]["control"]["Bengaluru"]
        tenure_diff = abs(bal["tenure_days"]["free_delivery"] - bal["tenure_days"]["control"])
        bal_df = pd.DataFrame([
            {"Check": "Sample Ratio Mismatch (50/50)", "Free Delivery": f"{pm['free_delivery_users']:,}", "Control": f"{pm['control_users']:,}", "p-value": f"{bal['srm_50_50_pvalue']:.4f}", "Status": "PASS" if not bal["srm_flag"] else "CHECK"},
            {"Check": "City Mix (chi-square)", "Free Delivery": f"{city_blr_t:.2f}% BLR", "Control": f"{city_blr_c:.2f}% BLR", "p-value": f"{bal['city_mix_pvalue']:.4f}", "Status": "PASS" if bal["city_mix_pvalue"] >= 0.05 else "CHECK"},
            {"Check": "Pre-Launch Orders / User", "Free Delivery": f"{bal['pre_orders_per_user']['free_delivery']:.4f}", "Control": f"{bal['pre_orders_per_user']['control']:.4f}", "p-value": f"{bal['pre_orders_per_user']['welch_p']:.4f}", "Status": "PASS" if bal["pre_orders_per_user"]["welch_p"] >= 0.05 else "CHECK"},
            {"Check": "Pre-Launch GMV / User", "Free Delivery": fmt_inr(bal["pre_gmv_per_user"]["free_delivery"]), "Control": fmt_inr(bal["pre_gmv_per_user"]["control"]), "p-value": f"{bal['pre_gmv_per_user']['welch_p']:.4f}", "Status": "PASS" if bal["pre_gmv_per_user"]["welch_p"] >= 0.05 else "CHECK"},
            {"Check": "Account Tenure at Launch (days)", "Free Delivery": f"{bal['tenure_days']['free_delivery']:.2f}", "Control": f"{bal['tenure_days']['control']:.2f}", "p-value": f"{bal['tenure_days']['welch_p']:.4f}", "Status": f"CAUTION ({tenure_diff:.2f}d diff)"},
        ])
        render_table_with_export(bal_df, filename="zippto_experiment_balance_checks.csv", title="Randomization & Balance Checks", key_suffix="exp_bal")
        st.caption(f"Minor {tenure_diff:.2f}-day tenure difference (~1.1%) is detectable due to n = {pm['free_delivery_users'] + pm['control_users']:,} users, but economically negligible.")


def _run_standalone() -> None:
    from dashboard.shell import render_shell

    st.set_page_config(page_title="Experiment Analysis — Zippto Night Owl", layout="wide", initial_sidebar_state="collapsed")
    delivered = load_delivered()
    _, filtered, meta, t = render_shell(delivered, default_route=ROUTE)
    with st.container(key="zn_route_view"):
        render_view(delivered, filtered, meta, t)


if __name__ == "__main__":
    _run_standalone()
