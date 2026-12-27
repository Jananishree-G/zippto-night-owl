"""Page 3: City Performance — Teal, Cobalt, Sunset Coral & Marigold palette."""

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
    compute_control_arm_projection,
    fmt_inr,
    fmt_inr_compact,
    fmt_inr_signed,
    load_cost_sheet,
    load_customers,
    load_delivered,
    load_experiment_assignment,
    load_json_output,
    load_store_nights,
)
from dashboard.theme import CITY_COLORS
from dashboard.ui_components import (
    render_callout_native,
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
)

ROUTE = "City Performance"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render City Performance view + interactive fee/hub-consolidation simulator."""
    store_nights = load_store_nights()
    customers = load_customers()
    experiment = load_experiment_assignment()
    cost_sheet = load_cost_sheet()
    econ = load_json_output("unit_economics_summary.json")
    exp_res = load_json_output("experiment_analysis.json")
    reconcil = load_json_output("reconciliation.json")["python_answers"]

    render_page_header(
        "Market-Level Economics · 4 Launch Cities",
        "City Performance",
        "Net GMV rankings, refund rates, store-night breakeven density, and an interactive fee/hub-consolidation simulator.",
    )

    if filtered.empty:
        render_empty_state(
            "No orders match the active filters",
            "Open Filters to broaden City, Week, Period, Hour, or Experiment Group selections.",
        )
        return

    ranked_gmv = list(reconcil["Q02_net_gmv_by_city"].items())
    top_city, top_net_gmv = ranked_gmv[0]
    cn_global = pd.DataFrame([{"city": k, **v} for k, v in econ["city_night"].items()]).sort_values("cm_per_order")
    worst_city = cn_global.iloc[0]
    best_city = cn_global.iloc[-1]
    sn_sum = econ["store_night_profitability_summary"]
    sn_by_city = pd.DataFrame(sn_sum["by_city"])
    blr_sn_pct = float(sn_by_city.loc[sn_by_city["city"] == "Bengaluru", "pct_profitable_store_nights"].iloc[0])
    gur_sn_cnt = int(sn_by_city.loc[sn_by_city["city"] == "Gurugram", "profitable_store_nights"].iloc[0])

    store_cost_night = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    ctrl_unit_cm = float(exp_res["conditional_order_level_metrics"]["control"]["avg_cm_before_store"])
    free_unit_cm = float(exp_res["conditional_order_level_metrics"]["free_delivery"]["avg_cm_before_store"])
    breakeven_ctrl = store_cost_night / ctrl_unit_cm
    breakeven_free = store_cost_night / free_unit_cm

    render_section_header("City Benchmarks", "Global · Since Launch (Weeks 9–16)")
    render_kpi_row([
        ("Top City by Net GMV", top_city, fmt_inr_compact(top_net_gmv), "accent"),
        ("Best Night CM / Order", str(best_city["city"]), f"{fmt_inr_signed(best_city['cm_per_order'])} · {fmt_inr_compact(best_city['total_cm'])}", "pos"),
        ("Worst Night CM / Order (Q7)", str(worst_city["city"]), f"{fmt_inr_signed(worst_city['cm_per_order'])} · {fmt_inr_compact(worst_city['total_cm'])}", "neg"),
        ("Profitable Store-Nights", f"{sn_sum['profitable_store_nights']} / {sn_sum['total_store_nights']}", f"{blr_sn_pct:.1f}% BLR · {gur_sn_cnt} in Gurugram", "neutral"),
    ])

    city_all = (
        filtered.groupby("city", as_index=False)
        .agg(orders=("order_id", "count"), gross_gmv=("gmv", "sum"), refunded_gmv=("refund_gmv_abs", "sum"), net_gmv=("net_gmv", "sum"))
        .sort_values("net_gmv", ascending=False)
    )
    city_all["refund_rate_pct"] = 100.0 * city_all["refunded_gmv"] / city_all["gross_gmv"]

    city_night = (
        filtered[filtered["is_night"]]
        .groupby("city", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_refunded=("refund_gmv_abs", "sum"),
            night_cm_po=("contribution_margin", "mean"),
            night_total_cm=("contribution_margin", "sum"),
        )
        .sort_values("night_cm_po", ascending=True)
    )
    if not city_night.empty:
        city_night["night_refund_pct"] = 100.0 * city_night["night_refunded"] / city_night["night_gmv"]

    render_section_header("City Comparisons", f"Filtered · {len(filtered):,} orders")
    col1, col2 = st.columns(2)
    with col1:
        x_max_gmv = float((city_all["net_gmv"] / 1e7).max()) * 1.28
        fig_gmv = go.Figure(go.Bar(
            x=city_all["net_gmv"] / 1e7,
            y=city_all["city"],
            orientation="h",
            marker_color=[CITY_COLORS.get(c, t["accent"]) for c in city_all["city"]],
            text=[fmt_inr_compact(v) for v in city_all["net_gmv"]],
            textposition="outside",
            cliponaxis=False,
            customdata=city_all["net_gmv"],
            hovertemplate="%{y}<br>Net GMV: ₹%{customdata:,.0f}<extra></extra>",
        ))
        fig_gmv.update_layout(xaxis=dict(title="Net GMV (₹ Crores)", range=[0, x_max_gmv]), yaxis=dict(autorange="reversed"))
        render_chart_card(fig_gmv, "Net GMV Ranking by City", f"W{meta['weeks'][0]}–W{meta['weeks'][1]}", route=ROUTE, height=330, show_legend=False)

    with col2:
        if not city_night.empty:
            min_cm = float(city_night["night_cm_po"].min())
            max_cm = float(city_night["night_cm_po"].max())
            pad = max(8.0, (abs(min_cm) + abs(max_cm)) * 0.30)
            fig_cm = go.Figure(go.Bar(
                x=city_night["night_cm_po"],
                y=city_night["city"],
                orientation="h",
                marker_color=[t["pos"] if v >= 0 else t["neg"] for v in city_night["night_cm_po"]],
                text=[fmt_inr_signed(v) for v in city_night["night_cm_po"]],
                textposition="outside",
                cliponaxis=False,
                customdata=city_night["night_total_cm"],
                hovertemplate="%{y}<br>Night CM/Order: ₹%{x:+,.2f}<br>Total CM: ₹%{customdata:+,.0f}<extra></extra>",
            ))
            fig_cm.add_vline(x=0, line_color="#64748B", line_width=1.2)
            fig_cm.update_layout(xaxis=dict(title="CM per Night Order (₹)", range=[min(min_cm - pad, -10), max(max_cm + pad * 0.4, 8)]))
            render_chart_card(fig_cm, "Night Contribution Margin per Order", "Semantic Polarity", route=ROUTE, height=330, show_legend=False)
        else:
            st.info("Include the Night period (hours 00–03 IST) in Filters to view night profitability by city.")

    col3, col4 = st.columns(2)
    with col3:
        fig_ref = go.Figure()
        fig_ref.add_bar(
            x=city_all["city"], y=city_all["refund_rate_pct"], name="All Orders",
            marker_color="#2B6CB0", text=[f"{v:.2f}%" for v in city_all["refund_rate_pct"]],
            textposition="outside", cliponaxis=False, hovertemplate="%{x} · All: %{y:.2f}%<extra></extra>",
        )
        if not city_night.empty:
            fig_ref.add_bar(
                x=city_night["city"], y=city_night["night_refund_pct"], name="Night Only",
                marker_color="#C2593F", text=[f"{v:.2f}%" for v in city_night["night_refund_pct"]],
                textposition="outside", cliponaxis=False, hovertemplate="%{x} · Night: %{y:.2f}%<extra></extra>",
            )
        fig_ref.update_layout(barmode="group", yaxis_title="Refunded GMV / GMV (%)")
        render_chart_card(fig_ref, "Refund Rate by City (All vs. Night)", "Filtered", route=ROUTE, height=345)

    with col4:
        sn_sorted = sn_by_city.sort_values("avg_orders_per_store_night", ascending=False)
        fig_sn = go.Figure(go.Bar(
            x=sn_sorted["city"], y=sn_sorted["avg_orders_per_store_night"],
            marker_color=[CITY_COLORS.get(c, t["accent"]) for c in sn_sorted["city"]],
            text=[f"{v:.1f}" for v in sn_sorted["avg_orders_per_store_night"]],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{x}<br>Avg Orders / Store-Night: %{y:.1f}<extra></extra>",
        ))
        fig_sn.add_hline(
            y=breakeven_ctrl, line_dash="dash", line_color="#0F766E", line_width=1.6,
            annotation_text=f"₹25 fee BE ({breakeven_ctrl:.1f})", annotation_position="top right",
            annotation_font=dict(size=10, color="#0F766E"),
        )
        fig_sn.add_hline(
            y=breakeven_free, line_dash="dot", line_color="#B94034", line_width=1.6,
            annotation_text=f"₹0 free BE ({breakeven_free:.1f})", annotation_position="top left",
            annotation_font=dict(size=10, color="#B94034"),
        )
        fig_sn.update_layout(yaxis_title="Avg Orders / Store-Night", yaxis_range=[0, max(70, breakeven_free * 1.15)])
        render_chart_card(fig_sn, "Store-Night Density vs. Breakeven", "₹0 vs. ₹25 Fee Lines", route=ROUTE, height=345, show_legend=False)

    # Interactive Fee & Hub-Consolidation Simulator (anchored to actual Control-arm baseline)
    render_section_header("Fee & Hub-Consolidation Simulator", "Sensitivity Model · Anchored to Control Arm")
    proj_df = compute_control_arm_projection(delivered, store_nights, customers, experiment)
    render_callout_native(
        "Model note",
        f"Baseline uses actual observed Control-arm volume & unit CM ({fmt_inr(ctrl_unit_cm)}/order at ₹25 fee) scaled to 100% of users. "
        "Adjusting the fee slider changes revenue per order linearly (holding volume constant as a quick sensitivity check); "
        "reducing active hubs cuts fixed store cost proportionally (₹2,300/store-night) assuming catchment radius permits.",
        tone="info",
    )
    sc1, sc2, sc3, sc4, sc5 = st.columns([1.4, 1, 1, 1, 1])
    with sc1:
        sim_fee = st.slider("Simulated Night Fee (₹)", min_value=0, max_value=40, value=25, step=5, key="sim_fee")
    with sc2:
        st_blr = st.slider("Bengaluru Hubs", 1, 4, 4, key="sim_blr")
    with sc3:
        st_mum = st.slider("Mumbai Hubs", 1, 4, 4, key="sim_mum")
    with sc4:
        st_hyd = st.slider("Hyderabad Hubs", 1, 4, 2, key="sim_hyd")
    with sc5:
        st_gur = st.slider("Gurugram Hubs", 1, 4, 2, key="sim_gur")

    hub_map = {"Bengaluru": st_blr, "Mumbai": st_mum, "Hyderabad": st_hyd, "Gurugram": st_gur}
    sim_rows = []
    for _, row in proj_df.iterrows():
        city = row["City"]
        hubs = hub_map[city]
        base_orders_total = row["Proj. Orders / SN"] * 4 * 56
        base_fixed = 4 * 56 * store_cost_night
        base_var_cm = row["Proj. CM @ ₹25 Fee"] + base_fixed
        fee_delta = (sim_fee - 25.0) * base_orders_total
        new_fixed = hubs * 56 * store_cost_night
        new_cm = base_var_cm + fee_delta - new_fixed
        sim_rows.append({
            "City": city,
            "Active Hubs": hubs,
            "Fee (₹)": sim_fee,
            "Orders / Hub-Night": base_orders_total / (hubs * 56),
            "Baseline CM (Mixed)": row["Current Night CM"],
            "Simulated CM (W9–16)": new_cm,
            "Simulated CM / Ord": new_cm / base_orders_total,
        })
    sim_df = pd.DataFrame(sim_rows).sort_values("Simulated CM (W9–16)", ascending=False)
    render_table_with_export(
        sim_df,
        filename="zippto_city_fee_hub_simulation.csv",
        title=f"Simulated 8-Week Night P&L (Fee ₹{sim_fee} · Total CM: {fmt_inr_signed(sim_df['Simulated CM (W9–16)'].sum(), 0)})",
        fmt={
            "Orders / Hub-Night": "{:.1f}",
            "Baseline CM (Mixed)": "₹{:+,.0f}",
            "Simulated CM (W9–16)": "₹{:+,.0f}",
            "Simulated CM / Ord": "₹{:+.2f}",
        },
        key_suffix="city_sim",
    )


def _run_standalone() -> None:
    from dashboard.shell import render_shell

    st.set_page_config(page_title="City Performance — Zippto Night Owl", layout="wide", initial_sidebar_state="collapsed")
    delivered = load_delivered()
    _, filtered, meta, t = render_shell(delivered, default_route=ROUTE)
    with st.container(key="zn_route_view"):
        render_view(delivered, filtered, meta, t)


if __name__ == "__main__":
    _run_standalone()
