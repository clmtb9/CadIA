import io
import sys
import tempfile
from pathlib import Path

import pytest

from phase3.CADIA_TEST_LAUNCHER import (
    CadIATestLauncher,
    LauncherInstallationError,
    TeeOutput,
    discover_tests,
    main,
    run_test_script,
    validate_cadwork_plugin_path,
)


def test_launcher_discovers_p0_p3_and_ignores_other_files():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "phase0").mkdir()
        (root / "phase3" / "CADIA_LAUNCHER").mkdir(parents=True)
        (root / "phase0" / "P0-01.py").write_text("print('p0')", encoding="utf-8")
        (root / "phase0" / "P0-01" / "P0-01.py").parent.mkdir()
        (root / "phase0" / "P0-01" / "P0-01.py").write_text("print('nested')", encoding="utf-8")
        (root / "phase3" / "P3-01.py").write_text("print('p3')", encoding="utf-8")
        (root / "phase3" / "CADIA_TEST_LAUNCHER.py").write_text("", encoding="utf-8")
        (root / "phase3" / "CADIA_LAUNCHER" / "CADIA_LAUNCHER.py").write_text(
            "", encoding="utf-8"
        )
        (root / "phase3" / "helper.py").write_text("", encoding="utf-8")

        tests = discover_tests(root)

    names = [name for name, _ in tests]
    assert names == ["P0-01", "P3-01"]


def test_launcher_bundle_matches_source_copy():
    repo_root = Path(__file__).resolve().parents[1]
    source = (repo_root / "phase3" / "CADIA_TEST_LAUNCHER.py").read_text(encoding="utf-8")
    bundle = (
        repo_root / "phase3" / "CADIA_LAUNCHER" / "CADIA_LAUNCHER.py"
    ).read_text(encoding="utf-8")
    assert bundle == source


def test_validate_cadwork_plugin_path_rejects_mismatched_api_x64_filename():
    with tempfile.TemporaryDirectory() as temporary:
        api_dir = Path(temporary) / "API.x64" / "CADIA_LAUNCHER"
        api_dir.mkdir(parents=True)
        bad_script = api_dir / "CADIA_TEST_LAUNCHER.py"
        bad_script.write_text("", encoding="utf-8")
        good_script = api_dir / "CADIA_LAUNCHER.py"
        good_script.write_text("", encoding="utf-8")

        with pytest.raises(LauncherInstallationError, match="CADIA_LAUNCHER.py"):
            validate_cadwork_plugin_path(bad_script)

        validate_cadwork_plugin_path(good_script)


def test_tee_output_handles_none_stream_and_none_return_from_embedded_stdout():
    class EmbeddedNullReturnStream:
        def __init__(self) -> None:
            self.chunks: list[str] = []
            self.flushed = False

        def write(self, text: str) -> None:
            self.chunks.append(text)
            return None

        def flush(self) -> None:
            self.flushed = True

    captured: list[str] = []
    embedded = EmbeddedNullReturnStream()
    tee = TeeOutput(embedded, captured.append)
    assert tee.write("Bonjour Cadwork\n") == len("Bonjour Cadwork\n")
    tee.flush()
    assert embedded.chunks == ["Bonjour Cadwork\n"]
    assert embedded.flushed is True
    assert captured == ["Bonjour Cadwork\n"]

    captured_no_console: list[str] = []
    tee_none = TeeOutput(None, captured_no_console.append)
    assert tee_none.write("Sans console\n") == len("Sans console\n")
    assert tee_none.write("") == 0
    tee_none.flush()
    assert captured_no_console == ["Sans console\n"]


def test_run_test_script_captures_output_errors_and_system_exit():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        log_path = root / "launcher.log"

        ok_script = root / "P0-99.py"
        ok_script.write_text("print('essai ok')\n", encoding="utf-8")

        exit_script = root / "P3-98.py"
        exit_script.write_text("import sys\nprint('avant exit')\nsys.exit(3)\n", encoding="utf-8")

        err_script = root / "P3-99.py"
        err_script.write_text("raise ValueError('boom')\n", encoding="utf-8")

        original_path = list(sys.path)
        out_ok: list[str] = []
        assert run_test_script(ok_script, out_ok.append, log_path) == 0
        assert "essai ok\n" in "".join(out_ok)

        out_exit: list[str] = []
        assert run_test_script(exit_script, out_exit.append, log_path) == 3
        combined_exit = "".join(out_exit)
        assert "avant exit" in combined_exit
        assert "ARRET TEST (SystemExit): code=3" in combined_exit

        out_err: list[str] = []
        assert run_test_script(err_script, out_err.append, log_path) == 1
        assert "ERREUR TEST: ValueError: boom" in "".join(out_err)
        assert sys.path == original_path
        assert log_path.exists()


def test_main_diagnostic_mode_and_invalid_installation_path():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "phase0").mkdir()
        (root / "phase3").mkdir()
        (root / "phase0" / "P0-01.py").write_text("print('ok')", encoding="utf-8")

        good_plugin = root / "API.x64" / "CADIA_LAUNCHER" / "CADIA_LAUNCHER.py"
        good_plugin.parent.mkdir(parents=True)
        good_plugin.write_text("", encoding="utf-8")
        good_log = root / "good.log"

        buffer = io.StringIO()
        original_stdout = sys.stdout
        try:
            sys.stdout = buffer
            rc = main(
                mode="DIAGNOSTIC_SANS_TK",
                root_directory=root,
                script_path=good_plugin,
                log_path=good_log,
            )
        finally:
            sys.stdout = original_stdout

        assert rc == 0
        assert "DIAGNOSTIC SANS TK" in buffer.getvalue()
        assert "P0-01" in buffer.getvalue()
        assert "ETAPE 2: chemin plugin valide" in good_log.read_text(encoding="utf-8")

        bad_plugin = root / "API.x64" / "CADIA_LAUNCHER" / "CADIA_TEST_LAUNCHER.py"
        bad_plugin.write_text("", encoding="utf-8")
        bad_log = root / "bad.log"
        bad_buffer = io.StringIO()
        try:
            sys.stdout = bad_buffer
            bad_rc = main(
                mode="DIAGNOSTIC_SANS_TK",
                root_directory=root,
                script_path=bad_plugin,
                log_path=bad_log,
            )
        finally:
            sys.stdout = original_stdout

        assert bad_rc == 1
        assert "ERREUR INSTALLATION" in bad_buffer.getvalue()
        assert "ETAPE 2 ECHEC" in bad_log.read_text(encoding="utf-8")


def test_tkinter_launcher_window_lifecycle_when_display_available():
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
        root.withdraw()
    except tk.TclError:
        pytest.skip("Aucun affichage Tcl/Tk disponible dans cet environnement.")

    with tempfile.TemporaryDirectory() as temporary:
        repo = Path(temporary)
        (repo / "phase0").mkdir()
        (repo / "phase3").mkdir()
        (repo / "phase0" / "P0-01.py").write_text("print('depuis P0-01')\n", encoding="utf-8")
        (repo / "phase3" / "P3-02.py").write_text("print('depuis P3-02')\n", encoding="utf-8")
        log_path = repo / "ui.log"

        try:
            launcher = CadIATestLauncher(root, repo, log_path=log_path, schedule_refresh=True)
            assert launcher.selected_test_name() == "P0-01"
            assert launcher.select_test("P3-02") is True
            assert launcher.selected_test_name() == "P3-02"

            launcher.launch_selected()
            rendered = launcher.output.get("1.0", "end")
            assert ">>> CADIA TEST P3-02" in rendered
            assert "depuis P3-02" in rendered
            assert "<<< FIN CADIA TEST P3-02" in rendered

            launcher.close()
            assert launcher._after_id is None
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass
