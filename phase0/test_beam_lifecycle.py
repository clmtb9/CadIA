"""Compatibility launcher for the current P0-04 test, which is disabled by default."""

import runpy
from pathlib import Path


runpy.run_path(str(Path(__file__).with_name("p0_04_beam_orientation.py")), run_name="__main__")
