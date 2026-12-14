"""Streamlit Cloud entry point.

This app (deployed at nanopro-reel-maker-8502.streamlit.app) now serves the
new "NanoPro Reel Maker v2.4 (Enterprise Edition)" dashboard in studio_v24.py.

The previous dashboard is preserved untouched in app_classic.py.
"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "studio_v24.py"), run_name="__main__")
