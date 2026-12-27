"""Presentation-only facade & JS motion bridge for Zippto Night Owl.

Re-exports light-vibrant helpers from theme.py, ui_components.py, and charts.py.
Contains zero dark-mode themes and zero analytical calculations.
"""

from __future__ import annotations

import json
from typing import Sequence

import streamlit as st

from dashboard.charts import render_chart_card, style_chart
from dashboard.theme import CITY_COLORS, ROUTE_PALETTES, get_route_palette, inject_light_theme

# Backwards-compatible token export for untouched dashboard/data_loader.py
PALETTE = {
    **get_route_palette("Overview"),
    "sidebar_text": "#0F172A",
}
from dashboard.ui_components import (
    esc,
    render_active_filter_strip,
    render_callout_native,
    render_copy_summary_action,
    render_empty_state,
    render_html,
    render_kpi_row,
    render_page_header,
    render_section_header,
    render_table_with_export,
    render_verdict_card,
    safe_html,
)

__all__ = [
    "CITY_COLORS",
    "PALETTE",
    "ROUTE_PALETTES",
    "esc",
    "get_route_palette",
    "inject_light_theme",
    "inject_motion_bridge",
    "render_active_filter_strip",
    "render_callout_native",
    "render_chart_card",
    "render_copy_summary_action",
    "render_empty_state",
    "render_html",
    "render_kpi_row",
    "render_page_header",
    "render_section_header",
    "render_table_with_export",
    "render_verdict_card",
    "safe_html",
    "style_chart",
]


def inject_motion_bridge(active_route: str, drawer_open: bool, routes: Sequence[str]) -> None:
    """Attach sliding active pill, Esc/outside-click drawer dismiss, and mobile dock.

    Uses Streamlit 1.69 st.iframe (zero deprecation warnings) and safely no-ops in tests.
    """
    routes_json = json.dumps(list(routes))
    active_json = json.dumps(active_route)
    drawer_flag = "true" if drawer_open else "false"
    html_doc = f"""
    <script>
    (function() {{
      try {{
        const doc = window.parent.document;
        if (!doc) return;

        // 1. Sliding active nav pill
        const navGroup = doc.querySelector('.st-key-zn_cmd_bar div[role="radiogroup"]');
        if (navGroup) {{
          const labels = Array.from(navGroup.querySelectorAll('label'));
          const activeName = {active_json};
          const activeLabel = labels.find(l => {{
            const inp = l.querySelector('input[type="radio"]');
            return inp && inp.checked;
          }}) || labels.find(l => (l.innerText || '').trim() === activeName);

          labels.forEach(l => l.setAttribute('data-zn-active', l === activeLabel ? 'true' : 'false'));

          if (activeLabel) {{
            let pill = navGroup.querySelector('.zn-sliding-pill');
            if (!pill) {{
              pill = doc.createElement('div');
              pill.className = 'zn-sliding-pill';
              navGroup.insertBefore(pill, navGroup.firstChild);
            }}
            navGroup.setAttribute('data-zn-pill-ready', '1');
            const rect = activeLabel.getBoundingClientRect();
            const parentRect = navGroup.getBoundingClientRect();
            const left = rect.left - parentRect.left + navGroup.scrollLeft - 3;
            pill.style.width = rect.width + 'px';
            pill.style.transform = 'translateX(' + left + 'px)';
          }}
        }}

        // 2. Escape & backdrop click dismiss for filter drawer
        if (window.parent.__znEscBound) {{
          doc.removeEventListener('keydown', window.parent.__znEscBound);
        }}
        window.parent.__znEscBound = function(e) {{
          if (e.key === 'Escape' && {drawer_flag}) {{
            const closeBtn = doc.querySelector('.st-key-zn_drawer_close button');
            if (closeBtn) closeBtn.click();
          }}
        }};
        doc.addEventListener('keydown', window.parent.__znEscBound);

        const backdrop = doc.querySelector('.zn-drawer-backdrop');
        if (backdrop && !backdrop.dataset.znBound) {{
          backdrop.dataset.znBound = '1';
          backdrop.addEventListener('click', function() {{
            const closeBtn = doc.querySelector('.st-key-zn_drawer_close button');
            if (closeBtn) closeBtn.click();
          }});
        }}

        // 3. Compact mobile floating micro-dock
        const routes = {routes_json};
        const activeName = {active_json};
        let dock = doc.querySelector('.zn-mobile-dock');
        if (!dock) {{
          dock = doc.createElement('nav');
          dock.className = 'zn-mobile-dock';
          dock.setAttribute('aria-label', 'Route navigation');
          doc.body.appendChild(dock);
        }}
        dock.innerHTML = '';
        const shortNames = {{
          'Overview': 'Overview',
          'Night vs Day': 'Night/Day',
          'City Performance': 'Cities',
          'Customer Behaviour': 'Users',
          'Experiment Analysis': 'A/B Test',
          'Forecast & Ask Data': 'Forecast',
        }};
        routes.forEach((rt) => {{
          const btn = doc.createElement('button');
          btn.className = 'zn-dock-item' + (rt === activeName ? ' active' : '');
          btn.textContent = shortNames[rt] || rt;
          btn.addEventListener('click', () => {{
            const grp = doc.querySelector('.st-key-zn_cmd_bar div[role="radiogroup"]');
            if (!grp) return;
            const target = Array.from(grp.querySelectorAll('label')).find(
              l => (l.innerText || '').trim() === rt
            );
            if (target) target.click();
          }});
          dock.appendChild(btn);
        }});
      }} catch (err) {{}}
    }})();
    </script>
    """
    st.iframe(html_doc, width=1, height=1)
