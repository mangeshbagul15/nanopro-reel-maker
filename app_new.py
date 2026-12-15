"""Streamlit app entry point (app_new.py).

Serves the "NanoPro Reel Maker v2.5 (Enterprise Edition)" dashboard
defined in studio_v24.py alongside Classic Studio in app.py.
"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "studio_v24.py"), run_name="__main__")
