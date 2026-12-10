import importlib
import runpy
from pathlib import Path
from types import ModuleType

import pytest


@pytest.mark.parametrize(
    ("name", "expected_modules"),
    [
        ("P0-03", ("element_controller", "attribute_controller", "geometry_controller")),
        ("P0-05", ("element_controller", "attribute_controller")),
    ],
)
def test_inspection_imports_controllers_without_calling_methods(
    name, expected_modules, monkeypatch, capsys
):
    imported = []
    module = ModuleType("test_controller")

    def forbidden_call():
        raise AssertionError("Une fonction Cadwork ne doit pas être appelée")

    module.get_user_attribute = forbidden_call

    def import_controller(module_name):
        imported.append(module_name)
        if module_name == "element_controller":
            raise ImportError("contrôleur indisponible")
        return module

    script = Path(__file__).resolve().parents[1] / "phase0" / name / f"{name}.py"
    monkeypatch.setattr(importlib, "import_module", import_controller)
    runpy.run_path(str(script), run_name="__main__")

    output = capsys.readouterr().out
    assert tuple(imported) == expected_modules
    assert "Import impossible pour element_controller: ImportError: contrôleur indisponible" in output
    assert "get_user_attribute" in output
    assert "Aucune fonction Cadwork n'a été appelée." in output or (
        "Aucune méthode candidate n'a été appelée." in output
    )
