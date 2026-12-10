"""Streamlit entry point for Chhutti."""

from pathlib import Path

import streamlit as st

from chhutti.ui.setup import render_setup

st.set_page_config(page_title="Chhutti")
render_setup(Path(__file__).resolve().parent / "rule_packs")
