"""Page 6: Forecast & Ask Data — Sapphire, Amber & Slate-Teal palette."""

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
    build_grounded_qa_bank,
    fmt_inr_signed,
    fmt_p_value,
    load_csv_output,
    load_delivered,
    load_json_output,
)
from dashboard.ui_components import (
    render_callout_native,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
)

ROUTE = "Forecast & Ask Data"


def render_view(
    delivered: pd.DataFrame,
    filtered: pd.DataFrame,
    meta: dict,
    t: dict[str, str],
) -> None:
    """Render Forecast (with scenario overlays) & grounded Ask-the-Data explorer."""
    del delivered, filtered, meta
    bonus = load_json_output("bonus_analysis.json")
    econ = load_json_output("unit_economics_summary.json")
    exp = load_json_output("experiment_analysis.json")
    clean_log = load_json_output("cleaning_log.json", folder="processed")
    reconcil = load_json_output("reconciliation.json")["python_answers"]

    fc_meta = bonus["bonus_2_forecast_4w_night"]
    actuals = load_csv_output("daily_night_actuals.csv")
    fc = load_csv_output("forecast_4w_night.csv")
    qa_bank = build_grounded_qa_bank(reconcil, econ, exp, clean_log, fc_meta)

    render_page_header(
        "Outlook & Grounded Exploration · Harbour Blue & Ochre",
        "Forecast & Ask Data",
        "Four-week baseline forecast with strategic scenario overlays, plus a strictly data-grounded Q&A explorer.",
    )

    tab_fc, tab_qa = st.tabs(["Four-Week Demand Forecast", "Ask the Data"])

    with tab_fc:
        render_section_header("Baseline Forecast Summary", "Weeks 17–20 · 28 Days")
        render_kpi_row([
            ("4-Week Base Forecast", f"{fc_meta['total_4w_forecast_orders']:,.0f}", "Projected night orders", "accent"),
            ("Holdout MAPE (W15–16)", f"{fc_meta['backtest_mape_pct']:.2f}%", f"MAE: {fc_meta['backtest_mae_orders_per_day']:.1f} orders/day", "pos"),
            ("Holdout RMSE", f"{fc_meta['backtest_rmse_orders_per_day']:.1f}", "Orders per day error", "neutral"),
            ("Linear Trend Slope", f"{fc_meta['linear_trend_orders_per_day']:.2f} / day", f"p = {fmt_p_value(fc_meta['linear_trend_p_value'])} (mild decay)", "warn"),
        ])

        # Scenario multipliers derived purely from observed experiment / city shares
        pm = exp["primary_metric"]
        mixed_rate = (pm["control_night_orders"] + pm["free_delivery_night_orders"]) / (pm["control_users"] + pm["free_delivery_users"])
        ctrl_volume_factor = pm["control_rate"] / mixed_rate
        show_scenarios = st.pills(
            "Scenario overlays",
            options=["₹25 Fee (Control Rate)", "Hub Consolidation (Keep BLR+MUM+2×HYD/GUR)"],
            default=["₹25 Fee (Control Rate)"],
            selection_mode="multi",
            key="fc_scenarios",
        ) or []

        fig_fc = go.Figure()
        fig_fc.add_scatter(
            x=actuals["date"], y=actuals["actual_night_orders"],
            name="Actuals (W9–16)", mode="lines",
            line=dict(color=t["accent"], width=2.4),
            hovertemplate="%{x}<br>Actual: %{y:,} orders<extra></extra>",
        )
        fig_fc.add_scatter(
            x=fc["date"], y=fc["forecast_night_orders"],
            name="Base Forecast (DoW)", mode="lines",
            line=dict(color="#0F766E", width=2.2, dash="dash"),
            hovertemplate="%{x}<br>Base: %{y:.1f} orders<extra></extra>",
        )
        fig_fc.add_scatter(
            x=list(fc["date"]) + list(fc["date"])[::-1],
            y=list(fc["upper_95"]) + list(fc["lower_95"])[::-1],
            fill="toself", fillcolor=t["band"], line=dict(color="rgba(0,0,0,0)"),
            name="95% Prediction Band", hoverinfo="skip",
        )
        if "₹25 Fee (Control Rate)" in show_scenarios:
            fig_fc.add_scatter(
                x=fc["date"], y=fc["forecast_night_orders"] * ctrl_volume_factor,
                name="₹25 Fee Trajectory", mode="lines",
                line=dict(color="#B7791F", width=2.0, dash="dot"),
                hovertemplate="%{x}<br>₹25 Fee Est: %{y:.1f} orders<extra></extra>",
            )
        if "Hub Consolidation (Keep BLR+MUM+2×HYD/GUR)" in show_scenarios:
            # Conservative illustrative range showing volume under consolidated footprint (~90% of Control volume)
            fig_fc.add_scatter(
                x=fc["date"], y=fc["forecast_night_orders"] * ctrl_volume_factor * 0.90,
                name="Consolidated Footprint (Illustrative 90%)", mode="lines",
                line=dict(color="#B94034", width=1.8, dash="dashdot"),
                hovertemplate="%{x}<br>Consolidated Est: %{y:.1f} orders<extra></extra>",
            )
        fig_fc.update_layout(xaxis_title="Date (IST)", yaxis_title="Night Orders / Day")
        render_chart_card(fig_fc, "Daily Night Orders: Actuals, Base Forecast & Scenarios", "95% Band", route=ROUTE, height=380, hovermode="x unified")

        col_w, col_l = st.columns([1.05, 1.15])
        with col_w:
            wk_fc = pd.DataFrame(fc_meta["weekly_forecast"]).rename(columns={
                "week_num": "Week", "forecast_orders": "Base Forecast",
                "lower_95": "Lower 95%", "upper_95": "Upper 95%",
            })
            wk_fc["₹25 Fee Est."] = wk_fc["Base Forecast"] * ctrl_volume_factor
            render_table_with_export(
                wk_fc,
                filename="zippto_forecast_weeks_17_20.csv",
                title="Weekly Forecast Totals",
                fmt={"Base Forecast": "{:,.0f}", "Lower 95%": "{:,.0f}", "Upper 95%": "{:,.0f}", "₹25 Fee Est.": "{:,.0f}"},
                key_suffix="fc_wk",
            )
        with col_l:
            lim_md = "\n".join(f"- {item}" for item in fc_meta["limitations"])
            lim_md += f"\n- **Mild decay signal:** {fc_meta['linear_trend_orders_per_day']:.3f} orders/day (p = {fmt_p_value(fc_meta['linear_trend_p_value'])})."
            with st.container(border=True):
                st.markdown("**Model Limitations**")
                st.markdown(lim_md)

    with tab_qa:
        render_section_header("Grounded Ask-the-Data", "Validated Pipeline Outputs Only")
        st.caption("Click a suggested prompt chip or search by keyword. All numbers trace to SQL-reconciled JSON outputs.")

        chip_map = {
            "Profitability": "Is late-night delivery making or losing money?",
            "Free Delivery": "Should Zippto continue free delivery at night?",
            "Worst City": "Which city has the most negative night contribution margin?",
            "Net GMV Rank": "What is the Net GMV ranking by city since launch?",
            "Data Quality": "How many duplicate and UTC rows were found in the raw data?",
            "SLA & Refunds": "What are the AOV, on-time %, and refund rate (Night vs Day)?",
            "4-Wk Forecast": "What is the 4-week night order forecast?",
        }
        chosen_chip = st.pills("Suggested prompts", options=list(chip_map.keys()), default="Profitability", key="qa_chip")
        query_text = st.text_input(
            "Or search by keyword",
            placeholder="Try: margin, free delivery, hyderabad, gmv, aov, refund, utc, forecast",
            key="qa_search_input",
        )

        matches = []
        if query_text.strip():
            ql = query_text.lower()
            matches = [
                item for item in qa_bank
                if any(kw in ql for kw in item["keywords"]) or ql in item["question"].lower()
            ]
            if not matches:
                render_callout_native(
                    "No verified metric matched",
                    "Select a suggested prompt chip above or try keywords such as margin, free delivery, city, gmv, aov, refund, duplicate, utc, or forecast.",
                    tone="info",
                )
        elif chosen_chip:
            target_q = chip_map[chosen_chip]
            matches = [item for item in qa_bank if item["question"] == target_q]
        else:
            matches = [qa_bank[0]]

        export_lines = []
        for idx, item in enumerate(matches):
            with st.container(border=True):
                c_q, c_dl = st.columns([4.4, 1], vertical_alignment="center")
                with c_q:
                    st.markdown(f"**{item['question']}**")
                with c_dl:
                    card_md = (
                        f"## {item['question']}\n\n"
                        f"**Result:** {item['answer']}\n\n"
                        f"**Supporting data:** {item['supporting']}\n\n"
                        f"**Limitation:** {item['limitation']}\n"
                    )
                    st.download_button(
                        "Export Card",
                        data=card_md.encode("utf-8"),
                        file_name=f"zippto_qa_{idx + 1}.md",
                        mime="text/markdown",
                        key=f"dl_qa_card_{idx}_{hash(item['question']) & 0xffff}",
                        width="stretch",
                    )
                st.markdown(item["answer"])
                st.caption(f"**Supporting data / provenance:** {item['supporting']}")
                st.caption(f"**Limitation:** {item['limitation']}")
            export_lines.append(item["answer"])

        # Compact quick reference metric snapshot table below Ask Data
        with st.expander("Metric provenance quick reference (SQL Q01–Q12)", expanded=False):
            prov_df = pd.DataFrame([
                {"Query": "Q01", "Metric": "Delivered orders (16 wks)", "Value": f"{reconcil['Q01_delivered_all_16w']:,}"},
                {"Query": "Q03", "Metric": "Night order share (W9–16)", "Value": f"{reconcil['Q03_night_share_pct']:.2f}%"},
                {"Query": "Q06", "Metric": "Night / Day CM per order", "Value": f"{fmt_inr_signed(reconcil['Q06_cm_night_per_order'])} / {fmt_inr_signed(reconcil['Q06_cm_day_per_order'])}"},
                {"Query": "Q07", "Metric": "Worst night city", "Value": f"{reconcil['Q07_worst_city']} ({fmt_inr_signed(reconcil['Q07_city_cm_night'][reconcil['Q07_worst_city']])})"},
                {"Query": "Q08", "Metric": "Night repeat rate", "Value": f"{reconcil['Q08_night_repeat_rate_pct']:.2f}%"},
                {"Query": "Q10", "Metric": "Duplicate order rows removed", "Value": f"{reconcil['Q10_dups_removed']:,}"},
                {"Query": "Q11", "Metric": "Raw UTC rows", "Value": f"{reconcil['Q11_utc_raw_rows']:,}"},
                {"Query": "Q12", "Metric": "Experiment lift", "Value": f"+{reconcil['Q12_exp_lift_pct']:.2f}% ({reconcil['Q12_exp_free_delivery_rate']:.4f} vs {reconcil['Q12_exp_control_rate']:.4f})"},
            ])
            render_table_with_export(prov_df, filename="zippto_metric_provenance.csv", title="Reconciled SQL Source Outputs", key_suffix="qa_prov")


def _run_standalone() -> None:
    from dashboard.shell import render_shell

    st.set_page_config(page_title="Forecast & Ask Data — Zippto Night Owl", layout="wide", initial_sidebar_state="collapsed")
    delivered = load_delivered()
    _, filtered, meta, t = render_shell(delivered, default_route=ROUTE)
    with st.container(key="zn_route_view"):
        render_view(delivered, filtered, meta, t)


if __name__ == "__main__":
    _run_standalone()
