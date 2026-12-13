import runpy
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def comparison_script(monkeypatch):
    cadwork = ModuleType("cadwork")
    elements = ModuleType("element_controller")
    geometry = ModuleType("geometry_controller")
    cadwork.point_3d = Mock(side_effect=lambda x, y, z: SimpleNamespace(x=x, y=y, z=z))
    elements.get_all_identifiable_element_ids = Mock(side_effect=[[], [42]])
    elements.create_rectangular_beam_points = Mock(return_value=42)
    geometry.get_width = Mock(return_value=200.0)
    geometry.get_height = Mock(return_value=400.0)
    geometry.get_length = Mock(return_value=3000.0)
    geometry.get_p1 = Mock(return_value=SimpleNamespace(x=0.0, y=0.0, z=0.0))
    geometry.get_xl = Mock(return_value=SimpleNamespace(x=0.0, y=1.0, z=0.0))
    for name, module in (
        ("cadwork", cadwork),
        ("element_controller", elements),
        ("geometry_controller", geometry),
    ):
        monkeypatch.setitem(sys.modules, name, module)
    path = Path(__file__).resolve().parents[1] / "phase1" / "P1-01.py"
    main = runpy.run_path(str(path))["main"]
    return main, cadwork, elements, geometry


def test_comparison_is_disabled_by_default(comparison_script, capsys):
    main, cadwork, elements, geometry = comparison_script
    main()
    assert "BLOQUÉ" in capsys.readouterr().out
    cadwork.point_3d.assert_not_called()
    elements.get_all_identifiable_element_ids.assert_not_called()
    elements.create_rectangular_beam_points.assert_not_called()
    geometry.get_width.assert_not_called()


def test_comparison_refuses_nonempty_document(comparison_script, capsys):
    main, cadwork, elements, geometry = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    elements.get_all_identifiable_element_ids.side_effect = None
    elements.get_all_identifiable_element_ids.return_value = [99]
    with pytest.raises(RuntimeError, match="avant création"):
        main()
    assert "ne peut pas vérifier l'identité du document" in capsys.readouterr().out
    cadwork.point_3d.assert_not_called()
    elements.create_rectangular_beam_points.assert_not_called()
    geometry.get_width.assert_not_called()


def test_comparison_creates_one_beam_and_reports_raw_values(comparison_script, capsys):
    main, cadwork, elements, geometry = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    main()
    assert cadwork.point_3d.call_count == 3
    elements.create_rectangular_beam_points.assert_called_once_with(
        200.0,
        400.0,
        SimpleNamespace(x=0.0, y=0.0, z=0.0),
        SimpleNamespace(x=0.0, y=3000.0, z=0.0),
        SimpleNamespace(x=0.0, y=0.0, z=100.0),
    )
    geometry.get_width.assert_called_once_with(42)
    geometry.get_height.assert_called_once_with(42)
    geometry.get_length.assert_called_once_with(42)
    geometry.get_p1.assert_called_once_with(42)
    geometry.get_xl.assert_called_once_with(42)
    output = capsys.readouterr().out
    assert "ID brut retourné : 42" in output
    assert "Axe XL brut : (0.0, 1.0, 0.0)" in output
    assert "fidélité n'est pas démontrée" in output
    assert "Ne relancez pas et ne supprimez rien" in output


@pytest.mark.parametrize(("returned_id", "ids"), [("42", [42]), (42, []), (42, [42, 43])])
def test_comparison_stops_when_creation_is_unconfirmed(
    comparison_script, capsys, returned_id, ids,
):
    main, _, elements, geometry = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    elements.create_rectangular_beam_points.return_value = returned_id
    elements.get_all_identifiable_element_ids.side_effect = [[], ids]
    with pytest.raises(RuntimeError):
        main()
    assert "Ne relancez pas et ne supprimez rien" in capsys.readouterr().out
    geometry.get_width.assert_not_called()


@pytest.mark.parametrize("width", [199.0, float("nan")])
def test_comparison_surfaces_invalid_measurement(comparison_script, capsys, width):
    main, _, _, geometry = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    geometry.get_width.return_value = width
    with pytest.raises(ValueError, match="largeur"):
        main()
    output = capsys.readouterr().out
    assert "largeur :" in output
    assert "Ne relancez pas et ne supprimez rien" in output


@pytest.mark.parametrize(("length", "accepted"), [
    (2999.99, True), (3000.01, True), (3000.010001, False),
])
def test_comparison_dimension_tolerance(comparison_script, length, accepted):
    main, _, _, geometry = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    geometry.get_length.return_value = length
    if accepted:
        main()
    else:
        with pytest.raises(ValueError, match="longueur"):
            main()


def test_comparison_warns_if_creation_raises(comparison_script, capsys):
    main, _, elements, _ = comparison_script
    main.__globals__["CONFIRMATION"] = main.__globals__["REQUIRED_CONFIRMATION"]
    elements.create_rectangular_beam_points.side_effect = RuntimeError("échec natif")
    with pytest.raises(RuntimeError, match="échec natif"):
        main()
    assert "Une création peut avoir eu lieu" in capsys.readouterr().out
