"""Unified zero-sidebar SPA shell & router for Zippto Night Owl.

Renders the floating glassmorphic Top Command Bar, Right Slide-Over Filter Drawer,
and fluidly dispatches all 6 analytical views without multipage reload flicker.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import load_delivered
from dashboard.shell import render_shell
from dashboard.views_overview import render_view as render_overview

st.set_page_config(
    page_title="Zippto Night Owl — Late-Night Delivery Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _load_page_module(filename: str) -> ModuleType:
    """Dynamically load a dashboard/pages/*.py view module by filename."""
    path = PROJECT_ROOT / "dashboard" / "pages" / filename
    spec = importlib.util.spec_from_file_location(f"zn_page_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load view module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@st.cache_resource(show_spinner=False)
def _get_view_dispatch() -> dict:
    return {
        "Overview": render_overview,
        "Night vs Day": _load_page_module("2_Night_vs_Day.py").render_view,
        "City Performance": _load_page_module("3_City_Performance.py").render_view,
        "Customer Behaviour": _load_page_module("4_Customer_Behaviour.py").render_view,
        "Experiment Analysis": _load_page_module("5_Experiment_Analysis.py").render_view,
        "Forecast & Ask Data": _load_page_module("6_Forecast_and_Ask_Data.py").render_view,
    }


def main() -> None:
    delivered = load_delivered()
    active_route, filtered, meta, t = render_shell(delivered, default_route="Overview")
    dispatch = _get_view_dispatch()
    renderer = dispatch.get(active_route, render_overview)
    with st.container(key="zn_route_view"):
        renderer(delivered, filtered, meta, t)


if __name__ == "__main__":
    main()
