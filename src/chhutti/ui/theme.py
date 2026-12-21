"""Bundled typography and shared presentation tokens."""

from base64 import b64encode
from pathlib import Path

import streamlit as st


def _font_face(family: str, filename: str, weights: str) -> str:
    path = Path(__file__).resolve().parents[3] / "static" / "fonts" / filename
    data = b64encode(path.read_bytes()).decode("ascii")
    return (
        f"@font-face {{font-family:{family};src:url(data:font/woff2;base64,{data}) "
        f"format('woff2');font-weight:{weights};}}"
    )


def apply_theme() -> None:
    """Install the bundled light design system."""
    colors = (
        "--surface:#FFFFFF;--on-surface:#181C1C;--muted:#3E4947;"
        "--background:#F7FAF8;--primary:#005C55;--border:#6E7977;"
    )
    st.markdown(
        "<style>"
        + _font_face("Instrument", "InstrumentSans.woff2", "400 700")
        + _font_face("Wix", "WixMadeforDisplay.woff2", "400 800")
        + _font_face("SourceCode", "SourceCodePro.woff2", "400 700")
        + ":root {"
        + colors
        + """}
        html, body, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button
          {font-family:Instrument,sans-serif;}
        .stApp h1,.stApp h2,.stApp h3 {font-family:Wix,sans-serif !important;
          letter-spacing:-.3px;}
        .stApp code {font-family:SourceCode,monospace !important;}
        [data-testid="stCaptionContainer"] {opacity:1 !important;}
        [data-testid="stCaptionContainer"] p {color:var(--muted) !important;}
        .stApp {background:var(--background);color:var(--on-surface);}
        .block-container {max-width:800px;padding-left:16px;padding-right:16px;}
        .ch-card {background:var(--surface);color:var(--on-surface);border:1px solid var(--border);
          border-radius:16px;padding:20px;margin:12px 0;}
        .ch-card p {margin:4px 0;color:var(--on-surface);}
        .ch-card .ch-muted {color:var(--muted);}
        .ch-card strong {font-family:Wix,sans-serif;}
        .ch-number {font-variant-numeric:tabular-nums;}
        .ch-badge {display:inline-block;border-radius:999px;padding:4px 10px;margin-left:8px;
          background:#DCFCE7;
          color:#14532D;font-weight:600;}
        .ch-badge.warning {background:#FEF3C7;color:#78350F;}
        .ch-badge.error {background:#FFDAD6;color:#93000A;}
        @media (prefers-reduced-motion: reduce) {* {scroll-behavior:auto !important;
          animation-duration:0.01ms !important;transition-duration:0.01ms !important;}}
        </style>""",
        unsafe_allow_html=True,
    )
