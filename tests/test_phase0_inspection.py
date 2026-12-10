import importlib
import runpy
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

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
    if name == "P0-03":
        assert "BLOQUÉ: les contrôleurs de sélection et d'attributs sont requis." in output
    else:
        assert "Aucune méthode candidate n'a été appelée." in output


@pytest.mark.parametrize("ids", [[], [10, 11], [10]])
def test_p0_03_reads_only_one_selected_element(ids, monkeypatch, capsys):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=ids)
    attributes.get_user_attribute = Mock(return_value="Test")
    attributes.get_name = Mock(return_value="Chevron")
    attributes.get_element_material_name = Mock(return_value="Contre-collé")
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=2150.0)
    geometry.get_p1 = Mock(return_value=SimpleNamespace(x=100.0, y=200.0, z=300.0))
    geometry.get_xl = Mock(return_value=SimpleNamespace(x=1.0, y=0.0, z=0.0))
    geometry.get_yl = Mock(return_value=SimpleNamespace(x=0.0, y=1.0, z=0.0))
    geometry.get_zl = Mock(return_value=SimpleNamespace(x=0.0, y=0.0, z=1.0))
    modules = {
        "element_controller": elements,
        "attribute_controller": attributes,
        "geometry_controller": geometry,
        "cadwork": ModuleType("cadwork"),
    }
    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-03" / "P0-03.py"
    monkeypatch.setattr(importlib, "import_module", modules.__getitem__)
    runpy.run_path(str(script), run_name="__main__")

    output = capsys.readouterr().out
    elements.get_active_identifiable_element_ids.assert_called_once_with()
    if len(ids) == 1:
        attributes.get_user_attribute.assert_called_once_with(10, 1)
        attributes.get_name.assert_called_once_with(10)
        attributes.get_element_material_name.assert_called_once_with(10)
        geometry.get_width.assert_called_once_with(10)
        geometry.get_height.assert_called_once_with(10)
        geometry.get_length.assert_called_once_with(10)
        geometry.get_p1.assert_called_once_with(10)
        geometry.get_xl.assert_called_once_with(10)
        geometry.get_yl.assert_called_once_with(10)
        geometry.get_zl.assert_called_once_with(10)
        assert "ID de la pièce sélectionnée: 10" in output
        assert "Attribut utilisateur 1: 'Test'" in output
        assert "Nom: 'Chevron'" in output
        assert "Matériau: 'Contre-collé'" in output
        assert "Largeur API (mm selon documentation): 100.0" in output
        assert "Hauteur API (mm selon documentation): 200.0" in output
        assert "Longueur API (mm selon documentation): 2150.0" in output
        assert "Origine P1 (mm selon documentation): (100.0, 200.0, 300.0)" in output
        assert "Axe local longueur XL: (1.0, 0.0, 0.0)" in output
        assert "Axe local largeur YL: (0.0, 1.0, 0.0)" in output
        assert "Axe local hauteur ZL: (0.0, 0.0, 1.0)" in output
    else:
        attributes.get_user_attribute.assert_not_called()
        attributes.get_name.assert_not_called()
        attributes.get_element_material_name.assert_not_called()
        geometry.get_width.assert_not_called()
        geometry.get_height.assert_not_called()
        geometry.get_length.assert_not_called()
        assert "BLOQUÉ: sélectionnez exactement une pièce de test" in output


def test_p0_03_reports_missing_geometry_controller(monkeypatch, capsys):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    attributes.get_user_attribute = Mock(return_value="Test")
    attributes.get_name = Mock(return_value="Chevron")
    attributes.get_element_material_name = Mock(return_value="Contre-collé")
    modules = {"element_controller": elements, "attribute_controller": attributes}

    def import_controller(name):
        if name == "geometry_controller":
            raise ImportError("contrôleur indisponible")
        return modules[name]

    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-03" / "P0-03.py"
    monkeypatch.setattr(importlib, "import_module", import_controller)
    runpy.run_path(str(script), run_name="__main__")

    output = capsys.readouterr().out
    assert "Attribut utilisateur 1: 'Test'" in output
    assert "BLOQUÉ: contrôleur de géométrie requis pour lire les dimensions." in output


def test_p0_03_reports_point_conversion_failure(monkeypatch, capsys):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    attributes.get_name = Mock(return_value="Chevron")
    attributes.get_element_material_name = Mock(return_value="Bois")
    attributes.get_user_attribute = Mock(return_value="Test")
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=2150.0)
    geometry.get_p1 = Mock(side_effect=TypeError("conversion point_3d impossible"))
    geometry.get_xl = Mock()
    geometry.get_yl = Mock()
    geometry.get_zl = Mock()
    modules = {
        "element_controller": elements,
        "attribute_controller": attributes,
        "geometry_controller": geometry,
        "cadwork": ModuleType("cadwork"),
    }
    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-03" / "P0-03.py"
    monkeypatch.setattr(importlib, "import_module", modules.__getitem__)
    with pytest.raises(TypeError, match="conversion point_3d impossible"):
        runpy.run_path(str(script), run_name="__main__")

    output = capsys.readouterr().out
    assert "ÉCHEC lecture Origine P1 (mm selon documentation): TypeError:" in output
    assert "<<< FIN CADIA PHASE 0 / P0-03" in output
    geometry.get_xl.assert_not_called()
