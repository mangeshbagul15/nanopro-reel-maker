"""Streamlit multipage: Visual Style Engine Studio (additive page — app.py untouched)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from core.auth import enforce_login
from core.visual_style_engine import render_style_engine_ui

st.set_page_config(
    page_title="NanoPro — Visual Style Engine Studio",
    page_icon="🎨",
    layout="wide",
)

enforce_login()

st.markdown("#### 🎨 Visual Style Engine — Token Studio")
st.caption(
    "Style Token Registry · Asset Sprite Library · Layout Slots · seekToFrame Motion Preview. "
    "Fully additive — the main studio page is untouched."
)

render_style_engine_ui()
