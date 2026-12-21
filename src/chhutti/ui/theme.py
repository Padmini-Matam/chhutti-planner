"""Locally served typography and shared presentation tokens."""

import streamlit as st


def apply_theme() -> None:
    """Install the local design system using the active Streamlit appearance."""
    dark = st.context.theme.get("type") == "dark"
    colors = (
        "--surface:#0B0F0E;--on-surface:#E0E3E1;--muted:#BDC9C6;"
        "--background:#101414;--primary:#80D5CB;--border:#889391;"
        if dark
        else "--surface:#FFFFFF;--on-surface:#181C1C;--muted:#3E4947;"
        "--background:#F7FAF8;--primary:#005C55;--border:#6E7977;"
    )
    st.markdown(
        """<style>
        @font-face {font-family: Instrument;
          src:url('app/static/fonts/InstrumentSans.woff2') format('woff2'); font-weight:400 700;}
        @font-face {font-family: Wix;
          src:url('app/static/fonts/WixMadeforDisplay.woff2') format('woff2'); font-weight:400 800;}
        @font-face {font-family: SourceCode;
          src:url('app/static/fonts/SourceCodePro.woff2') format('woff2'); font-weight:400 700;}
        :root {"""
        + colors
        + """}
        html, body, [class*="st-"] {font-family:Instrument,sans-serif;}
        h1,h2,h3 {font-family:Wix,sans-serif;letter-spacing:-.3px;}
        code {font-family:SourceCode,monospace;}
        .stApp {background:var(--background);color:var(--on-surface);}
        .block-container {max-width:800px;padding-left:16px;padding-right:16px;}
        .ch-card {background:var(--surface);color:var(--on-surface);border:1px solid var(--border);
          border-radius:16px;padding:20px;margin:12px 0;}
        .ch-card p {margin:4px 0;color:var(--on-surface);}
        .ch-card .ch-muted {color:var(--muted);}
        .ch-card strong {font-family:Wix,sans-serif;}
        .ch-number {font-variant-numeric:tabular-nums;}
        .ch-badge {display:inline-block;border-radius:999px;padding:4px 10px;background:#DCFCE7;
          color:#14532D;font-weight:600;}
        .ch-badge.warning {background:#FEF3C7;color:#78350F;}
        .ch-badge.error {background:#FFDAD6;color:#93000A;}
        @media (prefers-reduced-motion: reduce) {* {scroll-behavior:auto !important;
          animation-duration:0.01ms !important;transition-duration:0.01ms !important;}}
        </style>""",
        unsafe_allow_html=True,
    )
