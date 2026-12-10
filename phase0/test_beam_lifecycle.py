"""Compatibility launcher for the current P0-04 test, which is disabled by default."""

import runpy
from pathlib import Path


runpy.run_path(str(Path(__file__).with_name("P0-04.py")), run_name="__main__")
