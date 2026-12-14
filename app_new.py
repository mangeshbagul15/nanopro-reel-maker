"""Streamlit app entry point (app_new.py).

Serves the new "NanoPro Reel Maker v2.4 (Enterprise Edition)" dashboard
defined in studio_v24.py. The previous app_new.py code is preserved
untouched in app_new_classic.py.
"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "studio_v24.py"), run_name="__main__")
