"""Warm Coastal Light multi-palette theme engine for Zippto Night Owl.

Aegean Teal · Deep Pine · Burnt Terracotta · Warm Ochre · Ocean Navy on Warm Alabaster.
Zero purple/indigo clichés, zero dark mode, zero analytical logic.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
CSS_PATH = ASSETS_DIR / "light_vibrant.css"

ROUTE_PALETTES: dict[str, dict[str, str]] = {
    "Overview": {
        "name": "Overview",
        "accent": "#0F766E",      # Aegean Teal
        "accent_2": "#C2593F",    # Burnt Terracotta
        "tint": "#EAF4F2",
        "border": "#B2D8D2",
        "primary": "#0F766E",
        "secondary": "#8F9AA3",
        "pos": "#1E7A56",         # Forest Sage
        "neg": "#B94034",         # Terracotta Crimson
        "warn": "#B7791F",        # Warm Ochre
        "band": "rgba(15, 118, 110, 0.12)",
    },
    "Night vs Day": {
        "name": "Night vs Day",
        "accent": "#1D4E68",      # Deep Ocean Navy (Night)
        "accent_2": "#D97736",    # Warm Apricot / Sienna (Day)
        "tint": "#EDF3F6",
        "border": "#B7CED9",
        "primary": "#1D4E68",
        "secondary": "#D97736",
        "pos": "#1E7A56",
        "neg": "#B94034",
        "warn": "#D97736",
        "band": "rgba(29, 78, 104, 0.12)",
    },
    "City Performance": {
        "name": "City Performance",
        "accent": "#0F766E",      # Aegean Teal
        "accent_2": "#2B6CB0",    # Harbour Blue
        "tint": "#EAF4F2",
        "border": "#B2D8D2",
        "primary": "#2B6CB0",
        "secondary": "#0F766E",
        "pos": "#1E7A56",
        "neg": "#C2593F",         # Terracotta
        "warn": "#B7791F",        # Ochre
        "band": "rgba(15, 118, 110, 0.12)",
    },
    "Customer Behaviour": {
        "name": "Customer Behaviour",
        "accent": "#226A53",      # Forest Pine
        "accent_2": "#B7791F",    # Warm Ochre
        "tint": "#ECF5F1",
        "border": "#B6D9C9",
        "primary": "#226A53",
        "secondary": "#B7791F",
        "pos": "#1E7A56",
        "neg": "#B84357",         # Clay Rose
        "warn": "#B7791F",
        "band": "rgba(34, 106, 83, 0.12)",
    },
    "Experiment Analysis": {
        "name": "Experiment Analysis",
        "accent": "#2C5F8A",      # Steel Slate Blue (Control)
        "accent_2": "#C2593F",    # Burnt Terracotta (Treatment)
        "tint": "#EEF3F8",
        "border": "#BED1E3",
        "primary": "#C2593F",
        "secondary": "#2C5F8A",
        "pos": "#1E7A56",
        "neg": "#B94034",
        "warn": "#B7791F",
        "band": "rgba(44, 95, 138, 0.12)",
    },
    "Forecast & Ask Data": {
        "name": "Forecast & Ask Data",
        "accent": "#1E5C78",      # Harbour Blue
        "accent_2": "#B7791F",    # Warm Ochre
        "tint": "#EDF4F7",
        "border": "#B8D3DE",
        "primary": "#1E5C78",
        "secondary": "#0F766E",
        "pos": "#0F766E",
        "neg": "#B94034",
        "warn": "#B7791F",
        "band": "rgba(30, 92, 120, 0.11)",
    },
}

CITY_COLORS: dict[str, str] = {
    "Bengaluru": "#0F766E",   # Aegean Teal
    "Mumbai": "#2B6CB0",      # Harbour Blue
    "Gurugram": "#B7791F",    # Warm Ochre
    "Hyderabad": "#C2593F",   # Burnt Terracotta
}

BASE_LIGHT: dict[str, str] = {
    "canvas": "#FAF8F5",
    "surface": "#FFFFFF",
    "surface_subtle": "#F3EFE8",
    "border": "#E6E0D5",
    "border_strong": "#D2C9BA",
    "grid": "#EDE8DF",
    "ink": "#182026",
    "muted": "#52606B",
    "subtle": "#6E7B85",
    "hover_bg": "#182026",
    "hover_ink": "#FAF8F5",
    "bar_muted": "#D8D1C5",
}


def get_route_palette(route: str) -> dict[str, str]:
    """Return merged Warm Coastal Light + route-accent token dictionary."""
    pal = ROUTE_PALETTES.get(route, ROUTE_PALETTES["Overview"])
    return {**BASE_LIGHT, **pal}


def load_base_css() -> str:
    """Read assets/light_vibrant.css from disk."""
    return CSS_PATH.read_text(encoding="utf-8")


def inject_light_theme(route: str = "Overview") -> dict[str, str]:
    """Inject base Warm Coastal stylesheet and active route CSS custom properties."""
    tokens = get_route_palette(route)
    css = load_base_css()
    route_vars = (
        f":root{{"
        f"--route-accent:{tokens['accent']};"
        f"--route-accent-2:{tokens['accent_2']};"
        f"--route-tint:{tokens['tint']};"
        f"--route-border:{tokens['border']};"
        f"}}"
    )
    st.markdown(f"<style>{css}\n{route_vars}</style>", unsafe_allow_html=True)
    return tokens
