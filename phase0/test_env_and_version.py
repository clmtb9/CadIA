"""Compatibility launcher for the current P0-01 environment probe."""

import runpy
from pathlib import Path


runpy.run_path(str(Path(__file__).with_name("P0-01.py")), run_name="__main__")
