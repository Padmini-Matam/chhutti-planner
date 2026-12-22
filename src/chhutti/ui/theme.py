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
        [data-testid="stAppViewContainer"], [data-testid="stHeader"],
        [data-testid="stToolbar"] {background:var(--background) !important;
          color:var(--on-surface) !important;}
        [data-testid="stHeader"] button {background:var(--background) !important;
          color:var(--on-surface) !important;}
        [data-testid="stHeader"] svg {fill:currentColor;}
        [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
        [data-testid="stRadio"] label, [data-testid="stCheckbox"] label,
        [data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p
          {color:var(--on-surface) !important;}
        [data-testid="stRadioOption"] > div > div:first-child
          {background:var(--surface) !important;border:2px solid var(--border) !important;}
        [data-testid="stRadioOption"]:has(input:checked) > div > div:first-child
          {background:var(--primary) !important;border-color:var(--primary) !important;}
        [data-testid="stRadioOption"]:has(input:checked) > div > div:first-child > div
          {background:#FFFFFF !important;}
        [data-testid="stExpander"] details {background:var(--surface) !important;
          color:var(--on-surface) !important;border:1px solid var(--border) !important;
          border-radius:8px;}
        [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p,
        [data-testid="stExpander"] summary span {color:var(--on-surface) !important;}
        [data-testid="stAlert"] {background:var(--surface) !important;
          color:var(--on-surface) !important;border:1px solid var(--border);}
        [data-testid="stAlert"] p {color:var(--on-surface) !important;}
        .stApp input:not([type="radio"]):not([type="checkbox"]), .stApp textarea,
        [data-baseweb="select"] > div, [data-baseweb="input"] > div,
        [data-testid="stFileUploaderDropzone"] {background:var(--surface) !important;
          color:var(--on-surface) !important;border-color:var(--border) !important;}
        [data-baseweb="select"] span, [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] small {color:var(--on-surface) !important;}
        [data-baseweb="popover"], [role="listbox"], [role="dialog"]
          {background:var(--surface) !important;color:var(--on-surface) !important;}
        [role="option"], [data-baseweb="calendar"] {background:var(--surface) !important;
          color:var(--on-surface) !important;}
        [data-testid^="stBaseButton-"] {background:var(--surface) !important;
          color:var(--on-surface) !important;border:1px solid var(--border) !important;}
        [data-testid="stBaseButton-primary"] {background:var(--primary) !important;
          color:#FFFFFF !important;border-color:var(--primary) !important;}
        [data-testid^="stBaseButton-"]:focus-visible, .stApp input:focus-visible,
        .stApp textarea:focus-visible, [data-testid="stExpander"] summary:focus-visible
          {outline:3px solid var(--primary) !important;outline-offset:2px;}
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
