"""Light-themed Plotly chart factory applying each route's vibrant palette.

Enforces clean legends, explicit zero baselines, unified hover tooltips,
IBM Plex Mono tick labels, and generous margins so labels never collide.
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from dashboard.theme import get_route_palette
from dashboard.ui_components import esc, render_html


def style_chart(
    fig: go.Figure,
    route: str = "Overview",
    height: int = 360,
    show_legend: bool = True,
    horizontal_legend: bool = True,
    hovermode: str | None = None,
) -> go.Figure:
    """Apply crisp daylight styling and active route tokens to a Plotly figure."""
    t = get_route_palette(route)
    legend_cfg = (
        dict(
            orientation="h" if horizontal_legend else "v",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
            font=dict(size=11.5, color=t["muted"], family="DM Sans, sans-serif"),
        )
        if show_legend
        else None
    )
    layout_kwargs = dict(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color=t["muted"], family="DM Sans, -apple-system, sans-serif", size=11.5),
        height=height,
        showlegend=show_legend,
        legend=legend_cfg,
        margin=dict(l=56, r=32, t=44 if show_legend else 22, b=48),
        transition=dict(duration=260, easing="cubic-in-out"),
        hoverlabel=dict(
            bgcolor="#182026",
            bordercolor="#182026",
            font=dict(color="#FAF8F5", size=11.5, family="JetBrains Mono, monospace"),
        ),
        xaxis=dict(
            showgrid=False,
            automargin=True,
            linecolor=t["border_strong"],
            tickcolor=t["border"],
            tickfont=dict(color=t["subtle"], size=11, family="JetBrains Mono, monospace"),
            title_font=dict(color=t["muted"], size=11.5, family="DM Sans, sans-serif"),
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor=t["grid"],
            gridwidth=1,
            automargin=True,
            zeroline=True,
            zerolinecolor=t["border_strong"],
            zerolinewidth=1,
            linecolor="rgba(0,0,0,0)",
            tickfont=dict(color=t["subtle"], size=11, family="JetBrains Mono, monospace"),
            title_font=dict(color=t["muted"], size=11.5, family="DM Sans, sans-serif"),
        ),
    )
    if hovermode:
        layout_kwargs["hovermode"] = hovermode
    fig.update_layout(**layout_kwargs)
    return fig


def render_chart_card(
    fig: go.Figure,
    title: str,
    scope: str = "",
    route: str = "Overview",
    height: int = 360,
    show_legend: bool = True,
    hovermode: str | None = None,
) -> None:
    """Render a Plotly chart card with integrated header strip and PNG export toolbar."""
    scope_html = f'<span class="zn-chart-scope">{esc(scope)}</span>' if scope else ""
    render_html(
        f'<div class="zn-chart-head">'
        f'<span class="zn-chart-title">{esc(title)}</span>'
        f'{scope_html}'
        f'</div>'
    )
    st.plotly_chart(
        style_chart(fig, route=route, height=height, show_legend=show_legend, hovermode=hovermode),
        width="stretch",
        config={
            "displayModeBar": "hover",
            "displaylogo": False,
            "toImageButtonOptions": {"format": "png", "scale": 2, "filename": title.lower().replace(" ", "_")},
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        },
    )
