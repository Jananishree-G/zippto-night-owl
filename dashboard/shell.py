"""Light frosted porcelain Top Command Bar + Right Slide-Over Filter Drawer.

Zero docked left sidebar. Synchronizes route, filters, quick presets, and
per-route vibrant light palettes across all 6 views without flicker.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.theme import inject_light_theme
from dashboard.ui import inject_motion_bridge
from dashboard.ui_components import esc, render_active_filter_strip, render_html

ROUTES: list[str] = [
    "Overview",
    "Night vs Day",
    "City Performance",
    "Customer Behaviour",
    "Experiment Analysis",
    "Forecast & Ask Data",
]

FILTER_STATE_KEY = "zn_filters_applied"
DRAWER_OPEN_KEY = "zn_drawer_open"
ROUTE_STATE_KEY = "zn_active_route"


def _default_filters(df: pd.DataFrame) -> dict:
    return {
        "cities": sorted(df["city"].dropna().unique().tolist()),
        "weeks": (9, int(df["week_num"].max())),
        "periods": ["Night", "Day"],
        "hours": (0, 23),
        "exp_groups": ["control", "free_delivery"],
    }


def _ensure_state(df: pd.DataFrame, default_route: str) -> None:
    if FILTER_STATE_KEY not in st.session_state:
        st.session_state[FILTER_STATE_KEY] = _default_filters(df)
    if DRAWER_OPEN_KEY not in st.session_state:
        st.session_state[DRAWER_OPEN_KEY] = False
    if ROUTE_STATE_KEY not in st.session_state:
        st.session_state[ROUTE_STATE_KEY] = default_route


def _count_active_filters(f: dict, defaults: dict) -> int:
    count = 0
    if set(f["cities"]) != set(defaults["cities"]):
        count += 1
    if tuple(f["weeks"]) != tuple(defaults["weeks"]):
        count += 1
    if set(f["periods"]) != set(defaults["periods"]):
        count += 1
    if tuple(f["hours"]) != tuple(defaults["hours"]):
        count += 1
    if set(f["exp_groups"]) != set(defaults["exp_groups"]):
        count += 1
    return count


def _apply_filters(df: pd.DataFrame, f: dict) -> pd.DataFrame:
    mask = (
        df["city"].isin(f["cities"])
        & df["week_num"].between(f["weeks"][0], f["weeks"][1])
        & df["period"].isin(f["periods"])
        & df["order_hour_ist"].between(f["hours"][0], f["hours"][1])
        & df["experiment_group"].isin(f["exp_groups"])
    )
    return df.loc[mask].copy()


def _set_week_preset(weeks: tuple[int, int]) -> None:
    current = dict(st.session_state[FILTER_STATE_KEY])
    current["weeks"] = weeks
    st.session_state[FILTER_STATE_KEY] = current


def render_shell(
    delivered: pd.DataFrame,
    default_route: str = "Overview",
) -> tuple[str, pd.DataFrame, dict, dict[str, str]]:
    """Render frosted porcelain Top Command Bar, active-filter pills, and right drawer.

    Returns (active_route, filtered_df, filter_meta, active_route_tokens).
    """
    _ensure_state(delivered, default_route)
    active_route = st.session_state[ROUTE_STATE_KEY]
    tokens = inject_light_theme(active_route)

    defaults = _default_filters(delivered)
    applied = st.session_state[FILTER_STATE_KEY]
    filtered = _apply_filters(delivered, applied)
    active_count = _count_active_filters(applied, defaults)

    # --- SPACIOUS TWO-ROW FLOATING COMMAND BAR ---
    with st.container(key="zn_cmd_bar"):
        # Row 1: Brand lockup on the left, Presets + Filters button right-aligned
        c_brand, c_spacer, c_presets, c_flt = st.columns(
            [3.4, 2.2, 2.6, 1.25],
            vertical_alignment="center",
        )

        with c_brand:
            scope_txt = (
                f"W{applied['weeks'][0]}–W{applied['weeks'][1]}  ·  "
                f"{len(applied['cities'])} cities  ·  {len(filtered):,} orders"
            )
            render_html(
                f'<div class="zn-brand">'
                f'<span class="zn-logo">Z</span>'
                f'<div class="zn-brand-stack">'
                f'<span class="zn-brand-title">Zippto Night Owl</span>'
                f'<span class="zn-scope-pill">{esc(scope_txt)}</span>'
                f'</div>'
                f'</div>'
            )

        with c_spacer:
            st.write("")

        with c_presets:
            p1, p2, p3 = st.columns(3)
            max_wk = int(delivered["week_num"].max())
            for col, label, rng, key_id in [
                (p1, "All", (9, max_wk), "zn_preset_all"),
                (p2, "W9–12", (9, 12), "zn_preset_w912"),
                (p3, "W13–16", (13, 16), "zn_preset_w1316"),
            ]:
                is_act = tuple(applied["weeks"]) == rng
                with col:
                    with st.container(key="zn_preset_active" if is_act else key_id):
                        if st.button(label, key=f"btn_{key_id}", width="stretch"):
                            _set_week_preset(rng)
                            st.rerun()

        with c_flt:
            flt_label = f"Filters ({active_count})" if active_count else "Filters"
            with st.container(key="zn_filter_trigger"):
                if st.button(flt_label, key="zn_drawer_open_btn", width="stretch"):
                    st.session_state[DRAWER_OPEN_KEY] = not st.session_state[DRAWER_OPEN_KEY]
                    st.rerun()

        render_html('<div class="zn-cmd-divider"></div>')

        # Row 2: Dedicated full-width navigation pill strip (never cramped)
        route_idx = ROUTES.index(active_route) if active_route in ROUTES else 0
        chosen_route = st.radio(
            "Route",
            options=ROUTES,
            index=route_idx,
            horizontal=True,
            label_visibility="collapsed",
            key="zn_route_radio",
        )
        if chosen_route != active_route:
            st.session_state[ROUTE_STATE_KEY] = chosen_route
            st.rerun()

    # Compact active-filter pill readout under command bar
    render_active_filter_strip(applied, total_orders=len(delivered), filtered_orders=len(filtered))

    # --- RIGHT SLIDE-OVER FILTER DRAWER (368px) ---
    drawer_open = bool(st.session_state[DRAWER_OPEN_KEY])
    if drawer_open:
        render_html('<div class="zn-drawer-backdrop" aria-hidden="true"></div>')
        with st.container(key="zn_filter_drawer"):
            h_left, h_right = st.columns([3, 1], vertical_alignment="center")
            with h_left:
                render_html(
                    '<div class="zn-drawer-kicker">Global Scope</div>'
                    '<div class="zn-drawer-title">Filter Controls</div>'
                )
            with h_right:
                with st.container(key="zn_drawer_close"):
                    if st.button("Close", key="zn_drawer_close_btn", width="stretch"):
                        st.session_state[DRAWER_OPEN_KEY] = False
                        st.rerun()

            draft_cities = list(
                st.pills(
                    "Cities",
                    options=defaults["cities"],
                    default=applied["cities"],
                    selection_mode="multi",
                    key="zn_draft_cities",
                )
                or []
            )
            draft_weeks = st.slider(
                "Week range (Night launch = Week 9)",
                min_value=int(delivered["week_num"].min()),
                max_value=int(delivered["week_num"].max()),
                value=tuple(applied["weeks"]),
                key="zn_draft_weeks",
            )
            draft_periods = list(
                st.pills(
                    "Order period (IST)",
                    options=["Night", "Day"],
                    default=applied["periods"],
                    selection_mode="multi",
                    key="zn_draft_periods",
                )
                or []
            )
            draft_hours = st.slider(
                "Order hour (IST)",
                min_value=0,
                max_value=23,
                value=tuple(applied["hours"]),
                key="zn_draft_hours",
            )
            draft_exp = list(
                st.pills(
                    "Experiment group",
                    options=["control", "free_delivery"],
                    default=applied["exp_groups"],
                    selection_mode="multi",
                    format_func=lambda g: "Free Delivery (₹0)" if g == "free_delivery" else "Control (₹25)",
                    key="zn_draft_exp",
                )
                or []
            )

            draft = {
                "cities": draft_cities,
                "weeks": tuple(draft_weeks),
                "periods": draft_periods,
                "hours": tuple(draft_hours),
                "exp_groups": draft_exp,
            }
            preview_count = len(_apply_filters(delivered, draft))
            is_pending = (
                set(draft["cities"]) != set(applied["cities"])
                or tuple(draft["weeks"]) != tuple(applied["weeks"])
                or set(draft["periods"]) != set(applied["periods"])
                or tuple(draft["hours"]) != tuple(applied["hours"])
                or set(draft["exp_groups"]) != set(applied["exp_groups"])
            )
            dot_cls = "zn-dot pending" if is_pending else "zn-dot"
            status_msg = (
                f"Pending · preview {preview_count:,} orders"
                if is_pending
                else f"Applied · {len(filtered):,} / {len(delivered):,} orders"
            )
            render_html(
                f'<div class="zn-drawer-status">'
                f'<span class="{dot_cls}"></span>'
                f'<span>{esc(status_msg)}</span>'
                f'</div>'
            )

            b_apply, b_reset = st.columns(2)
            with b_apply:
                with st.container(key="zn_drawer_apply"):
                    if st.button("Apply Filters", key="zn_apply_btn", width="stretch"):
                        st.session_state[FILTER_STATE_KEY] = draft
                        st.session_state[DRAWER_OPEN_KEY] = False
                        st.rerun()
            with b_reset:
                if st.button("Reset Filters", key="zn_reset_btn", width="stretch"):
                    st.session_state[FILTER_STATE_KEY] = defaults
                    for k in ("zn_draft_cities", "zn_draft_weeks", "zn_draft_periods", "zn_draft_hours", "zn_draft_exp"):
                        st.session_state.pop(k, None)
                    st.rerun()

            max_dt = pd.to_datetime(delivered["order_date_ist"]).max().strftime("%d %b %Y")
            st.caption(f"Data through {max_dt} IST · Press Esc or click outside to close.")

    inject_motion_bridge(active_route=active_route, drawer_open=drawer_open, routes=ROUTES)
    return active_route, filtered, dict(applied), tokens
