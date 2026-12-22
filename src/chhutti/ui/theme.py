"""Bundled typography and shared presentation tokens."""

from base64 import b64encode
from importlib.resources import files

import streamlit as st


def _font_face(family: str, filename: str, weights: str) -> str:
    resource = files("chhutti.ui").joinpath("fonts", filename)
    data = b64encode(resource.read_bytes()).decode("ascii")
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
        /* P12 visual review: shared header, cards and native controls. */
        .block-container {max-width:896px;padding:20px 16px 48px;}
        .ch-header {border:0;padding:0;background:#F7FAF8;color:#181C1C;}
        .ch-logo {width:36px;height:36px;border-radius:8px;}
        .ch-header-chip {display:block;background:#F1F4F3;color:#3E4947;
          border:1px solid rgba(189,201,198,.4);padding:4px 12px;
          font:500 12px/14px Instrument,sans-serif;max-width:100%;overflow:hidden;
          white-space:nowrap;text-overflow:ellipsis;}
        .st-key-shared-header [data-testid="stHorizontalBlock"] {align-items:center;gap:8px;}
        .st-key-shared-header [data-testid="stColumn"]:last-child {text-align:right;}
        .st-key-shared-header [data-testid="stColumn"]:last-child
          [data-testid="stMarkdownContainer"] {text-align:right;}
        .st-key-ch-nav [role="radiogroup"] {background:#F1F4F3;
          border:1px solid rgba(189,201,198,.4);border-radius:9999px;padding:4px;gap:4px;
          width:max-content;}
        .st-key-ch-nav [data-testid="stRadioOption"] {background:transparent;
          padding:4px 16px;color:#3E4947;font:600 12px/16px Instrument,sans-serif;}
        .st-key-ch-nav [data-testid="stRadioOption"] p {font:600 12px/16px Instrument,sans-serif;}
        .st-key-ch-nav [data-testid="stRadioOption"]:has(input:checked)
          {background:#FFFFFF;color:#005C55!important;box-shadow:0 1px 2px #0000000d;}
        .st-key-ch-nav [data-testid="stRadioOption"]:has(input:checked) p
          {color:#005C55!important;}
        .st-key-date-control {max-width:240px;}
        .st-key-welcome-body {max-width:576px;margin-inline:auto;}
        .ch-illustration {height:160px;min-height:0;border-radius:20px;
          background:#F1F4F3;border:1px solid rgba(189,201,198,.4);
          box-shadow:0 1px 2px #0000000d;}
        .ch-welcome h2 {letter-spacing:-.5px;}
        .st-key-welcome-actions button {padding:12px 24px!important;
          font:600 14px/20px Instrument,sans-serif!important;}
        .st-key-welcome-actions [data-testid="stBaseButton-secondary"]
          {color:#005C55!important;border-color:#BDC9C6!important;}
        .ch-status {border-radius:20px;box-shadow:0 1px 2px #0000000d;gap:12px;flex-wrap:wrap;}
        .ch-status > div:first-child {flex:1 1 0;min-width:0;}
        .ch-status.warning {border-color:rgba(180,83,9,.4);}
        .ch-status .ch-badge {padding:4px 12px;}
        .ch-status .ch-badge svg {width:12px;height:12px;vertical-align:-1px;margin-right:4px;}
        .ch-status-scope {flex-basis:100%;border-top:1px solid rgba(189,201,198,.4);
          padding-top:8px;color:#3E4947;font:400 14px/20px Instrument,sans-serif;
          display:flex;align-items:center;gap:4px;}
        .ch-status-scope svg {width:16px;height:16px;color:#005C55;}
        .ch-gauge {width:112px;height:112px;}
        .ch-gauge-label {font:600 18px/24px Wix,sans-serif;}
        .warning .ch-gauge-label {color:#B45309;}
        .error .ch-gauge-label {color:#BA1A1A;}
        .ch-gauge-label small {font:500 12px/14px Instrument,sans-serif;}
        .st-key-overview-metrics .ch-tile {padding:16px;min-height:0;
          box-shadow:0 1px 2px #0000000d;}
        .st-key-overview-metrics .ch-tile strong {font:600 22px/28px Wix,sans-serif;}
        .ch-subject {padding:16px;border-radius:16px;border-color:rgba(189,201,198,.4);
          box-shadow:0 1px 2px #0000000d;}
        .ch-subject.error {border-color:rgba(186,26,26,.3);}
        .ch-subject-head {display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;}
        .ch-subject-head strong {font:600 16px/22px Instrument,sans-serif;}
        .ch-subject-head span {font:600 16px/22px Wix,sans-serif;}
        .ch-subject.error .ch-subject-head span {color:#BA1A1A;}
        .ch-subject.success .ch-subject-head span {color:#15803D;}
        [class*="st-key-subject-normal-"],[class*="st-key-subject-error-"]
          {background:#FFF;border:1px solid rgba(189,201,198,.4)!important;
           border-radius:16px!important;padding:16px;box-shadow:0 1px 2px #0000000d;}
        [class*="st-key-subject-error-"] {border-color:rgba(186,26,26,.3)!important;}
        [class*="st-key-subject-"] .ch-subject
          {border:0;padding:0;margin:0;box-shadow:none;}
        [class*="st-key-subject-"] [data-testid="stAlert"]
          {border:0!important;background:transparent!important;padding:0!important;}
        .ch-progress,.ch-progress span {height:10px;}
        .ch-subject.error .ch-progress span {background:#BA1A1A;}
        .ch-subject.success .ch-progress span {background:#15803D;}
        .ch-progress i {height:16px;top:-4px;border-left:2px solid #181C1C;}
        .st-key-planner-form,.st-key-setup-card-rules,.st-key-setup-card-semester,
        .st-key-setup-card-timetable,.st-key-setup-card-snapshot,
        .st-key-setup-card-cancellations,.st-key-setup-card-backup {
          border-radius:20px!important;padding:16px;border-color:rgba(189,201,198,.4)!important;
          box-shadow:0 1px 2px #0000000d;}
        .st-key-planner-form h2,.st-key-setup-card-rules h2,.st-key-setup-card-semester h2,
        .st-key-setup-card-timetable h2,.st-key-setup-card-snapshot h2,
        .st-key-setup-card-cancellations h2 {font:600 18px/24px Wix,sans-serif!important;
          padding:0!important;}
        .st-key-setup-card-semester [data-testid="stForm"]
          {border:0!important;padding:0!important;border-radius:0!important;}
        .st-key-setup-card-rules [data-testid="stHorizontalBlock"] {flex-wrap:nowrap;}
        .st-key-setup-card-rules [data-testid="stColumn"] {min-width:0!important;}
        .ch-stepper {display:grid;grid-template-columns:repeat(4,1fr);gap:4px;padding:8px;
          background:#FFF;color:#3E4947;border:1px solid rgba(189,201,198,.4);
          border-radius:20px;box-shadow:0 1px 2px #0000000d;}
        .ch-stepper .ch-step {display:flex;flex-direction:column;align-items:center;gap:4px;
          padding:4px;border-radius:16px;font:500 12px/14px Instrument,sans-serif;}
        .ch-stepper .ch-step.active {background:rgba(0,92,85,.1);color:#005C55;}
        .ch-step-number {display:grid;place-items:center;width:24px;height:24px;
          border-radius:50%;background:#E5E9E7;color:#181C1C;}
        .ch-step.active .ch-step-number {background:#005C55;color:#FFF;}
        .ch-chip {padding:4px 8px;font:500 12px/14px Instrument,sans-serif;}
        .st-key-sample-actions {background:#F1F4F3;border-radius:16px;padding:12px;}
        .st-key-sample-actions [data-testid="stHorizontalBlock"] {gap:8px;}
        .st-key-sample-actions button {min-height:32px;padding:4px 12px!important;}
        .st-key-sample-actions button p {font:600 12px/16px Instrument,sans-serif!important;}
        .st-key-verdict-card-success,.st-key-verdict-card-warning,.st-key-verdict-card-error
          {border-radius:20px!important;padding:24px;box-shadow:0 1px 2px #0000000d;}
        .st-key-verdict-card-success {background:rgba(220,252,231,.6)!important;
          border:1px solid rgba(21,128,61,.3)!important;}
        .st-key-verdict-card-warning {background:rgba(254,243,199,.6)!important;
          border:1px solid rgba(180,83,9,.3)!important;}
        .st-key-verdict-card-error {background:rgba(255,218,214,.6)!important;
          border:1px solid rgba(186,26,26,.3)!important;}
        .st-key-verdict-card-success [data-testid="stAlert"],
        .st-key-verdict-card-warning [data-testid="stAlert"],
        .st-key-verdict-card-error [data-testid="stAlert"] {background:transparent!important;}
        .st-key-verdict-card-success [data-testid="stAlertContainer"],
        .st-key-verdict-card-warning [data-testid="stAlertContainer"],
        .st-key-verdict-card-error [data-testid="stAlertContainer"]
          {background:transparent!important;}
        .st-key-rule-note {background:rgba(254,243,199,.6);border-radius:16px;
          padding:12px 16px;}
        .st-key-rule-note [data-testid="stAlert"],
        .st-key-rule-note [data-testid="stAlertContainer"]
          {background:transparent!important;border:0!important;padding:0!important;}
        .st-key-rule-note [data-testid="stAlert"] p
          {font:600 12px/16px Instrument,sans-serif!important;color:#78350F!important;}
        .st-key-rule-note [data-testid="stExpander"] details
          {background:transparent!important;border:0!important;}
        .st-key-journey .ch-tile {background:#FFF;padding:12px;min-height:0;
          border-radius:16px;box-shadow:0 1px 2px #0000000d;}
        .st-key-journey .ch-tile strong {font:600 18px/24px Wix,sans-serif;}
        .st-key-missed-card h3 {font:600 16px/22px Instrument,sans-serif!important;padding:0;}
        .st-key-missed-card [data-testid="stMarkdownContainer"] p
          {padding:8px 0;border-bottom:1px solid rgba(189,201,198,.4);}
        .st-key-leave-type [role="radiogroup"] {display:grid;grid-template-columns:repeat(3,1fr);
          gap:8px;}
        .st-key-leave-type [data-testid="stRadioOption"] {background:#F1F4F3;
          border:1px solid rgba(189,201,198,.5);border-radius:12px;padding:8px;}
        .st-key-leave-type [data-testid="stRadioOption"] > div > div:first-child {display:none;}
        .st-key-leave-type [data-testid="stRadioOption"]:has(input:checked)
          {background:#005C55;color:#FFF;}
        .st-key-leave-type [data-testid="stRadioOption"]:has(input:checked) p
          {color:#FFF!important;}
        .st-key-leave-type [data-testid="stRadioOption"]:has(input:focus-visible),
        .st-key-setup-card-snapshot [data-testid="stRadioOption"]:has(input:focus-visible)
          {outline:3px solid #005C55;outline-offset:2px;}
        .st-key-setup-card-snapshot [role="radiogroup"] {display:grid;
          grid-template-columns:repeat(3,1fr);gap:4px;padding:4px;background:#F1F4F3;
          border-radius:16px;}
        .st-key-setup-card-snapshot [data-testid="stRadioOption"] {padding:8px 4px;
          border-radius:12px;background:transparent;}
        .st-key-setup-card-snapshot [data-testid="stRadioOption"] > div > div:first-child
          {display:none;}
        .st-key-setup-card-snapshot [data-testid="stRadioOption"]:has(input:checked)
          {background:#FFF;box-shadow:0 1px 2px #0000000d;}
        .st-key-setup-card-snapshot [data-testid="stRadioOption"]:has(input:checked) p
          {color:#005C55!important;}
        .st-key-setup-card-snapshot [data-testid="stRadioOption"] p
          {font:500 12px/14px Instrument,sans-serif;}
        .st-key-setup-card-timetable [data-testid="stForm"] {background:#F1F4F3;
          border-radius:16px;padding:12px;}
        .st-key-setup-card-timetable h3 {font:600 18px/24px Wix,sans-serif!important;}
        .st-key-setup-card-semester [data-baseweb="input"] > div,
        .st-key-planner-form [data-baseweb="input"] > div,
        .st-key-setup-card-rules [data-baseweb="select"] > div
          {background:#F1F4F3!important;border:1px solid #BDC9C6!important;
           border-radius:12px!important;}
        [data-testid="stExpander"] summary p {font:600 12px/16px Instrument,sans-serif!important;}
        [class*="st-key-math-"] details,.st-key-date-control details,
        .st-key-rule-note-compact details {
          background:transparent!important;border:0!important;border-radius:0!important;}
        [class*="st-key-math-"] summary,.st-key-date-control summary,
        .st-key-rule-note-compact summary {
          background:transparent!important;color:#005C55!important;padding:4px 0!important;}
        [class*="st-key-math-"] summary p,.st-key-date-control summary p,
        .st-key-rule-note-compact summary p,[class*="st-key-math-"] summary span,
        .st-key-date-control summary span,.st-key-rule-note-compact summary span
          {color:#005C55!important;}
        [class*="st-key-math-"] summary:focus-visible,
        .st-key-date-control summary:focus-visible,
        .st-key-rule-note-compact summary:focus-visible {outline:3px solid #005C55!important;
          outline-offset:2px;}
        .st-key-recent-classes {background:#FFF;border:1px solid rgba(189,201,198,.4)!important;
          border-radius:20px!important;padding:16px;box-shadow:0 1px 2px #0000000d;}
        .st-key-recent-classes h3 {font:600 18px/24px Wix,sans-serif!important;padding:0;}
        .ch-estimate-caption {font:600 12px/16px Instrument,sans-serif;color:#3E4947;}
        @media(max-width:767px) {
          .st-key-shared-header [data-testid="stHorizontalBlock"] {flex-wrap:wrap;}
          .st-key-shared-header [data-testid="stColumn"] {min-width:0!important;}
          .st-key-shared-header [data-testid="stColumn"]:nth-child(1)
            {order:1;width:auto!important;flex:1 1 35%!important;min-height:32px;}
          .st-key-shared-header [data-testid="stColumn"]:nth-child(2)
            {order:3;width:100%!important;flex:1 1 100%!important;}
          .st-key-shared-header [data-testid="stColumn"]:nth-child(3)
            {order:2;width:auto!important;flex:1 1 55%!important;}
          .ch-header-chip {max-width:100%;}
          .ch-logo {width:32px;height:32px;border-radius:8px;}
          .ch-welcome h2 {letter-spacing:-.4px;}
          .ch-status h2 {font-weight:600;}.ch-status p {font:400 14px/20px Instrument,sans-serif;}
          .ch-gauge {width:96px;height:96px;}
          .st-key-overview-metrics .ch-tile {padding:12px;}
          .st-key-overview-metrics .ch-tile strong {font:600 18px/24px Wix,sans-serif;}
          .st-key-overview-metrics .ch-tile strong.ch-nowrap
            {font-size:14px;white-space:nowrap;overflow-wrap:normal;}
        }
        @media (prefers-reduced-motion: reduce) {* {scroll-behavior:auto !important;
          animation-duration:0.01ms !important;transition-duration:0.01ms !important;}}
        </style>""",
        unsafe_allow_html=True,
    )
