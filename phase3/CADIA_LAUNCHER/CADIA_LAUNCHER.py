"""CadIA persistent test launcher for Cadwork 2025.

Opens one classic Tkinter window (without ttk or native modal messageboxes,
matching the Tkinter lifecycle validated in P0-08) that discovers P0/P3 scripts
automatically every 2 seconds and executes the selected source file in-place
with runpy. The launcher itself never imports or calls CwAPI3D.

Important Cadwork installation rule (docs.cadwork.com Getting Started):
Inside ``API.x64\\<PluginName>\\``, the entry Python file MUST be named
``<PluginName>.py`` (exact case match), e.g.
``API.x64\\CADIA_LAUNCHER\\CADIA_LAUNCHER.py``.
"""

from __future__ import annotations

import contextlib
import datetime
import os
import platform
import runpy
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    import tkinter as tk


REFRESH_SECONDS = 2.0
DEFAULT_REPOSITORY_ROOT = Path(r"D:\Data\VS CODE\CadIA")
MODE = "FENETRE"  # "FENETRE" | "DIAGNOSTIC_SANS_TK" | "INACTIF"
EXCLUDED_STEMS = frozenset({"CADIA_TEST_LAUNCHER", "CADIA_LAUNCHER"})


class LauncherInstallationError(RuntimeError):
    """Raised when the plugin file name does not match its API.x64 folder name."""


def validate_cadwork_plugin_path(script_path: Path) -> None:
    """Verify Cadwork's mandatory ``API.x64/<Name>/<Name>.py`` naming rule."""
    resolved = script_path.resolve()
    parent = resolved.parent
    grandparent = parent.parent
    if grandparent.name.lower() == "api.x64" and resolved.stem != parent.name:
        expected = parent / f"{parent.name}.py"
        raise LauncherInstallationError(
            "Installation Cadwork invalide : dans API.x64, le script doit porter "
            f"exactement le nom de son dossier ({expected}), trouvé : {resolved}."
        )


def default_log_path(script_path: Path | None = None) -> Path:
    configured = os.environ.get("CADIA_LAUNCHER_LOG")
    if configured:
        return Path(configured)
    anchor = (script_path or Path(__file__)).resolve()
    return anchor.with_suffix(".log")


def append_diagnostic_log(message: str, log_path: Path | None = None) -> None:
    target = log_path if log_path is not None else default_log_path()
    timestamp = datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
    line = (
        f"{timestamp} [pid={os.getpid()} tid={threading.get_ident()}] {message}\n"
    )
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        pass


def discover_tests(repository_root: Path) -> list[tuple[str, Path]]:
    roots = (repository_root / "phase0", repository_root / "phase3")
    tests: dict[str, Path] = {}
    for root in roots:
        if not root.exists():
            continue
        paths = sorted(
            root.rglob("*.py"),
            key=lambda path: (path.parent != root, str(path).lower()),
        )
        for path in paths:
            name = path.stem.upper()
            if name in EXCLUDED_STEMS:
                continue
            if len(name) >= 5 and name[:3] in {"P0-", "P3-"}:
                if name not in tests or path.parent == root:
                    tests[name] = path
    return sorted((name, path) for name, path in tests.items())


def repository_root() -> Path:
    environment_root = os.environ.get("CADIA_REPOSITORY_ROOT")
    if environment_root:
        return Path(environment_root)
    if DEFAULT_REPOSITORY_ROOT.exists():
        return DEFAULT_REPOSITORY_ROOT
    resolved = Path(__file__).resolve()
    for ancestor in resolved.parents:
        if (ancestor / "phase0").is_dir() or (ancestor / "phase3").is_dir():
            return ancestor
    return resolved.parents[1]


class TeeOutput:
    """Forwards output to the launcher UI and the host console stream safely.

    Embedded C++ Python hosts (such as Cadwork 3D) may set ``sys.stdout`` to
    ``None`` or to a redirector object whose ``write()`` returns ``None``
    instead of an integer byte/char count.
    """

    def __init__(self, original: object, on_write: Callable[[str], None]) -> None:
        self.original = original
        self.on_write = on_write

    def write(self, text: str) -> int:
        if not text:
            return 0
        self.on_write(text)
        if self.original is not None:
            write_method = getattr(self.original, "write", None)
            if callable(write_method):
                try:
                    written = write_method(text)
                    if isinstance(written, int):
                        return written
                except (AttributeError, OSError, ValueError):
                    pass
        return len(text)

    def flush(self) -> None:
        if self.original is not None:
            flush_method = getattr(self.original, "flush", None)
            if callable(flush_method):
                try:
                    flush_method()
                except (AttributeError, OSError, ValueError):
                    pass


def run_test_script(
    path: Path,
    on_write: Callable[[str], None],
    log_path: Path | None = None,
) -> int:
    """Execute a test script in-process via runpy without letting SystemExit kill 3D.EXE."""
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    tee_stdout = TeeOutput(original_stdout, on_write)
    tee_stderr = TeeOutput(original_stderr, on_write)
    parent_dir = str(path.parent)
    inserted_path = False
    exit_code = 0

    append_diagnostic_log(f"debut execution script: {path}", log_path)
    try:
        if not sys.path or sys.path[0] != parent_dir:
            sys.path.insert(0, parent_dir)
            inserted_path = True
        with contextlib.redirect_stdout(tee_stdout), contextlib.redirect_stderr(tee_stderr):
            runpy.run_path(str(path), run_name="__main__")
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        exit_code = code
        on_write(f"\nARRET TEST (SystemExit): code={exc.code!r}\n")
        append_diagnostic_log(f"SystemExit intercepte pour {path.name}: {exc.code!r}", log_path)
    except (
        ArithmeticError,
        AttributeError,
        ImportError,
        IndexError,
        KeyError,
        LookupError,
        OSError,
        RuntimeError,
        SyntaxError,
        TypeError,
        ValueError,
    ) as exc:
        exit_code = 1
        on_write(f"\nERREUR TEST: {type(exc).__name__}: {exc}\n")
        append_diagnostic_log(
            f"erreur script {path.name}: {type(exc).__name__}: {exc}",
            log_path,
        )
    finally:
        if inserted_path and parent_dir in sys.path:
            sys.path.remove(parent_dir)
        sys.stdout = original_stdout
        sys.stderr = original_stderr
        append_diagnostic_log(f"fin execution script: {path} (code={exit_code})", log_path)
    return exit_code


class CadIATestLauncher:
    """Persistent classic-Tkinter test launcher window (no ttk, no modal messagebox)."""

    def __init__(
        self,
        root: tk.Tk,
        root_directory: Path,
        log_path: Path | None = None,
        schedule_refresh: bool = True,
    ) -> None:
        import tkinter as tk_mod

        self._tk = tk_mod
        self.root = root
        self.root_directory = root_directory
        self.log_path = log_path if log_path is not None else default_log_path()
        self._schedule_refresh_enabled = schedule_refresh
        self._after_id: str | None = None
        self._closed = False
        self._is_running = False
        self.tests: dict[str, Path] = {}
        self._ordered_names: list[str] = []

        self.root.title("CadIA - Lanceur de tests")
        self.root.geometry("820x540")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        banner = tk_mod.Label(
            root,
            text=(
                "Les essais P0/P3 sont chargés depuis leurs fichiers courants (aucun appel CwAPI3D "
                "par le lanceur). Actualisation automatique toutes les 2 secondes."
            ),
            anchor="w",
            justify="left",
            padx=12,
            pady=8,
        )
        banner.pack(fill="x")

        info = tk_mod.Frame(root, padx=12, pady=2)
        info.pack(fill="x")
        tk_mod.Label(info, text=f"Dépôt : {root_directory}", anchor="w").pack(fill="x")
        tk_mod.Label(info, text=f"Journal : {self.log_path}", anchor="w").pack(fill="x")

        controls = tk_mod.Frame(root, padx=12, pady=6)
        controls.pack(fill="x")
        self.refresh_button = tk_mod.Button(
            controls,
            text="Actualiser",
            command=self.refresh_tests,
            padx=8,
        )
        self.refresh_button.pack(side="left")
        self.launch_button = tk_mod.Button(
            controls,
            text="Lancer le test",
            command=self.launch_selected,
            padx=10,
        )
        self.launch_button.pack(side="left", padx=6)
        self.clear_button = tk_mod.Button(
            controls,
            text="Effacer la sortie",
            command=self.clear_output,
            padx=8,
        )
        self.clear_button.pack(side="left")
        self.close_button = tk_mod.Button(
            controls,
            text="Fermer",
            command=self.close,
            padx=8,
        )
        self.close_button.pack(side="right")

        body = tk_mod.Frame(root, padx=12, pady=6)
        body.pack(fill="both", expand=True)

        left_panel = tk_mod.Frame(body)
        left_panel.pack(side="left", fill="y", padx=(0, 8))
        tk_mod.Label(left_panel, text="Tests disponibles", anchor="w").pack(fill="x")
        list_frame = tk_mod.Frame(left_panel)
        list_frame.pack(fill="y", expand=True)
        list_scroll = tk_mod.Scrollbar(list_frame, orient="vertical")
        self.listbox = tk_mod.Listbox(
            list_frame,
            width=24,
            height=20,
            exportselection=False,
            yscrollcommand=list_scroll.set,
        )
        list_scroll.configure(command=self.listbox.yview)
        self.listbox.bind("<Double-Button-1>", lambda _event: self.launch_selected())
        self.listbox.pack(side="left", fill="y", expand=True)
        list_scroll.pack(side="right", fill="y")

        right_panel = tk_mod.Frame(body)
        right_panel.pack(side="left", fill="both", expand=True)
        tk_mod.Label(right_panel, text="Sortie du test", anchor="w").pack(fill="x")
        output_frame = tk_mod.Frame(right_panel)
        output_frame.pack(fill="both", expand=True)
        output_scroll = tk_mod.Scrollbar(output_frame, orient="vertical")
        self.output = tk_mod.Text(
            output_frame,
            height=20,
            wrap="word",
            yscrollcommand=output_scroll.set,
        )
        output_scroll.configure(command=self.output.yview)
        self.output.pack(side="left", fill="both", expand=True)
        output_scroll.pack(side="right", fill="y")
        self.output.configure(state="disabled")

        self.refresh_tests()
        if self._schedule_refresh_enabled:
            self._schedule_next_refresh()

    def _schedule_next_refresh(self) -> None:
        if self._closed:
            return
        try:
            self._after_id = self.root.after(
                int(REFRESH_SECONDS * 1000),
                self._refresh_loop,
            )
        except self._tk.TclError:
            self._after_id = None

    def selected_test_name(self) -> str | None:
        selection = self.listbox.curselection()
        if not selection:
            return None
        index = int(selection[0])
        if 0 <= index < len(self._ordered_names):
            return self._ordered_names[index]
        return None

    def select_test(self, name: str) -> bool:
        if name not in self._ordered_names:
            return False
        index = self._ordered_names.index(name)
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.activate(index)
        self.listbox.see(index)
        return True

    def append_output(self, text: str) -> None:
        if self._closed:
            return
        try:
            self.output.configure(state="normal")
            self.output.insert("end", text)
            self.output.see("end")
            self.output.configure(state="disabled")
            self.root.update_idletasks()
        except self._tk.TclError:
            pass

    def clear_output(self) -> None:
        if self._closed:
            return
        try:
            self.output.configure(state="normal")
            self.output.delete("1.0", "end")
            self.output.configure(state="disabled")
        except self._tk.TclError:
            pass

    def refresh_tests(self) -> None:
        if self._closed:
            return
        previous = self.selected_test_name()
        discovered = discover_tests(self.root_directory)
        self.tests = {name: path for name, path in discovered}
        names = [name for name, _ in discovered]
        if names != self._ordered_names:
            self._ordered_names = names
            self.listbox.delete(0, "end")
            for name in names:
                self.listbox.insert("end", name)
        if previous and previous in self._ordered_names:
            self.select_test(previous)
        elif self._ordered_names and self.selected_test_name() is None:
            self.select_test(self._ordered_names[0])

    def _refresh_loop(self) -> None:
        self._after_id = None
        if self._closed:
            return
        if not self._is_running:
            self.refresh_tests()
        self._schedule_next_refresh()

    def launch_selected(self) -> None:
        if self._closed or self._is_running:
            return
        name = self.selected_test_name()
        path = self.tests.get(name) if name is not None else None
        if name is None or path is None:
            self.append_output("Aucun test sélectionné.\n")
            return

        self._is_running = True
        try:
            self.clear_output()
            self.append_output(f">>> CADIA TEST {name}\n")
            self.append_output(f"Source: {path}\n")
            self.append_output(
                "Chargement du fichier courant; aucune copie supplémentaire n'est nécessaire.\n"
            )
            run_test_script(path, self.append_output, self.log_path)
            self.append_output(f"\n<<< FIN CADIA TEST {name}\n")
        finally:
            self._is_running = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        append_diagnostic_log("fermeture fenetre demandee", self.log_path)
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except self._tk.TclError:
                pass
            self._after_id = None
        try:
            self.root.quit()
        except self._tk.TclError:
            pass


def run_diagnostic_without_tk(
    root_directory: Path,
    script_path: Path,
    log_path: Path,
) -> list[tuple[str, Path]]:
    append_diagnostic_log("mode DIAGNOSTIC_SANS_TK demarre", log_path)
    tests = discover_tests(root_directory)
    print(">>> CADIA LAUNCHER - DIAGNOSTIC SANS TK", flush=True)
    print("Script:", script_path, flush=True)
    print("Journal:", log_path, flush=True)
    print("Python:", sys.version.replace("\n", " "), flush=True)
    print("Executable:", sys.executable, flush=True)
    print("Plateforme:", platform.platform(), flush=True)
    print("Depot:", root_directory, flush=True)
    print("Tests decouverts:", [name for name, _ in tests], flush=True)
    print("<<< FIN DIAGNOSTIC SANS TK", flush=True)
    append_diagnostic_log(
        f"mode DIAGNOSTIC_SANS_TK termine ({len(tests)} tests decouverts)",
        log_path,
    )
    return tests


def main(
    mode: str | None = None,
    root_directory: Path | None = None,
    script_path: Path | None = None,
    log_path: Path | None = None,
) -> int:
    active_mode = mode if mode is not None else os.environ.get("CADIA_LAUNCHER_MODE", MODE)
    current_script = (script_path or Path(__file__)).resolve()
    active_log = log_path if log_path is not None else default_log_path(current_script)
    repo_root = root_directory if root_directory is not None else repository_root()

    append_diagnostic_log(
        f"ETAPE 1: demarrage script={current_script} mode={active_mode}",
        active_log,
    )

    if active_mode == "INACTIF":
        print("BLOQUE: CADIA_LAUNCHER en mode INACTIF.", flush=True)
        append_diagnostic_log("arret immediat: mode INACTIF", active_log)
        return 0

    try:
        validate_cadwork_plugin_path(current_script)
    except LauncherInstallationError as exc:
        print(f"ERREUR INSTALLATION: {exc}", flush=True)
        append_diagnostic_log(f"ETAPE 2 ECHEC: {exc}", active_log)
        return 1

    append_diagnostic_log("ETAPE 2: chemin plugin valide", active_log)

    if active_mode == "DIAGNOSTIC_SANS_TK":
        run_diagnostic_without_tk(repo_root, current_script, active_log)
        return 0

    if active_mode != "FENETRE":
        message = f"Mode de lanceur inconnu: {active_mode!r}"
        print(f"ERREUR CONFIGURATION: {message}", flush=True)
        append_diagnostic_log(message, active_log)
        return 1

    append_diagnostic_log("ETAPE 3: import tkinter", active_log)
    try:
        import tkinter as tk_mod
    except ImportError as exc:
        print(f"ERREUR TKINTER IMPORT: {exc}", flush=True)
        append_diagnostic_log(f"ETAPE 3 ECHEC import tkinter: {exc}", active_log)
        return 1

    append_diagnostic_log("ETAPE 4: creation fenetre Tk", active_log)
    try:
        root = tk_mod.Tk()
    except tk_mod.TclError as exc:
        print(f"ERREUR TKINTER INIT: {exc}", flush=True)
        append_diagnostic_log(f"ETAPE 4 ECHEC tk.Tk(): {exc}", active_log)
        return 1

    try:
        CadIATestLauncher(root, repo_root, log_path=active_log)
        append_diagnostic_log("ETAPE 5: entree mainloop", active_log)
        print("CadIA - Lanceur de tests ouvert.", flush=True)
        root.mainloop()
        append_diagnostic_log("ETAPE 6: sortie mainloop", active_log)
    finally:
        try:
            root.destroy()
        except tk_mod.TclError:
            pass
        append_diagnostic_log("ETAPE 7: fenetre detruite proprement", active_log)
    return 0


if __name__ == "__main__":
    main()
