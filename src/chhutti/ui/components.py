"""Escaped, noninteractive cards shared by the Streamlit screens."""

import re
from datetime import date
from decimal import Decimal
from html import escape

import streamlit as st

from chhutti.engine.models import BucketResult

PRIVACY_NOTICE = (
    "Nothing is saved on the server. To continue later, download your backup and load it "
    "next time. You can change anything in Setup at any time."
)

_CALENDAR = """<svg viewBox="0 0 24 24" aria-hidden="true" fill="none"
 stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
 <rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/>
 <path d="m9 15 2 2 4-4"/></svg>"""
_STATUS_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">'
    '<circle cx="12" cy="12" r="10"/><path d="M12 7v6m0 4h.01" '
    'stroke="white" stroke-width="2" stroke-linecap="round"/></svg>'
)
_SCHOOL_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
    'stroke-width="2"><path d="m2 9 10-5 10 5-10 5L2 9Zm4 3v5c3 3 9 3 12 0v-5"/></svg>'
)


def _literal_shortcodes(text: str) -> str:
    # Streamlit preprocesses material icons and emoji even in ordinary Markdown text.
    return re.sub(
        r":(?:material/|streamlit:)?[\w\\+-]+:",
        lambda match: match[0].replace(":", "&#58;"),
        text,
    )


def plain_markdown(text: str) -> str:
    """Escape text interpolated into Streamlit's Markdown-rendering widgets."""
    # Keep unexpected line breaks from forming new Markdown blocks, even in an error message.
    text = " ".join(text.splitlines())
    escaped = re.sub(
        r"([\\\[\]<>*_\x60~$|!#&]|:(?=//)|(?<=www)\.|(?<=\w)@(?=\w))",
        lambda match: "\\" + match.group(0),
        text,
        flags=re.IGNORECASE,
    )
    escaped = re.sub(r"^(\s*(?:\d+)?)([+.\-)])(?=\s)", r"\1\\\2", escaped)
    return _literal_shortcodes(escaped)


def plain_html(text: str) -> str:
    """Keep user text literal even when it contains Markdown or blank lines."""
    return _literal_shortcodes(
        escape(text)
        .replace("\r", "&#13;")
        .replace("\n", "&#10;")
        .replace("[", "&#91;")
        .replace("]", "&#93;")
    )


def header(label: str | None, cutoff: date | None) -> None:
    """Render the brand."""
    st.markdown(
        f'<div class="ch-header"><div class="ch-brand"><span class="ch-logo">{_CALENDAR}'
        "</span><strong>Chhutti</strong></div></div>",
        unsafe_allow_html=True,
    )


def header_chip(label: str | None, cutoff: date | None) -> None:
    """Render the current rule and cutoff when available."""
    if label and cutoff:
        text = f"{label} · Cutoff {cutoff:%d %b %Y}"
        st.markdown(
            f'<span class="ch-header-chip" title="{plain_html(text)}" '
            f'aria-label="{plain_html(text)}">{plain_html(text)}</span>',
            unsafe_allow_html=True,
        )


def privacy_footer() -> None:
    """Show the accurate session privacy notice as a small footer."""
    st.markdown(
        '<footer class="ch-privacy"><svg viewBox="0 0 24 24" aria-hidden="true" '
        'fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="10" '
        'width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>'
        f"<span>{PRIVACY_NOTICE} No name or account needed. "
        "Your data is processed temporarily in server memory during this session.</span></footer>",
        unsafe_allow_html=True,
    )


def _pct(value: Decimal) -> str:
    return f"{value:f}".rstrip("0").rstrip(".") if "." in f"{value:f}" else f"{value:f}"


def gauge(bucket: BucketResult) -> str:
    """Return a labelled SVG using traced percentages without deriving new values."""
    if bucket.quality != "exact" or bucket.display_pct is None:
        return ""
    value, threshold = _pct(bucket.display_pct), _pct(bucket.threshold_pct)
    return (
        f'<div class="ch-gauge"><svg viewBox="0 0 100 100" role="img" '
        f'aria-label="Attendance {value} percent; minimum {threshold} percent">'
        '<circle cx="50" cy="50" r="40" pathLength="100" class="ch-gauge-track"/>'
        f'<circle cx="50" cy="50" r="40" pathLength="100" class="ch-gauge-value" '
        f'stroke-dasharray="{value} 100" transform="rotate(-90 50 50)"/>'
        f'<circle cx="50" cy="50" r="40" pathLength="100" class="ch-gauge-tick" '
        f'stroke-dasharray="0 {threshold} 1 100" transform="rotate(-90 50 50)"/>'
        f'</svg><div class="ch-gauge-label"><strong>{value}%</strong>'
        f"<small>min {threshold}%</small></div></div>"
    )


def status_card(
    badge: str,
    headline: str,
    detail: str,
    tone: str,
    bucket: BucketResult | None,
    *,
    estimate_caption: str = "",
) -> None:
    """Display an accessible status, with a gauge only for exact attendance."""
    ring = gauge(bucket) if bucket is not None else ""
    st.markdown(
        f'<section class="ch-card ch-status {escape(tone, quote=True)}"><div>'
        f'<span class="ch-badge {escape(tone, quote=True)}">'
        f"{_STATUS_ICON}{plain_html(badge)}</span>"
        f"<h2>{plain_html(headline)}</h2>"
        + (
            f'<p class="ch-estimate-caption">{plain_html(estimate_caption)}</p>'
            if estimate_caption
            else ""
        )
        + f"<p>{plain_html(detail)}</p></div>{ring}"
        + (
            f'<div class="ch-status-scope">{_SCHOOL_ICON}'
            "Your college counts all subjects together.</div>"
            if bucket is not None
            else ""
        )
        + "</section>",
        unsafe_allow_html=True,
    )


def metric_tile(
    label: str, value: str, detail: str = "", *, tone: str = "", nowrap: bool = False
) -> None:
    """Render an escaped, noninteractive metric tile."""
    value_class = ' class="ch-nowrap"' if nowrap else ""
    st.markdown(
        f'<section class="ch-card ch-tile {escape(tone, quote=True)}">'
        f"<span>{plain_html(label)}</span>"
        f"<strong{value_class}>{plain_html(value)}</strong><small>{plain_html(detail)}</small></section>",
        unsafe_allow_html=True,
    )


def subject_card(name: str, bucket: BucketResult, attendance: str, detail: str = "") -> None:
    """Show an exact subject's traced value and threshold, or an unplotted range."""
    bar = ""
    if bucket.quality == "exact" and bucket.display_pct is not None:
        value, threshold = _pct(bucket.display_pct), _pct(bucket.threshold_pct)
        bar = (
            f'<div class="ch-progress" role="img" aria-label="{value}% attendance; '
            f'minimum {threshold}%"><span style="width:{value}%"></span>'
            f'<i style="left:{threshold}%"></i></div>'
        )
    tone = "error" if bucket.threshold_met is False else "success" if bucket.threshold_met else ""
    st.markdown(
        f'<section class="ch-card ch-subject {tone}"><div class="ch-subject-head">'
        f"<strong>{plain_html(name)}</strong><span>{plain_html(attendance)}</span></div>{bar}"
        f"<small>Normal threshold · {_pct(bucket.threshold_pct)}%</small>"
        f'<p class="ch-subject-detail">{plain_html(detail)}</p></section>',
        unsafe_allow_html=True,
    )


def card(title: str, lines: list[str], *, badge: str = "", tone: str = "") -> None:
    """Render a labelled card, escaping all supplied text."""
    badge_html = (
        f'<span class="ch-badge {escape(tone, quote=True)}">{plain_html(badge)}</span>'
        if badge
        else ""
    )
    body = "".join(f'<p class="ch-number">{plain_html(line)}</p>' for line in lines)
    st.markdown(
        f'<section class="ch-card"><strong>{plain_html(title)}</strong>'
        f"{badge_html}{body}</section>",
        unsafe_allow_html=True,
    )
