"""Compatibility launcher for the current P0-01 environment probe."""

import runpy
from pathlib import Path


runpy.run_path(str(Path(__file__).with_name("p0_01_environment.py")), run_name="__main__")
