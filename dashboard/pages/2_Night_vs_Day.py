"""Page 2: Night vs. Day Analysis — Electric Violet & Warm Tangerine palette."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.charts import render_chart_card
from dashboard.data_loader import (
    compute_hourly_summary,
    fmt_inr,
    fmt_inr_signed,
    load_delivered,
    load_json_output,
)
from dashboard.ui_components import (
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
    render_verdict_card,
)

ROUTE = "Night vs Day"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render Night vs. Day Comparison view."""
    del delivered
    econ = load_json_output("unit_economics_summary.json")
    sql_results = load_json_output("sql_results.json")

    render_page_header(
        "Unit Economics & Operations · IST Clock",
        "Night vs. Day Comparison",
        "Basket economics, delivery SLA speed vs. promise score, and hourly profitability profiles.",
    )

    if filtered.empty:
        render_empty_state(
            "No orders match the active filters",
            "Open Filters to broaden City, Week, Period, Hour, or Experiment Group selections.",
        )
        return

    night_df = filtered[filtered["is_night"]]
    day_df = filtered[~filtered["is_night"]]

    q5_rows = {
        r["period"]: r
        for r in sql_results["02_answer_all_12_questions.sql"][
            next(k for k in sql_results["02_answer_all_12_questions.sql"] if k.startswith("Q05:"))
        ]
    }
    n_sla = q5_rows["Night"]
    d_sla = q5_rows["Day"]
    speed_gap = n_sla["avg_delivered_minutes"] - d_sla["avg_delivered_minutes"]

    render_verdict_card(
        badge="SLA Speed vs. Score",
        headline="Higher night on-time % does not mean faster delivery.",
        bullets=[
            f"Night deliveries average **{n_sla['avg_delivered_minutes']:.2f} min** vs Day's **{d_sla['avg_delivered_minutes']:.2f} min** ({speed_gap:+.2f} min slower).",
            f"Night scores **{n_sla['on_time_pct']:.2f}%** on-time because its SLA promise is **{n_sla['avg_promised_minutes']:.0f} min** vs Day's **{d_sla['avg_promised_minutes']:.0f} min**.",
        ],
        stat_label="Speed Gap",
        stat_value=f"+{speed_gap:.2f}m",
        tone="warn",
    )

    render_section_header("Basket & SLA Snapshot", f"Filtered · {len(filtered):,} orders")
    render_kpi_row([
        ("Night AOV (GMV)", fmt_inr(night_df["gmv"].mean()) if len(night_df) else "—", f"{len(night_df):,} night orders", "accent"),
        ("Day AOV (GMV)", fmt_inr(day_df["gmv"].mean()) if len(day_df) else "—", f"{len(day_df):,} day orders", "warn"),
        (
            "Night On-Time %",
            f"{100.0 * night_df['is_on_time'].mean():.2f}%" if len(night_df) else "—",
            f"Avg {night_df['delivered_minutes'].mean():.2f}m vs {night_df['promised_minutes'].mean():.0f}m SLA" if len(night_df) else "",
            "pos",
        ),
        (
            "Day On-Time %",
            f"{100.0 * day_df['is_on_time'].mean():.2f}%" if len(day_df) else "—",
            f"Avg {day_df['delivered_minutes'].mean():.2f}m vs {day_df['promised_minutes'].mean():.0f}m SLA" if len(day_df) else "",
            "neutral",
        ),
    ])

    hourly = compute_hourly_summary(filtered)
    render_section_header("Hourly Demand & Unit Profitability", f"Filtered · {len(hourly)} active hours")

    fig_h = make_subplots(specs=[[{"secondary_y": True}]])
    bar_colors = [t["accent"] if p == "Night" else t["bar_muted"] for p in hourly["period"]]
    fig_h.add_bar(
        x=hourly["order_hour_ist"],
        y=hourly["orders"],
        name="Delivered Orders",
        marker_color=bar_colors,
        hovertemplate="Hour %{x:02d}:00 IST<br>Orders: %{y:,}<extra></extra>",
        secondary_y=False,
    )
    fig_h.add_scatter(
        x=hourly["order_hour_ist"],
        y=hourly["cm_per_order"],
        name="CM / Order (₹)",
        mode="lines+markers",
        line=dict(color=t["accent_2"], width=2.5),
        marker=dict(size=6.5, color=t["accent_2"]),
        hovertemplate="Hour %{x:02d}:00 IST<br>CM/Order: ₹%{y:+,.2f}<extra></extra>",
        secondary_y=True,
    )
    fig_h.add_hline(y=0, line_dash="dash", line_color="#94A3B8", line_width=1.2, secondary_y=True)
    fig_h.update_xaxes(title_text="Order Hour (IST)", dtick=1)
    fig_h.update_yaxes(title_text="Delivered Orders", secondary_y=False, gridcolor=t["grid"], automargin=True)
    fig_h.update_yaxes(title_text="CM / Order (₹)", secondary_y=True, showgrid=False, automargin=True)
    render_chart_card(fig_h, "Hourly Order Volume vs. Contribution Margin per Order", f"W{meta['weeks'][0]}–W{meta['weeks'][1]}", route=ROUTE, height=390)
    st.caption("Deep Ocean bars mark the Night window (00:00–03:59 IST). Zero delivered orders occur during 04:00–05:59 IST.")

    col1, col2 = st.columns(2)
    with col1:
        cats = ["Net Revenue", "Rider Cost", "Packaging", "Store Cost", "CM / Order"]
        fig_ue = go.Figure()
        if len(night_df):
            nv = [
                float(night_df["net_revenue"].mean()),
                -float(night_df["rider_cost_per_order"].mean()),
                -float(night_df["packaging_cost"].mean()),
                -float(night_df["night_store_cost_alloc"].mean()),
                float(night_df["contribution_margin"].mean()),
            ]
            fig_ue.add_bar(
                x=cats, y=nv, name="Night", marker_color=t["accent"],
                text=[fmt_inr_signed(v, 1) for v in nv], textposition="outside", cliponaxis=False,
                hovertemplate="Night · %{x}: ₹%{y:+,.2f}<extra></extra>",
            )
        if len(day_df):
            dv = [
                float(day_df["net_revenue"].mean()),
                -float(day_df["rider_cost_per_order"].mean()),
                -float(day_df["packaging_cost"].mean()),
                0.0,
                float(day_df["contribution_margin"].mean()),
            ]
            fig_ue.add_bar(
                x=cats, y=dv, name="Day", marker_color=t["accent_2"],
                text=[fmt_inr_signed(v, 1) for v in dv], textposition="outside", cliponaxis=False,
                hovertemplate="Day · %{x}: ₹%{y:+,.2f}<extra></extra>",
            )
        fig_ue.update_layout(barmode="group", yaxis_title="₹ per Delivered Order")
        render_chart_card(fig_ue, "Per-Order Unit Economics Breakdown", "Filtered", route=ROUTE, height=365)

    with col2:
        fig_ot = make_subplots(specs=[[{"secondary_y": True}]])
        fig_ot.add_scatter(
            x=hourly["order_hour_ist"], y=hourly["on_time_pct"],
            name="On-Time %", mode="lines+markers",
            line=dict(color=t["accent"], width=2.3),
            hovertemplate="Hour %{x:02d}:00 IST<br>On-Time: %{y:.2f}%<extra></extra>",
            secondary_y=False,
        )
        fig_ot.add_scatter(
            x=hourly["order_hour_ist"], y=hourly["avg_delivered_min"],
            name="Avg Delivered (min)", mode="lines",
            line=dict(color=t["accent_2"], width=2.0, dash="dash"),
            hovertemplate="Hour %{x:02d}:00 IST<br>Delivered: %{y:.2f} min<extra></extra>",
            secondary_y=True,
        )
        fig_ot.update_xaxes(title_text="Order Hour (IST)", dtick=1)
        fig_ot.update_yaxes(title_text="On-Time %", range=[55, 95], secondary_y=False, automargin=True)
        fig_ot.update_yaxes(title_text="Minutes", range=[5, 16], showgrid=False, secondary_y=True, automargin=True)
        render_chart_card(fig_ot, "On-Time Rate & Delivery Speed by Hour", "Dual Axis", route=ROUTE, height=365, hovermode="x unified")

    tab_hourly, tab_pnl = st.tabs(["Hourly Unit Economics Detail", "Global P&L Breakdown (W9–16)"])
    with tab_hourly:
        q_hr = st.text_input("Filter hourly table (type period e.g. Night/Day or hour number)", key="hr_search")
        hourly_tbl = hourly.rename(columns={
            "order_hour_ist": "Hour (IST)",
            "period": "Period",
            "orders": "Orders",
            "aov": "AOV (₹)",
            "on_time_pct": "On-Time %",
            "avg_delivered_min": "Avg Deliv (min)",
            "net_rev": "Net Rev / Ord",
            "rider_cost": "Rider Cost",
            "store_cost": "Store Cost",
            "cm_per_order": "CM / Ord",
        })[[
            "Hour (IST)", "Period", "Orders", "AOV (₹)", "On-Time %",
            "Avg Deliv (min)", "Net Rev / Ord", "Rider Cost", "Store Cost", "CM / Ord",
        ]].copy()
        hourly_tbl["Margin Status"] = hourly_tbl["CM / Ord"].apply(
            lambda v: "Profitable" if v > 0 else ("Breakeven" if v == 0 else "Loss")
        )
        if q_hr.strip():
            needle = q_hr.strip().lower()
            mask = (
                hourly_tbl["Period"].str.lower().str.contains(needle, na=False)
                | hourly_tbl["Hour (IST)"].astype(str).str.contains(needle, na=False)
                | hourly_tbl["Margin Status"].str.lower().str.contains(needle, na=False)
            )
            hourly_tbl = hourly_tbl.loc[mask]

        render_table_with_export(
            hourly_tbl,
            filename="zippto_hourly_unit_economics.csv",
            title="Searchable Hourly Economics Table (Click Column Headers to Sort)",
            fmt={
                "Orders": "{:,}", "AOV (₹)": "₹{:,.2f}", "On-Time %": "{:.2f}%",
                "Avg Deliv (min)": "{:.2f}", "Net Rev / Ord": "₹{:,.2f}",
                "Rider Cost": "₹{:,.2f}", "Store Cost": "₹{:,.2f}", "CM / Ord": "₹{:+,.2f}",
            },
            key_suffix="hourly",
        )

    with tab_pnl:
        n_p = econ["night_since_launch"]
        d_p = econ["day_since_launch"]
        pnl_df = pd.DataFrame([
            {"Line Item": "Delivered Orders", "Night (Total)": f"{n_p['orders']:,}", "Night (/Ord)": "—", "Day (Total)": f"{d_p['orders']:,}", "Day (/Ord)": "—"},
            {"Line Item": "Gross GMV", "Night (Total)": fmt_inr(n_p["gross_gmv"], 0), "Night (/Ord)": fmt_inr(n_p["aov_gmv"]), "Day (Total)": fmt_inr(d_p["gross_gmv"], 0), "Day (/Ord)": fmt_inr(d_p["aov_gmv"])},
            {"Line Item": "Discounts", "Night (Total)": fmt_inr(-n_p["total_discount"], 0), "Night (/Ord)": fmt_inr(-n_p["total_discount"] / n_p["orders"]), "Day (Total)": fmt_inr(-d_p["total_discount"], 0), "Day (/Ord)": fmt_inr(-d_p["total_discount"] / d_p["orders"])},
            {"Line Item": "Goods Margin (22%)", "Night (Total)": fmt_inr(n_p["goods_margin_22pct"], 0), "Night (/Ord)": fmt_inr(n_p["goods_margin_22pct"] / n_p["orders"]), "Day (Total)": fmt_inr(d_p["goods_margin_22pct"], 0), "Day (/Ord)": fmt_inr(d_p["goods_margin_22pct"] / d_p["orders"])},
            {"Line Item": "Delivery Fees", "Night (Total)": fmt_inr(n_p["delivery_fee"], 0), "Night (/Ord)": fmt_inr(n_p["delivery_fee"] / n_p["orders"]), "Day (Total)": fmt_inr(d_p["delivery_fee"], 0), "Day (/Ord)": fmt_inr(d_p["delivery_fee"] / d_p["orders"])},
            {"Line Item": "Net Revenue", "Night (Total)": fmt_inr(n_p["net_revenue"], 0), "Night (/Ord)": fmt_inr(n_p["net_revenue_per_order"]), "Day (Total)": fmt_inr(d_p["net_revenue"], 0), "Day (/Ord)": fmt_inr(d_p["net_revenue_per_order"])},
            {"Line Item": "Rider Cost", "Night (Total)": fmt_inr(-n_p["rider_cost"], 0), "Night (/Ord)": fmt_inr(-n_p["rider_cost_per_order"]), "Day (Total)": fmt_inr(-d_p["rider_cost"], 0), "Day (/Ord)": fmt_inr(-d_p["rider_cost_per_order"])},
            {"Line Item": "Packaging Cost", "Night (Total)": fmt_inr(-n_p["packaging_cost"], 0), "Night (/Ord)": fmt_inr(-n_p["packaging_cost_per_order"]), "Day (Total)": fmt_inr(-d_p["packaging_cost"], 0), "Day (/Ord)": fmt_inr(-d_p["packaging_cost_per_order"])},
            {"Line Item": "Night Store Cost (896 SN)", "Night (Total)": fmt_inr(-n_p["night_store_cost"], 0), "Night (/Ord)": fmt_inr(-n_p["night_store_cost_per_order"]), "Day (Total)": "₹0", "Day (/Ord)": "₹0.00"},
            {"Line Item": "Contribution Margin", "Night (Total)": fmt_inr_signed(n_p["total_cm"], 0), "Night (/Ord)": fmt_inr_signed(n_p["cm_per_order"]), "Day (Total)": fmt_inr_signed(d_p["total_cm"], 0), "Day (/Ord)": fmt_inr_signed(d_p["cm_per_order"])},
            {"Line Item": "CM After Refund Margin (22%)", "Night (Total)": fmt_inr_signed(n_p["total_cm_after_refunds"], 0), "Night (/Ord)": fmt_inr_signed(n_p["cm_after_refunds_per_order"]), "Day (Total)": fmt_inr_signed(d_p["total_cm_after_refunds"], 0), "Day (/Ord)": fmt_inr_signed(d_p["cm_after_refunds_per_order"])},
        ])
        render_table_with_export(pnl_df, filename="zippto_global_pnl_w9_w16.csv", title="Global P&L Breakdown (W9–16)", key_suffix="pnl")


def _run_standalone() -> None:
    from dashboard.shell import render_shell

    st.set_page_config(page_title="Night vs Day — Zippto Night Owl", layout="wide", initial_sidebar_state="collapsed")
    delivered = load_delivered()
    _, filtered, meta, t = render_shell(delivered, default_route=ROUTE)
    with st.container(key="zn_route_view"):
        render_view(delivered, filtered, meta, t)


if __name__ == "__main__":
    _run_standalone()
