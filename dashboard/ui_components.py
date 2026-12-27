"""Safe HTML helpers and native/hybrid UI components for Zippto Night Owl.

Guarantees zero visible raw HTML tags:
- Every custom HTML string passes through safe_html() which strips all leading
  indentation and collapses newlines so Markdown can never treat tags as code blocks.
- User- and data-supplied strings passed to HTML slots are escaped via html.escape().
- Verdict cards, expanders, and interactive controls prefer native Streamlit containers.
"""

from __future__ import annotations

import html
from typing import Any, Mapping, Sequence

import pandas as pd
import streamlit as st


def safe_html(markup: str) -> str:
    """Collapse indentation and newlines so CommonMark never leaks tags as code blocks."""
    lines = [line.strip() for line in markup.splitlines() if line.strip()]
    return " ".join(lines)


def esc(value: Any) -> str:
    """HTML-escape any dynamic value before inserting into safe markup."""
    return html.escape(str(value), quote=True)


def render_html(markup: str) -> None:
    """Render validated single-line HTML safely via Streamlit markdown."""
    st.markdown(safe_html(markup), unsafe_allow_html=True)


def render_page_header(kicker: str, title: str, subtitle: str) -> None:
    """Render daylight editorial page header tinted by the active route palette."""
    render_html(
        f'<div class="zn-header-band">'
        f'<div class="zn-kicker">{esc(kicker)}</div>'
        f'<h1 class="zn-page-title">{esc(title)}</h1>'
        f'<div class="zn-page-sub">{esc(subtitle)}</div>'
        f'</div>'
    )


def render_section_header(title: str, scope: str = "") -> None:
    """Render bordered section label with optional route-tinted scope badge."""
    badge = f'<span class="zn-route-badge">{esc(scope)}</span>' if scope else ""
    render_html(
        f'<div class="zn-section-head">'
        f'<h2 class="zn-section-title">{esc(title)}</h2>'
        f'{badge}'
        f'</div>'
    )


def render_active_filter_strip(meta: Mapping[str, Any], total_orders: int, filtered_orders: int) -> None:
    """Display compact active-filter summary pills below the floating command bar."""
    cities = meta.get("cities", [])
    weeks = meta.get("weeks", (9, 16))
    periods = meta.get("periods", ["Night", "Day"])
    hours = meta.get("hours", (0, 23))
    exp = meta.get("exp_groups", ["control", "free_delivery"])

    city_label = "All 4 cities" if len(cities) == 4 else (f"{len(cities)} cities" if cities else "No city selected")
    period_label = "Night + Day" if len(periods) == 2 else (", ".join(periods) if periods else "No period")
    exp_label = "Both arms" if len(exp) == 2 else (", ".join(
        "Free Delivery" if g == "free_delivery" else "Control" for g in exp
    ) if exp else "No arm")

    pills = [
        f'<span class="zn-pill zn-pill-accent">{filtered_orders:,} / {total_orders:,} orders</span>',
        f'<span class="zn-pill">{esc(city_label)}</span>',
        f'<span class="zn-pill">W{int(weeks[0])}–W{int(weeks[1])}</span>',
        f'<span class="zn-pill">{esc(period_label)}</span>',
        f'<span class="zn-pill">{int(hours[0]):02d}:00–{int(hours[1]):02d}:59 IST</span>',
        f'<span class="zn-pill">{esc(exp_label)}</span>',
    ]
    render_html(f'<div class="zn-active-strip">{"".join(pills)}</div>')


def render_verdict_card(
    badge: str,
    headline: str,
    bullets: Sequence[str],
    stat_label: str,
    stat_value: str,
    tone: str = "accent",
    rationale_title: str = "",
    rationale_md: str = "",
) -> None:
    """Render structured executive verdict card using native Streamlit containers & markdown."""
    badge_cls = {
        "pos": "zn-verdict-badge zn-badge-pos",
        "neg": "zn-verdict-badge zn-badge-neg",
        "warn": "zn-verdict-badge zn-badge-warn",
    }.get(tone, "zn-verdict-badge zn-badge-accent")
    stat_cls = f"zn-verdict-stat-val {tone}" if tone in {"pos", "neg", "warn"} else "zn-verdict-stat-val"

    with st.container(border=True):
        c_left, c_right = st.columns([4.2, 1.3], vertical_alignment="center")
        with c_left:
            render_html(f'<span class="{badge_cls}">{esc(badge)}</span>')
            if headline:
                st.markdown(f"**{headline}**")
            if bullets:
                # Pure native markdown bullets — zero raw HTML <ul>/<li> tags!
                st.markdown("\n".join(f"- {b}" for b in bullets))
        with c_right:
            render_html(
                f'<div style="text-align:right;padding-left:0.9rem;border-left:1px solid #E6E0D5;">'
                f'<div class="zn-verdict-stat-lbl">{esc(stat_label)}</div>'
                f'<div class="{stat_cls}">{esc(stat_value)}</div>'
                f'</div>'
            )
        if rationale_title and rationale_md:
            with st.expander(rationale_title, expanded=False):
                st.markdown(rationale_md)


def render_kpi_row(items: Sequence[tuple[str, str, str, str]]) -> None:
    """Render equal-height KPI cards with IBM Plex Mono tabular numerals.

    Each item: (label, value, subcaption, tone) where tone in {'', 'accent', 'pos', 'neg', 'warn', 'neutral'}.
    """
    cols = st.columns(len(items))
    for col, (label, value, sub, tone) in zip(cols, items):
        card_tone = f" tone-{tone}" if tone in {"pos", "neg", "warn", "neutral"} else ""
        sub_tone = f" tone-{tone}" if tone in {"pos", "neg", "warn", "accent"} else ""
        sub_text = esc(sub) if sub else "&nbsp;"
        with col:
            render_html(
                f'<div class="zn-kpi-card{card_tone}">'
                f'<div class="zn-kpi-label">{esc(label)}</div>'
                f'<div class="zn-kpi-value">{esc(value)}</div>'
                f'<div class="zn-kpi-sub{sub_tone}">{sub_text}</div>'
                f'</div>'
            )


def render_callout_native(title: str, body_md: str, tone: str = "info") -> None:
    """Render clean semantic callout using native Streamlit status boxes."""
    text = f"**{title}** — {body_md}"
    if tone == "warn":
        st.warning(text)
    elif tone == "neg":
        st.error(text)
    elif tone == "pos":
        st.success(text)
    else:
        st.info(text)


def render_empty_state(title: str, hint: str) -> None:
    """Graceful empty-filter recovery card using native Streamlit container."""
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.caption(hint)


def render_table_with_export(
    df: pd.DataFrame,
    filename: str,
    title: str = "",
    fmt: Mapping[str, str] | None = None,
    key_suffix: str = "",
    button_label: str = "Export CSV",
) -> None:
    """Render formatted dataframe with right-aligned numeric columns and CSV download."""
    left, right = st.columns([4.2, 1], vertical_alignment="center")
    with left:
        if title:
            st.caption(f"**{title}**")
    with right:
        st.download_button(
            label=button_label,
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=filename,
            mime="text/csv",
            key=f"dl_{filename}_{key_suffix}",
            width="stretch",
        )

    display_obj: Any = df
    if fmt:
        num_cols = [c for c in fmt if c in df.columns]
        styler = df.style.format(dict(fmt))
        if num_cols:
            styler = styler.set_properties(subset=num_cols, **{"text-align": "right", "font-family": "JetBrains Mono, monospace"})
        display_obj = styler
    st.dataframe(display_obj, width="stretch", hide_index=True)


def render_copy_summary_action(summary_text: str, key: str = "copy_exec_summary") -> None:
    """Provide one-click copyable executive summary via popover + download."""
    with st.popover("Copy Executive Summary", width="content"):
        st.caption("Copy the validated text below or download as Markdown.")
        st.code(summary_text, language="markdown")
        st.download_button(
            label="Download Summary (.md)",
            data=summary_text.encode("utf-8"),
            file_name="zippto_executive_summary.md",
            mime="text/markdown",
            key=f"dl_{key}",
        )
