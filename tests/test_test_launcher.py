import tempfile
from pathlib import Path

from phase3.CADIA_TEST_LAUNCHER import discover_tests


def test_launcher_discovers_p0_p3_and_ignores_other_files():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "phase0").mkdir()
        (root / "phase3").mkdir()
        (root / "phase0" / "P0-01.py").write_text("print('p0')", encoding="utf-8")
        (root / "phase0" / "P0-01" / "P0-01.py").parent.mkdir()
        (root / "phase0" / "P0-01" / "P0-01.py").write_text("print('nested')", encoding="utf-8")
        (root / "phase3" / "P3-01.py").write_text("print('p3')", encoding="utf-8")
        (root / "phase3" / "CADIA_TEST_LAUNCHER.py").write_text("", encoding="utf-8")
        (root / "phase3" / "helper.py").write_text("", encoding="utf-8")

        tests = discover_tests(root)

    names = [name for name, _ in tests]
    assert names == ["P0-01", "P3-01"]
