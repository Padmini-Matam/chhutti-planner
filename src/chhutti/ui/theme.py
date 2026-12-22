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
        [data-testid="stHeader"] {visibility:hidden;}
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
        .block-container {max-width:800px;padding:20px 16px 48px;}
        .ch-header {display:flex;align-items:center;justify-content:space-between;gap:12px;
          padding:4px 0 14px;border-bottom:1px solid #D7DBD9;color:#181C1C;background:#F7FAF8;}
        .ch-brand {display:flex;align-items:center;gap:8px;font:600 18px Wix,sans-serif;}
        .ch-logo {display:grid;place-items:center;width:38px;height:38px;border-radius:11px;
          background:#005C55;color:#FFFFFF;flex-shrink:0;}
        .ch-logo svg {width:23px;height:23px;}
        .ch-header-chip {background:#EBEFED;color:#3E4947;border:1px solid #BDC9C6;
          border-radius:999px;padding:6px 10px;font:500 12px Instrument,sans-serif;}
        .st-key-ch-nav [data-testid="stRadioOption"] {border-radius:999px;padding:8px 20px;
          background:#EBEFED;color:#3E4947;}
        .st-key-ch-nav [data-testid="stRadioOption"]:has(input:checked)
          {background:#005C55;color:#FFFFFF !important;}
        .st-key-ch-nav [data-testid="stRadioOption"]:has(input:checked) p
          {color:#FFFFFF !important;}
        .st-key-ch-nav [data-testid="stRadioOption"] > div > div:first-child {display:none;}
        .st-key-ch-nav [data-testid="stRadioOption"]:has(input:focus-visible)
          {outline:3px solid #005C55;outline-offset:2px;}
        .st-key-ch-nav [role="radiogroup"] {gap:6px;}
        .st-key-welcome-actions button, .st-key-sample-actions button
          {border-radius:999px !important;}
        .ch-illustration {display:grid;place-items:center;min-height:180px;border-radius:20px;
          background:#EBEFED;color:#005C55;border:1px solid #D7DBD9;margin:8px 0 20px;}
        .ch-welcome {color:#181C1C;background:#F7FAF8;}
        .ch-welcome h2 {font:700 40px/46px Wix,sans-serif;margin:0 0 8px;}
        .ch-welcome p {font:400 16px/24px Instrument,sans-serif;color:#3E4947;}
        .ch-privacy {font:400 12px/18px Instrument,sans-serif;color:#3E4947;
          background:#F7FAF8;margin-top:48px;display:flex;gap:8px;align-items:flex-start;}
        .ch-privacy svg {width:16px;height:16px;flex-shrink:0;}
        .ch-card {background:var(--surface);color:var(--on-surface);border:1px solid #D7DBD9;
          border-radius:16px;padding:20px;margin:8px 0;box-shadow:0 2px 10px rgba(24,28,28,.04);}
        .ch-card p {margin:4px 0;color:var(--on-surface);}
        .ch-card .ch-muted {color:var(--muted);}
        .ch-card strong {font-family:Wix,sans-serif;}
        .ch-number {font-variant-numeric:tabular-nums;}
        .ch-badge {display:inline-block;border-radius:999px;padding:4px 10px;margin-left:8px;
          background:#DCFCE7;
          color:#14532D;font-weight:600;}
        .ch-badge.warning {background:#FEF3C7;color:#78350F;}
        .ch-badge.error {background:#FFDAD6;color:#93000A;}
        .ch-status {display:flex;justify-content:space-between;align-items:center;gap:18px;
          border-color:#BDC9C6;padding:24px;}
        .ch-status.warning {border-color:#E5B78E;}
        .ch-status.error {border-color:#E1A7A1;}
        .ch-status .ch-badge {margin:0 0 10px;}
        .ch-status h2 {font:700 28px/34px Wix,sans-serif;margin:0 0 8px;color:#181C1C;}
        .ch-status p {color:#3E4947;}
        .ch-gauge {position:relative;width:110px;height:110px;flex-shrink:0;}
        .ch-gauge svg {width:100%;height:100%;}
        .ch-gauge circle {fill:none;stroke-width:8;}
        .ch-gauge-track {stroke:#E5E9E7;}.ch-gauge-value {stroke:#005C55;stroke-linecap:round;}
        .warning .ch-gauge-value {stroke:#B45309;}.error .ch-gauge-value {stroke:#BA1A1A;}
        .ch-gauge .ch-gauge-tick {stroke:#181C1C;stroke-width:12;}
        .ch-gauge-label {position:absolute;inset:0;display:flex;flex-direction:column;
          justify-content:center;align-items:center;color:#181C1C;
          font:600 15px Instrument,sans-serif;}
        .ch-gauge-label small {font:500 10px Instrument,sans-serif;color:#3E4947;}
        .ch-tile {min-height:100px;display:flex;flex-direction:column;
          justify-content:center;gap:4px;}
        .ch-tile span,.ch-tile small,.ch-subject small {font:500 12px/16px Instrument,sans-serif;
          color:#3E4947;}
        .ch-tile strong {font:600 20px/26px Wix,sans-serif;color:#181C1C;}
        .ch-tile.success {background:#DCFCE7;border-color:#15803D;}
        .ch-tile.success strong,.ch-tile.success span,.ch-tile.success small {color:#14532D;}
        .ch-tile.warning {background:#FEF3C7;border-color:#B45309;}
        .ch-tile.warning strong,.ch-tile.warning span,.ch-tile.warning small {color:#78350F;}
        .ch-tile.error {background:#FFDAD6;border-color:#BA1A1A;}
        .ch-tile.error strong,.ch-tile.error span,.ch-tile.error small {color:#93000A;}
        .ch-progress {position:relative;height:8px;border-radius:999px;background:#E5E9E7;
          margin:10px 0;}
        .ch-progress span {display:block;height:8px;border-radius:999px;background:#0F766E;}
        .ch-progress i {position:absolute;top:-3px;height:14px;border-left:2px solid #181C1C;}
        .st-key-setup-card-rules, .st-key-setup-card-semester, .st-key-setup-card-timetable,
        .st-key-setup-card-snapshot, .st-key-setup-card-cancellations,
        .st-key-setup-card-backup, .st-key-planner-form {background:#FFFFFF !important;
          border:1px solid #D7DBD9 !important;border-radius:16px !important;padding:16px;}
        .st-key-missed-card {background:#FFFFFF !important;color:#181C1C !important;
          border:1px solid #D7DBD9 !important;border-radius:16px !important;padding:16px;}
        .st-key-verdict-card-success,.st-key-verdict-card-warning,.st-key-verdict-card-error
          {border-radius:16px !important;padding:20px;}
        .st-key-verdict-card-success {background:#DCFCE7 !important;color:#14532D !important;}
        .st-key-verdict-card-warning {background:#FEF3C7 !important;color:#78350F !important;}
        .st-key-verdict-card-error {background:#FFDAD6 !important;color:#93000A !important;}
        .st-key-verdict-card-success [data-testid="stAlert"]
          {background:#DCFCE7 !important;border:0;}
        .st-key-verdict-card-warning [data-testid="stAlert"]
          {background:#FEF3C7 !important;border:0;}
        .st-key-verdict-card-error [data-testid="stAlert"]
          {background:#FFDAD6 !important;border:0;}
        .st-key-verdict-card-success [data-testid="stAlertContentSuccess"] p,
        .st-key-verdict-card-warning [data-testid="stAlertContentWarning"] p,
        .st-key-verdict-card-error [data-testid="stAlertContentError"] p
          {font:600 22px/28px Wix,sans-serif;}
        .st-key-verdict-card-success [data-testid="stAlertContentSuccess"] p
          {color:#14532D !important;}
        .st-key-verdict-card-warning [data-testid="stAlertContentWarning"] p
          {color:#78350F !important;}
        .st-key-verdict-card-error [data-testid="stAlertContentError"] p
          {color:#93000A !important;}
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]),
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"])
          {background:#F1F4F3 !important;color:#3E4947 !important;border-radius:12px;}
        [data-testid="stAlertContentInfo"] p {color:#3E4947 !important;}
        .ch-stepper {display:flex;justify-content:space-between;gap:4px;padding:12px;
          background:#EBEFED;color:#3E4947;border-radius:16px;font:600 12px Instrument,sans-serif;}
        .ch-stepper span {text-align:center;flex:1;}
        .ch-chip {display:inline-block;border-radius:999px;background:#FEF3C7;color:#78350F;
          padding:4px 10px;font:600 12px Instrument,sans-serif;}
        .ch-rule-detail {color:#3E4947 !important;background:#FFFFFF;margin:4px 0;}
        [data-testid="stAlert"] {border-radius:12px !important;}
        [data-testid="stAlert"]:has([data-testid="stAlertContainer"])
          {background:#F1F4F3;color:#3E4947;}
        @media (max-width:600px) {.ch-welcome h2 {font-size:32px;line-height:38px;}
          .ch-status {padding:16px;}.ch-status h2 {font-size:22px;line-height:28px;}
          .ch-gauge {width:88px;height:88px;}.ch-header-chip {max-width:60%;}
          .st-key-overview-metrics [data-testid="stHorizontalBlock"]
            {flex-wrap:nowrap !important;}
          .st-key-overview-metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]
            {width:auto !important;flex:1 1 0 !important;min-width:0 !important;}
          .st-key-overview-metrics .ch-tile {padding:10px;overflow-wrap:anywhere;}
          .st-key-overview-metrics .ch-tile strong {font-size:16px;line-height:21px;}
          .st-key-sample-actions [data-testid="stHorizontalBlock"] {flex-wrap:nowrap !important;}
          .st-key-sample-actions [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]
            {width:auto !important;flex:1 1 0 !important;min-width:0 !important;}
          .st-key-sample-actions button p {font-size:12px;line-height:16px;}
          .st-key-sample-actions .stMarkdownEllipsis, .st-key-sample-actions button p
            {white-space:normal !important;overflow:visible !important;
             text-overflow:clip !important;}
          .st-key-journey [data-testid="stHorizontalBlock"] {flex-wrap:wrap;}
          .st-key-journey [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]
            {width:calc(50% - 8px) !important;flex:1 1 calc(50% - 8px) !important;
             min-width:0 !important;}}
        @media (prefers-reduced-motion: reduce) {* {scroll-behavior:auto !important;
          animation-duration:0.01ms !important;transition-duration:0.01ms !important;}}
        </style>""",
        unsafe_allow_html=True,
    )
