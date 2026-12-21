"""Escaped, noninteractive cards shared by the Streamlit screens."""

from html import escape

import streamlit as st


def card(title: str, lines: list[str], *, badge: str = "", tone: str = "") -> None:
    """Render a labelled card, escaping all supplied text."""
    badge_html = (
        f'<span class="ch-badge {escape(tone, quote=True)}">{escape(badge)}</span>' if badge else ""
    )
    body = "".join(f'<p class="ch-number">{escape(line)}</p>' for line in lines)
    st.markdown(
        f'<section class="ch-card"><strong>{escape(title)}</strong>{badge_html}{body}</section>',
        unsafe_allow_html=True,
    )
