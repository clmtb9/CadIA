"""CadIA test launcher for Cadwork.

One persistent Tkinter window discovers P0/P3 scripts automatically.
Selecting a script executes its current source with runpy; no copy or reload
of the launcher is required for a newly discovered source file.
"""

from __future__ import annotations

import os
import runpy
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable, TextIO


REFRESH_SECONDS = 2.0
DEFAULT_REPOSITORY_ROOT = Path(r"D:\Data\VS CODE\CadIA")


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
            if name in {"CADIA_TEST_LAUNCHER"}:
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
    return Path(__file__).resolve().parents[1]


class TeeOutput:
    def __init__(self, original: TextIO, on_write: Callable[[str], None]) -> None:
        self.original = original
        self.on_write = on_write

    def write(self, text: str) -> int:
        if text:
            self.on_write(text)
            try:
                return int(self.original.write(text))
            except AttributeError:
                return len(text)
        return 0

    def flush(self) -> None:
        try:
            self.original.flush()
        except AttributeError:
            pass


class CadIATestLauncher:
    def __init__(self, root: tk.Tk, root_directory: Path) -> None:
        self.root = root
        self.root_directory = root_directory
        self.root.title("CadIA - Lanceur de tests")
        self.root.geometry("760x520")
        ttk.Label(
            root,
            text="Les essais sont chargés depuis leurs fichiers courants. "
                 "Un nouveau P0/P3 apparaît automatiquement toutes les 2 secondes.",
            padding=(12, 8),
        ).pack(fill="x")

        header = ttk.Frame(root, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text="Dossier des essais", font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Label(header, text=str(root_directory)).pack(side="left", padx=8)

        controls = ttk.Frame(root, padding=(12, 0, 12, 8))
        controls.pack(fill="x")
        ttk.Label(controls, text="Test disponible").pack(side="left")
        self.test_name = tk.StringVar()
        self.combo = ttk.Combobox(
            controls,
            textvariable=self.test_name,
            state="readonly",
            width=42,
        )
        self.combo.pack(side="left", padx=8)
        ttk.Button(controls, text="Actualiser", command=self.refresh_tests).pack(side="left")
        ttk.Button(controls, text="Lancer", command=self.launch_selected).pack(side="left", padx=6)

        self.output = tk.Text(root, height=22, wrap="word")
        self.output.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.output.configure(state="disabled")

        self.tests: dict[str, Path] = {}
        self._selected_when_refreshed: str | None = None
        self.refresh_tests()
        self.root.after(int(REFRESH_SECONDS * 1000), self._refresh_loop)

    def append_output(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def clear_output(self) -> None:
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")

    def refresh_tests(self) -> None:
        selected = self.test_name.get()
        tests = discover_tests(self.root_directory)
        self.tests = {name: path for name, path in tests}
        names = sorted(self.tests)
        self.combo["values"] = names
        if selected and selected in names:
            self.test_name.set(selected)
        elif names:
            self.test_name.set(names[0])

    def _refresh_loop(self) -> None:
        self.refresh_tests()
        self.root.after(int(REFRESH_SECONDS * 1000), self._refresh_loop)

    def launch_selected(self) -> None:
        name = self.test_name.get()
        path = self.tests.get(name)
        if path is None:
            messagebox.showwarning("CadIA", "Sélectionnez un test disponible.")
            return

        self.clear_output()
        self.append_output(f">>> CADIA TEST {name}\n")
        self.append_output(f"Source: {path}\n")
        self.append_output("Chargement du fichier courant; aucune copie n'est nécessaire.\n")

        original_stdout = sys.stdout
        original_stderr = sys.stderr
        tee_stdout = TeeOutput(original_stdout, self.append_output)
        tee_stderr = TeeOutput(original_stderr, self.append_output)

        import contextlib

        try:
            sys.path.insert(0, str(path.parent))
            with contextlib.redirect_stdout(tee_stdout), contextlib.redirect_stderr(tee_stderr):
                runpy.run_path(str(path), run_name="__main__")
        except (
            ImportError,
            AttributeError,
            KeyError,
            OSError,
            RuntimeError,
            SyntaxError,
            TypeError,
            ValueError,
        ) as exc:
            self.append_output(f"\nERREUR TEST: {type(exc).__name__}: {exc}\n")
        finally:
            if str(path.parent) in sys.path:
                sys.path.remove(str(path.parent))
            sys.stdout = original_stdout
            sys.stderr = original_stderr
        self.append_output(f"\n<<< FIN CADIA TEST {name}\n")


def main() -> None:
    root = tk.Tk()
    CadIATestLauncher(root, repository_root())
    root.mainloop()


if __name__ == "__main__":
    main()
