import builtins
import importlib
import json
import logging
import runpy
import socket
import sys
import threading
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest


def test_export_2d_diagnostic_is_suspended(monkeypatch, capsys):
    shop = ModuleType("shop_drawing_controller")
    shop.export_2d_hidden_lines_with_clipboard = Mock()
    monkeypatch.setitem(sys.modules, "shop_drawing_controller", shop)
    script = Path(__file__).resolve().parents[1] / "phase0" / "export_2d_diagnostic.py"
    runpy.run_path(str(script), run_name="__main__")
    shop.export_2d_hidden_lines_with_clipboard.assert_not_called()
    assert "BLOQUÉ" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "expected_modules"),
    [
        ("P0-03", ("element_controller", "attribute_controller", "geometry_controller")),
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
    assert "BLOQUÉ: les contrôleurs de sélection et d'attributs sont requis." in output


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


@pytest.fixture
def marker_script(monkeypatch):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    elements.get_all_identifiable_element_ids = Mock(return_value=[10, 11])
    attributes.get_user_attribute = Mock(return_value="")
    attributes.set_user_attribute = Mock()
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "attribute_controller", attributes)
    path = Path(__file__).resolve().parents[1] / "phase0" / "P0-05" / "P0-05.py"
    main = runpy.run_path(str(path))["main"]
    return main, elements, attributes


def test_p0_05_requires_confirmation(marker_script, capsys):
    main, elements, attributes = marker_script
    main.__globals__["ACTION"] = "ECRIRE"
    main()
    assert "BLOQUÉ: sauvegardez une copie" in capsys.readouterr().out
    elements.get_active_identifiable_element_ids.assert_not_called()
    attributes.set_user_attribute.assert_not_called()


@pytest.mark.parametrize(("ids", "current"), [([], ""), ([10, 11], ""), ([10], "existant")])
def test_p0_05_does_not_overwrite_or_write_multiple(marker_script, capsys, ids, current):
    main, elements, attributes = marker_script
    main.__globals__.update(ACTION="ECRIRE", CONFIRMATION="COPIE_TEST_SAUVEGARDEE")
    elements.get_active_identifiable_element_ids.return_value = ids
    attributes.get_user_attribute.return_value = current
    main()
    assert "BLOQUÉ:" in capsys.readouterr().out
    attributes.set_user_attribute.assert_not_called()


def test_p0_05_writes_only_empty_attribute_and_checks_readback(marker_script, capsys):
    main, elements, attributes = marker_script
    main.__globals__.update(ACTION="ECRIRE", CONFIRMATION="COPIE_TEST_SAUVEGARDEE")
    attributes.get_user_attribute.side_effect = ["", "cadia:p0-05:essai"]
    main()
    attributes.set_user_attribute.assert_called_once_with([10], 2, "cadia:p0-05:essai")
    assert attributes.get_user_attribute.call_count == 2
    assert "Marqueur relu immédiatement: cadia:p0-05:essai" in capsys.readouterr().out
    elements.get_all_identifiable_element_ids.assert_not_called()


def test_p0_05_failed_readback_is_an_error(marker_script):
    main, _, attributes = marker_script
    main.__globals__.update(ACTION="ECRIRE", CONFIRMATION="COPIE_TEST_SAUVEGARDEE")
    attributes.get_user_attribute.side_effect = ["", ""]
    with pytest.raises(RuntimeError, match="Écriture non confirmée"):
        main()


def test_p0_05_search_reports_matching_ids_only(marker_script, capsys):
    main, elements, attributes = marker_script
    attributes.get_user_attribute.side_effect = ["cadia:p0-05:essai", "autre"]
    main()
    assert "IDs correspondant exactement au marqueur: [10]" in capsys.readouterr().out
    elements.get_all_identifiable_element_ids.assert_called_once_with()
    attributes.set_user_attribute.assert_not_called()


@pytest.fixture
def beam_script(monkeypatch):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    cadwork = ModuleType("cadwork")
    cadwork.point_3d = lambda *coordinates: coordinates
    elements.get_all_identifiable_element_ids = Mock(side_effect=[[], [10], [10, 11], [10, 11, 12]])
    elements.create_rectangular_beam_points = Mock(side_effect=[10, 11, 12])
    elements.delete_elements = Mock()
    attributes.get_user_attribute = Mock(side_effect=["", "CADIA_TEST"] * 3)
    attributes.set_user_attribute = Mock()
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "attribute_controller", attributes)
    monkeypatch.setitem(sys.modules, "cadwork", cadwork)
    path = Path(__file__).resolve().parents[1] / "phase0" / "P0-04" / "P0-04.py"
    return runpy.run_path(str(path))["main"], elements, attributes


def test_p0_04_requires_confirmation_and_empty_document(beam_script):
    main, elements, attributes = beam_script
    main.__globals__["ESSAI"] = "ORIENTATION"
    main()
    elements.get_all_identifiable_element_ids.assert_not_called()
    main.__globals__["CONFIRMATION"] = "COPIE_P0_04_VIDE_ET_SAUVEGARDEE"
    elements.get_all_identifiable_element_ids.side_effect = None
    elements.get_all_identifiable_element_ids.return_value = [414771525]
    main()
    elements.create_rectangular_beam_points.assert_not_called()
    attributes.set_user_attribute.assert_not_called()


def test_p0_04_marks_each_created_piece(beam_script):
    main, elements, attributes = beam_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_04_VIDE_ET_SAUVEGARDEE"
    main()
    assert [call.args for call in elements.create_rectangular_beam_points.call_args_list] == [
        (200.0, 400.0, (0.0, 0.0, 0.0), (3000.0, 0.0, 0.0), (0.0, 0.0, 1000.0)),
        (200.0, 400.0, (0.0, 1000.0, 0.0), (0.0, 4000.0, 0.0), (0.0, 1000.0, 1000.0)),
        (200.0, 400.0, (1000.0, 0.0, 0.0), (1000.0, 0.0, 3000.0), (2000.0, 0.0, 0.0)),
    ]
    assert [call.args for call in attributes.set_user_attribute.call_args_list] == [
        ([10], 2, "CADIA_TEST"), ([11], 2, "CADIA_TEST"), ([12], 2, "CADIA_TEST")
    ]
    elements.delete_elements.assert_not_called()


def test_p0_04_orientation_variant_changes_only_orientation_points(beam_script, capsys):
    main, elements, attributes = beam_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_04_VIDE_ET_SAUVEGARDEE"
    main.__globals__["ESSAI"] = "ORIENTATION"
    main()
    assert [call.args for call in elements.create_rectangular_beam_points.call_args_list] == [
        (200.0, 400.0, (0.0, 0.0, 0.0), (3000.0, 0.0, 0.0), (0.0, 1000.0, 0.0)),
        (200.0, 400.0, (0.0, 1000.0, 0.0), (0.0, 4000.0, 0.0), (1000.0, 1000.0, 0.0)),
        (200.0, 400.0, (1000.0, 0.0, 0.0), (1000.0, 0.0, 3000.0), (1000.0, 1000.0, 0.0)),
    ]
    assert "Essai demandé: ORIENTATION" in capsys.readouterr().out
    assert attributes.set_user_attribute.call_count == 3
    elements.delete_elements.assert_not_called()


def test_p0_04_invalid_variant_is_blocked(beam_script, capsys):
    main, elements, attributes = beam_script
    main.__globals__.update(CONFIRMATION="COPIE_P0_04_VIDE_ET_SAUVEGARDEE", ESSAI="inconnu")
    main()
    assert "BLOQUÉ: ESSAI doit être REFERENCE ou ORIENTATION." in capsys.readouterr().out
    elements.get_all_identifiable_element_ids.assert_not_called()
    elements.create_rectangular_beam_points.assert_not_called()
    attributes.set_user_attribute.assert_not_called()


@pytest.mark.parametrize("failure", ["creation", "unidentified", "occupied", "readback"])
def test_p0_04_stops_without_deletion_after_failure(beam_script, failure, capsys):
    main, elements, attributes = beam_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_04_VIDE_ET_SAUVEGARDEE"
    if failure == "creation":
        elements.create_rectangular_beam_points.side_effect = RuntimeError("erreur Cadwork")
    elif failure == "unidentified":
        elements.get_all_identifiable_element_ids.side_effect = [[], []]
    elif failure == "occupied":
        attributes.get_user_attribute.side_effect = ["existant"]
    else:
        attributes.get_user_attribute.side_effect = ["", ""]
    with pytest.raises(RuntimeError):
        main()
    assert elements.create_rectangular_beam_points.call_count == 1
    elements.delete_elements.assert_not_called()
    if failure != "readback":
        attributes.set_user_attribute.assert_not_called()
    assert "Une pièce peut avoir été créée même sans ID retourné ou sans marqueur." in capsys.readouterr().out


def test_p0_04_repository_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-04.py").read_bytes() == (root / "P0-04" / "P0-04.py").read_bytes()


@pytest.fixture
def undo_script(monkeypatch):
    elements = ModuleType("element_controller")
    cadwork = ModuleType("cadwork")
    cadwork.point_3d = lambda *coordinates: coordinates
    elements.get_all_identifiable_element_ids = Mock(side_effect=[[], [10]])
    elements.create_rectangular_beam_points = Mock(return_value=10)
    elements.delete_elements = Mock()
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "cadwork", cadwork)
    path = Path(__file__).resolve().parents[1] / "phase0" / "P0-06" / "P0-06.py"
    return runpy.run_path(str(path))["main"], elements


def test_p0_06_requires_confirmation_and_empty_document(undo_script):
    main, elements = undo_script
    main()
    elements.get_all_identifiable_element_ids.assert_not_called()
    main.__globals__["CONFIRMATION"] = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"
    elements.get_all_identifiable_element_ids.side_effect = None
    elements.get_all_identifiable_element_ids.return_value = [10]
    main()
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()


def test_p0_06_deletes_only_identified_created_beam(undo_script, capsys):
    main, elements = undo_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"
    main()
    elements.delete_elements.assert_called_once_with([10])
    assert "vérifiez visuellement" in capsys.readouterr().out


@pytest.mark.parametrize("result", [None, True, 0, -1, [10]])
def test_p0_06_rejects_invalid_creation_result(undo_script, result):
    main, elements = undo_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"
    elements.create_rectangular_beam_points.return_value = result
    with pytest.raises(RuntimeError, match="ID inattendu"):
        main()
    elements.delete_elements.assert_not_called()


@pytest.mark.parametrize("ids", [[], [10, 11], [11]])
def test_p0_06_does_not_delete_when_identification_is_uncertain(undo_script, ids):
    main, elements = undo_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"
    elements.get_all_identifiable_element_ids.side_effect = [[], ids]
    with pytest.raises(RuntimeError, match="Éléments identifiables inattendus"):
        main()
    elements.delete_elements.assert_not_called()


@pytest.mark.parametrize(
    "operation", ["create_rectangular_beam_points", "get_all_identifiable_element_ids", "delete_elements"]
)
def test_p0_06_does_not_retry_deletion_after_error(undo_script, operation):
    main, elements = undo_script
    main.__globals__["CONFIRMATION"] = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"
    if operation == "get_all_identifiable_element_ids":
        elements.get_all_identifiable_element_ids.side_effect = [[], RuntimeError("erreur Cadwork")]
    else:
        getattr(elements, operation).side_effect = RuntimeError("erreur Cadwork")
    with pytest.raises(RuntimeError, match="erreur Cadwork"):
        main()
    assert elements.delete_elements.call_count == (1 if operation == "delete_elements" else 0)


def test_p0_06_repository_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-06.py").read_bytes() == (root / "P0-06" / "P0-06.py").read_bytes()


@pytest.fixture
def identifier_script(monkeypatch):
    elements = ModuleType("element_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    elements.get_element_cadwork_guid = Mock(return_value="test-guid")
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    path = Path(__file__).resolve().parents[1] / "phase0" / "P0-07" / "P0-07.py"
    return runpy.run_path(str(path))["main"], elements


@pytest.mark.parametrize("element_id", [0, -1, True, "10"])
def test_p0_07_rejects_invalid_id(identifier_script, element_id):
    main, elements = identifier_script
    main.__globals__["ELEMENT_ID"] = element_id
    main()
    elements.get_active_identifiable_element_ids.assert_not_called()
    elements.get_element_cadwork_guid.assert_not_called()


@pytest.mark.parametrize("ids", [[], [11], [10, 11]])
def test_p0_07_requires_exact_selection(identifier_script, ids, capsys):
    main, elements = identifier_script
    main.__globals__["ELEMENT_ID"] = 10
    elements.get_active_identifiable_element_ids.return_value = ids
    main()
    assert "BLOQUÉ: sélectionnez uniquement la pièce" in capsys.readouterr().out
    elements.get_element_cadwork_guid.assert_not_called()


def test_p0_07_reads_guid_of_selected_id(identifier_script, capsys):
    main, elements = identifier_script
    main.__globals__["ELEMENT_ID"] = 10
    main()
    elements.get_element_cadwork_guid.assert_called_once_with(10)
    output = capsys.readouterr().out
    assert "la lecture peut créer et enregistrer un GUID absent" in output
    assert "GUID relu: test-guid" in output


@pytest.mark.parametrize("guid", ["", "  ", None])
def test_p0_07_rejects_invalid_guid(identifier_script, guid):
    main, elements = identifier_script
    main.__globals__["ELEMENT_ID"] = 10
    elements.get_element_cadwork_guid.return_value = guid
    with pytest.raises(RuntimeError, match="GUID vide ou invalide"):
        main()


def test_p0_07_repository_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-07.py").read_bytes() == (root / "P0-07" / "P0-07.py").read_bytes()


@pytest.fixture
def transport_script():
    path = Path(__file__).resolve().parents[1] / "phase0" / "P0-08" / "P0-08.py"
    return runpy.run_path(str(path))


def test_p0_08_receives_fragmented_message_and_rejects_early_close(transport_script):
    receive = transport_script["_receive_exact"]
    connection = Mock()
    connection.recv.side_effect = [b"ab", b"cd"]
    assert receive(connection, 4) == b"abcd"
    connection.recv.side_effect = [b"a", b""]
    with pytest.raises(ConnectionError, match="message complet"):
        receive(connection, 4)


def test_p0_08_reports_success_only_for_verified_exchange(transport_script, monkeypatch, capsys):
    create_connection = socket.create_connection

    class CorruptReply:
        def __init__(self, connection):
            self.connection = connection

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.connection.close()

        def sendall(self, data):
            self.connection.sendall(data)

        def recv(self, length):
            data = self.connection.recv(length)
            return b"X" * len(data)

    monkeypatch.setattr(
        socket,
        "create_connection",
        lambda *args, **kwargs: CorruptReply(create_connection(*args, **kwargs)),
    )
    with pytest.raises(RuntimeError, match="Échange socket local invalide"):
        transport_script["main"]()
    assert "Latence aller-retour locale" not in capsys.readouterr().out


def test_p0_08_repository_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-08.py").read_bytes() == (root / "P0-08" / "P0-08.py").read_bytes()


def test_p0_08_event_inspection_lists_names_without_calling_them(transport_script, capsys):
    callback = Mock()
    modules = {
        "cadwork": SimpleNamespace(event_type=object(), __private_event=object()),
        "example_controller": SimpleNamespace(register_callback=callback, other=callback),
        "event_subscription_controller": SimpleNamespace(subscribe=callback, add=callback),
        "unrelated": SimpleNamespace(callback=callback),
    }
    main = transport_script["main"]
    main.__globals__.update(ESSAI="INSPECTION_EVENTS", sys=SimpleNamespace(modules=modules))
    main()
    output = capsys.readouterr().out
    assert "cadwork.event_type" in output
    assert "example_controller.register_callback" in output
    assert "event_subscription_controller.add" in output
    assert "example_controller.other" not in output
    assert "unrelated.callback" not in output
    assert "__private_event" not in output
    callback.assert_not_called()


def test_p0_08_event_inspection_reports_only_loaded_modules(transport_script, capsys):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="INSPECTION_EVENTS", sys=SimpleNamespace(modules={}))
    main()
    output = capsys.readouterr().out
    assert "Aucun nom candidat" in output
    assert "Absence de nom ne prouve pas" in output


@pytest.mark.parametrize(("close_by", "expected"), [
    ("timer", "Fin de la fenêtre : minuteur"),
    ("user", "Fin de la fenêtre : utilisateur"),
])
def test_p0_08_tk_loop_reports_how_window_closed(
    transport_script, monkeypatch, capsys, close_by, expected
):
    tkinter = ModuleType("tkinter")
    root = Mock()
    tkinter.Tk = Mock(return_value=root)
    tkinter.Label = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", tkinter)
    root.mainloop.side_effect = lambda: (
        root.after.call_args.args[1]() if close_by == "timer" else root.protocol.call_args.args[1]()
    )
    main = transport_script["main"]
    main.__globals__["ESSAI"] = "FENETRE_TK"
    main()
    assert root.after.call_args.args[0] == 3000
    root.destroy.assert_called_once_with()
    assert expected in capsys.readouterr().out


@pytest.fixture
def tk_auto_script(transport_script, tmp_path, monkeypatch):
    tkinter = ModuleType("tkinter")
    root = Mock()
    tkinter.Tk = Mock(return_value=root)
    tkinter.Label = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", tkinter)
    (tmp_path / "configuration.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_AUTO", "identifiant": "a" * 32,
    }), encoding="utf-8")
    main = transport_script["main"]
    main.__globals__.update(ESSAI="FENETRE_AUTO", DOSSIER_FICHIER=str(tmp_path))
    return main, root, tmp_path


def test_p0_08_tk_auto_responds_to_request_during_loop(tk_auto_script, capsys):
    main, root, directory = tk_auto_script

    def run_loop():
        assert (directory / "plugin.pret").exists()
        (directory / "demande.json").write_text(json.dumps({
            "essai": "CADIA_P0_08_AUTO", "identifiant": "a" * 32,
        }), encoding="utf-8")
        (directory / "demande.prete").touch()
        callbacks = {call.args[0]: call.args[1] for call in root.after.call_args_list}
        callbacks[200]()
        callbacks[8000]()

    root.mainloop.side_effect = run_loop
    main()
    assert json.loads((directory / "reponse.json").read_text(encoding="utf-8")) == {
        "essai": "CADIA_P0_08_AUTO", "identifiant": "a" * 32, "reponse": "RECU",
    }
    assert (directory / "reponse.prete").exists()
    root.destroy.assert_called_once_with()
    assert "Demande automatique lue" in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        main()


def test_p0_08_tk_dialogue_accepts_one_exchange(tk_auto_script, capsys):
    main, root, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_DIALOGUE"
    request = {"essai": test_name, "identifiant": "a" * 32}
    (directory / "configuration.json").write_text(json.dumps(request), encoding="utf-8")
    main.__globals__["ESSAI"] = "FENETRE_AUTO_DIALOGUE"

    def run_loop():
        (directory / "demande.json").write_text(json.dumps(request), encoding="utf-8")
        (directory / "demande.prete").touch()
        callbacks = {call.args[0]: call.args[1] for call in root.after.call_args_list}
        callbacks[200]()
        callbacks[120000]()

    root.mainloop.side_effect = run_loop
    main()
    assert json.loads((directory / "reponse.json").read_text(encoding="utf-8")) == dict(
        request, reponse="RECU",
    )
    assert "Aucun contrôleur Cadwork" in capsys.readouterr().out
    root.destroy.assert_called_once_with()


@pytest.mark.parametrize("early_response", [True, False])
def test_p0_08_dialogue_observer_waits_for_confirmation_and_records_timing(
    tk_auto_script, early_response
):
    main, _, directory = tk_auto_script
    request = {"essai": "CADIA_P0_08_AUTO_DIALOGUE", "identifiant": "a" * 32}
    (directory / "configuration.json").write_text(json.dumps(request), encoding="utf-8")
    clock = [0.0]

    def simulate(delay):
        clock[0] += delay
        if not (directory / "plugin.pret").exists():
            (directory / "plugin.pret").touch()
        elif not (directory / "dialogue.confirme").exists():
            assert not (directory / "demande.json").exists()
            (directory / "dialogue.confirme").touch()
        elif (directory / "demande.prete").exists() and (
            early_response or (directory / "observation.terminee").exists()
        ):
            (directory / "reponse.json").write_text(
                json.dumps(dict(request, reponse="RECU")), encoding="utf-8",
            )
            (directory / "reponse.prete").touch()

    main.__globals__["time"] = SimpleNamespace(monotonic=lambda: clock[0], sleep=simulate)
    main.__globals__["_wait_for_tk_auto"](directory, response_timeout=120, dialog_test=True)
    expected = "reponse" if early_response else "aucune_reponse_5s"
    assert (directory / "observation.terminee").read_text(encoding="utf-8") == expected


def test_p0_08_tk_auto_rejects_mismatched_request_and_closes(tk_auto_script):
    main, root, directory = tk_auto_script

    def run_loop():
        (directory / "demande.json").write_text(json.dumps({
            "essai": "CADIA_P0_08_AUTO", "identifiant": "b" * 32,
        }), encoding="utf-8")
        (directory / "demande.prete").touch()
        root.after.call_args_list[0].args[1]()

    root.mainloop.side_effect = run_loop
    with pytest.raises(ValueError, match="ne correspond pas"):
        main()
    root.quit.assert_called_once_with()
    root.destroy.assert_called_once_with()
    assert not (directory / "reponse.prete").exists()


def test_p0_08_tk_auto_reports_no_response_if_window_closes(tk_auto_script):
    main, root, directory = tk_auto_script
    root.mainloop.side_effect = lambda: root.protocol.call_args.args[1]()
    with pytest.raises(TimeoutError, match="Demandes automatiques incomplètes"):
        main()
    root.destroy.assert_called_once_with()
    assert not (directory / "reponse.prete").exists()


@pytest.mark.parametrize("valid_selection", [True, False])
def test_p0_08_tk_auto_read_uses_selected_piece_and_stops_on_bad_selection(
    tk_auto_script, monkeypatch, valid_selection
):
    main, root, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_LECTURE"
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": "a" * 32,
    }), encoding="utf-8")
    elements = ModuleType("element_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10] if valid_selection else [])
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=1500.0)
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "geometry_controller", geometry)
    main.__globals__["ESSAI"] = "FENETRE_AUTO_LECTURE"

    def run_loop():
        (directory / "demande.json").write_text(json.dumps({
            "essai": test_name, "identifiant": "a" * 32,
        }), encoding="utf-8")
        (directory / "demande.prete").touch()
        callbacks = {call.args[0]: call.args[1] for call in root.after.call_args_list}
        callbacks[200]()
        if valid_selection:
            callbacks[8000]()

    root.mainloop.side_effect = run_loop
    if valid_selection:
        main()
        response = json.loads((directory / "reponse.json").read_text(encoding="utf-8"))
        assert response["element_id"] == 10
        assert response["dimensions_mm"] == {"largeur": 100.0, "hauteur": 200.0, "longueur": 1500.0}
    else:
        with pytest.raises(ValueError, match="exactement une pièce"):
            main()
        geometry.get_width.assert_not_called()
        assert not (directory / "reponse.prete").exists()
    root.destroy.assert_called_once_with()


def test_p0_08_tk_auto_read_rejects_different_thread(tk_auto_script, monkeypatch):
    main, root, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_LECTURE"
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": "a" * 32,
    }), encoding="utf-8")
    main.__globals__.update(
        ESSAI="FENETRE_AUTO_LECTURE",
        threading=SimpleNamespace(get_ident=Mock(side_effect=[1, 2])),
    )

    def run_loop():
        (directory / "demande.json").write_text(json.dumps({
            "essai": test_name, "identifiant": "a" * 32,
        }), encoding="utf-8")
        (directory / "demande.prete").touch()
        root.after.call_args_list[0].args[1]()

    root.mainloop.side_effect = run_loop
    with pytest.raises(RuntimeError, match="fil du plugin"):
        main()
    root.destroy.assert_called_once_with()
    assert not (directory / "reponse.prete").exists()


@pytest.mark.parametrize("change_last", [False, True])
def test_p0_08_tk_auto_processes_repeated_reads_and_rejects_changed_piece(
    tk_auto_script, monkeypatch, change_last
):
    main, root, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_LECTURES"
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": "a" * 32,
    }), encoding="utf-8")
    elements = ModuleType("element_controller")
    elements.get_active_identifiable_element_ids = Mock(side_effect=[[10], [10], [11] if change_last else [10]])
    geometry = ModuleType("geometry_controller")
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=1500.0)
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "geometry_controller", geometry)
    main.__globals__["ESSAI"] = "FENETRE_AUTO_LECTURES"

    def run_loop():
        timer = root.after.call_args_list[1].args[1]
        for index in range(1, 4):
            (directory / f"demande_{index:02}.json").write_text(json.dumps({
                "essai": test_name, "identifiant": "a" * 32,
            }), encoding="utf-8")
            (directory / f"demande_{index:02}.prete").touch()
            callback = root.after.call_args_list[0 if index == 1 else -1].args[1]
            callback()
        if not change_last:
            timer()

    root.mainloop.side_effect = run_loop
    if change_last:
        with pytest.raises(ValueError, match="modifiées entre les lectures"):
            main()
        assert not (directory / "reponse_03.prete").exists()
    else:
        main()
        assert all((directory / f"reponse_{index:02}.prete").exists() for index in range(1, 4))
        assert root.after.call_args_list[1].args[0] == 15000
    root.destroy.assert_called_once_with()


def test_p0_08_auto_observer_sends_after_plugin_ready_and_checks_response(
    tk_auto_script, monkeypatch, capsys
):
    main, _, directory = tk_auto_script

    def simulate_plugin(_delay):
        if not (directory / "plugin.pret").exists():
            assert not (directory / "demande.json").exists()
            (directory / "plugin.pret").touch()
        elif (directory / "demande.prete").exists():
            request = json.loads((directory / "demande.json").read_text(encoding="utf-8"))
            response = dict(request, reponse="RECU")
            (directory / "reponse.json").write_text(json.dumps(response), encoding="utf-8")
            (directory / "reponse.prete").touch()

    monkeypatch.setattr("time.sleep", simulate_plugin)
    main.__globals__["_wait_for_tk_auto"](directory)
    output = capsys.readouterr().out
    assert "Demande déposée après préparation du plugin" in output
    assert "Réponse automatique vérifiée" in output
    with pytest.raises(FileExistsError):
        main.__globals__["_wait_for_tk_auto"](directory)


@pytest.mark.parametrize("valid_dimensions", [True, False])
def test_p0_08_auto_read_observer_validates_response(tk_auto_script, monkeypatch, valid_dimensions):
    main, _, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_LECTURE"
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": "a" * 32,
    }), encoding="utf-8")

    def simulate_plugin(_delay):
        if not (directory / "plugin.pret").exists():
            (directory / "plugin.pret").touch()
        elif (directory / "demande.prete").exists():
            response = {
                "essai": test_name, "identifiant": "a" * 32, "reponse": "RECU", "element_id": 10,
                "dimensions_mm": {"largeur": 100.0, "hauteur": 200.0,
                                  "longueur": 1500.0 if valid_dimensions else 0},
            }
            (directory / "reponse.json").write_text(json.dumps(response), encoding="utf-8")
            (directory / "reponse.prete").touch()

    monkeypatch.setattr("time.sleep", simulate_plugin)
    wait = main.__globals__["_wait_for_tk_auto"]
    if valid_dimensions:
        wait(directory, read_piece=True)
    else:
        with pytest.raises(ValueError, match="dimensions"):
            wait(directory, read_piece=True)


@pytest.mark.parametrize("different_last", [False, True])
def test_p0_08_auto_observer_verifies_all_repeated_reads(
    tk_auto_script, monkeypatch, capsys, different_last
):
    main, _, directory = tk_auto_script
    test_name = "CADIA_P0_08_AUTO_LECTURES"
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": "a" * 32,
    }), encoding="utf-8")

    def simulate_plugin(_delay):
        if not (directory / "plugin.pret").exists():
            (directory / "plugin.pret").touch()
            return
        for index in range(1, 4):
            if (directory / f"demande_{index:02}.prete").exists() and not (
                directory / f"reponse_{index:02}.prete"
            ).exists():
                response = {
                    "essai": test_name, "identifiant": "a" * 32, "reponse": "RECU",
                    "element_id": 11 if different_last and index == 3 else 10,
                    "dimensions_mm": {"largeur": 100.0, "hauteur": 200.0, "longueur": 1500.0},
                }
                (directory / f"reponse_{index:02}.json").write_text(json.dumps(response), encoding="utf-8")
                (directory / f"reponse_{index:02}.prete").touch()
                return

    monkeypatch.setattr("time.sleep", simulate_plugin)
    wait = main.__globals__["_wait_for_tk_auto"]
    if different_last:
        with pytest.raises(ValueError, match="différentes entre les réponses"):
            wait(directory, read_piece=True, repetitions=3)
    else:
        wait(directory, read_piece=True, repetitions=3)
        assert capsys.readouterr().out.count("Réponse automatique vérifiée") == 3


def test_p0_08_auto_observer_times_out_without_plugin(tk_auto_script):
    main, _, directory = tk_auto_script
    with pytest.raises(TimeoutError, match="Plugin non détecté"):
        main.__globals__["_wait_for_tk_auto"](directory, start_timeout=0)


def test_p0_08_thread_diagnostic_records_stages_without_overwriting(transport_script, tmp_path, monkeypatch):
    worker = transport_script["_thread_diagnostic_worker"]
    stages = transport_script["ETAPES_THREAD"]
    observed = []
    first_step = Mock()
    first_step.set.side_effect = lambda: observed.append(
        ("signal", [stage for stage in stages if (tmp_path / stage).exists()])
    )
    monkeypatch.setattr("time.sleep", lambda delay: observed.append(
        (delay, [stage for stage in stages if (tmp_path / stage).exists()])
    ))
    worker(tmp_path, first_step)
    assert observed == [(1, ["demarre"]), ("signal", ["demarre", "apres_1s"]),
                        (2, ["demarre", "apres_1s"]),
                        (3, ["demarre", "apres_1s", "apres_3s"])]
    first_step.set.assert_called_once_with()
    assert all((tmp_path / stage).exists() for stage in stages)
    with pytest.raises(FileExistsError):
        worker(tmp_path)


def test_p0_08_thread_diagnostic_starts_without_waiting(transport_script, tmp_path, monkeypatch):
    main = transport_script["main"]
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_DIAGNOSTIC_THREAD", "identifiant": "a" * 32,
    }), encoding="utf-8")
    main.__globals__.update(ESSAI="THREAD_DIAGNOSTIC", DOSSIER_FICHIER=str(tmp_path))
    thread = Mock()
    create_thread = Mock(return_value=thread)
    monkeypatch.setattr("threading.Thread", create_thread)
    main()
    thread.start.assert_called_once_with()
    thread.join.assert_not_called()
    assert create_thread.call_args.kwargs["daemon"] is True
    (tmp_path / "demarre").touch()
    with pytest.raises(FileExistsError):
        main()
    thread.start.assert_called_once_with()


@pytest.mark.parametrize(("completed", "message"), [
    (True, "Étape après 1 seconde confirmée pendant que le plugin était actif."),
    (False, "Étape après 1 seconde non confirmée pendant l'attente de 2 secondes."),
])
def test_p0_08_thread_control_reports_bounded_wait(
    transport_script, tmp_path, monkeypatch, capsys, completed, message
):
    main = transport_script["main"]
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_DIAGNOSTIC_THREAD", "identifiant": "a" * 32,
    }), encoding="utf-8")
    main.__globals__.update(ESSAI="THREAD_TEMOIN", DOSSIER_FICHIER=str(tmp_path))
    first_step = Mock()
    first_step.wait.return_value = completed
    thread = Mock()
    create_thread = Mock(return_value=thread)
    monkeypatch.setattr("threading.Event", lambda: first_step)
    monkeypatch.setattr("threading.Thread", create_thread)
    main()
    thread.start.assert_called_once_with()
    first_step.wait.assert_called_once_with(timeout=2)
    assert create_thread.call_args.kwargs["args"] == (tmp_path, first_step)
    assert message in capsys.readouterr().out


@pytest.mark.parametrize("complete", [True, False])
def test_p0_08_thread_observer_reports_complete_or_missing_stages(
    transport_script, tmp_path, monkeypatch, capsys, complete
):
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_DIAGNOSTIC_THREAD", "identifiant": "a" * 32,
    }), encoding="utf-8")
    stages = transport_script["ETAPES_THREAD"]

    def signal_stages(_delay):
        for stage in stages if complete else stages[:1]:
            (tmp_path / stage).touch()

    monkeypatch.setattr("time.sleep", signal_stages)
    transport_script["_wait_for_thread_diagnostic"](tmp_path, observation_timeout=0)
    output = capsys.readouterr().out
    if complete:
        assert "Toutes les étapes du fil ont été observées" in output
    else:
        assert "Étapes non observées" in output
        assert "Cause inconnue" in output
    with pytest.raises(FileExistsError):
        transport_script["_wait_for_thread_diagnostic"](tmp_path)


def test_p0_08_thread_observer_times_out_without_start(transport_script, tmp_path):
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_DIAGNOSTIC_THREAD", "identifiant": "a" * 32,
    }), encoding="utf-8")
    with pytest.raises(TimeoutError, match="Démarrage du fil non observé"):
        transport_script["_wait_for_thread_diagnostic"](tmp_path, start_timeout=0)


def test_p0_08_manual_file_exchange_and_existing_response(transport_script, tmp_path, capsys):
    main = transport_script["main"]
    request = {"essai": "CADIA_P0_08_FICHIER", "identifiant": "a" * 32}
    (tmp_path / "demande.json").write_text(json.dumps(request), encoding="utf-8")
    main.__globals__.update(ESSAI="FICHIER", DOSSIER_FICHIER=str(tmp_path))
    main()
    transport_script["_verify_file_test"](tmp_path)
    assert "Réponse vérifiée" in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        main()
    transport_script["_verify_file_test"](tmp_path)


def test_p0_08_manual_file_exchange_rejects_bad_request_and_response(transport_script, tmp_path):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="FICHIER", DOSSIER_FICHIER=str(tmp_path))
    request_path = tmp_path / "demande.json"
    request_path.write_text('{"essai": "CADIA_P0_08_FICHIER", "identifiant": "invalide"}')
    with pytest.raises(ValueError, match="Contenu de demande invalide"):
        main()
    assert not (tmp_path / "reponse.json").exists()
    request_path.write_text(
        json.dumps({"essai": "CADIA_P0_08_FICHIER", "identifiant": "a" * 32}),
        encoding="utf-8",
    )
    (tmp_path / "reponse.json").write_text(
        json.dumps({"essai": "CADIA_P0_08_FICHIER", "identifiant": "b" * 32, "reponse": "RECU"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Réponse absente, invalide ou différente"):
        transport_script["_verify_file_test"](tmp_path)


@pytest.fixture
def file_create_script(transport_script, tmp_path, monkeypatch):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    cadwork = ModuleType("cadwork")
    elements.get_all_identifiable_element_ids = Mock(side_effect=[[], [10], [10]])
    elements.create_rectangular_beam_points = Mock(return_value=10)
    elements.delete_elements = Mock()
    attributes.get_user_attribute = Mock(side_effect=["", "cadia:CADIA_TEST:" + "a" * 32,
                                                       "cadia:CADIA_TEST:" + "a" * 32])
    attributes.set_user_attribute = Mock()
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=1500.0)
    cadwork.point_3d = Mock(side_effect=lambda *coordinates: coordinates)
    for module in (elements, attributes, geometry, cadwork):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_CREATION", "identifiant": "a" * 32,
    }), encoding="utf-8")
    main = transport_script["main"]
    main.__globals__.update(
        ESSAI="FICHIER_CREATION", DOSSIER_FICHIER=str(tmp_path),
        CONFIRMATION_CREATION="COPIE_VIDE_ET_SAUVEGARDEE",
    )
    return main, transport_script["_verify_file_create"], elements, attributes, geometry, tmp_path


def test_p0_08_create_verifies_marker_dimensions_and_no_duplicate(file_create_script):
    main, verify, elements, attributes, _, directory = file_create_script
    main()
    verify(directory)
    marker = "cadia:CADIA_TEST:" + "a" * 32
    attributes.set_user_attribute.assert_called_once_with([10], 2, marker)
    elements.delete_elements.assert_not_called()
    assert (directory / "creation.demarree").read_text(encoding="utf-8") == "a" * 32
    assert (directory / "reponse.prete").read_text(encoding="utf-8") == "a" * 32
    with pytest.raises(FileExistsError):
        main()
    elements.create_rectangular_beam_points.assert_called_once()


@pytest.mark.parametrize("reason", ["confirmation", "existing", "claimed"])
def test_p0_08_create_rejects_unsafe_preconditions(file_create_script, reason):
    main, _, elements, _, _, directory = file_create_script
    if reason == "confirmation":
        main.__globals__["CONFIRMATION_CREATION"] = ""
    elif reason == "existing":
        elements.get_all_identifiable_element_ids.side_effect = None
        elements.get_all_identifiable_element_ids.return_value = [99]
    else:
        (directory / "creation.demarree").write_text("a" * 32, encoding="utf-8")
    with pytest.raises((ValueError, FileExistsError)):
        main()
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()
    assert not (directory / "reponse.prete").exists()


def test_p0_08_create_stops_on_bad_dimensions_without_deleting_or_retrying(file_create_script):
    main, _, elements, _, geometry, directory = file_create_script
    geometry.get_length.return_value = 1400.0
    with pytest.raises(RuntimeError, match="Dimensions relues inattendues"):
        main()
    assert (directory / "creation.demarree").exists()
    assert not (directory / "reponse.prete").exists()
    elements.delete_elements.assert_not_called()
    elements.get_all_identifiable_element_ids.side_effect = None
    elements.get_all_identifiable_element_ids.return_value = []
    with pytest.raises(FileExistsError):
        main()
    elements.create_rectangular_beam_points.assert_called_once()


def test_p0_08_create_verifier_rejects_mismatched_marker(file_create_script):
    main, verify, _, _, _, directory = file_create_script
    main()
    response_path = directory / "reponse.json"
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["marqueur"] = "cadia:autre"
    response_path.write_text(json.dumps(response), encoding="utf-8")
    with pytest.raises(ValueError, match="marqueur"):
        verify(directory)


@pytest.mark.parametrize("valid_dimensions", [True, False])
def test_p0_08_auto_create_uses_existing_creation_guards(file_create_script, monkeypatch, valid_dimensions):
    main, verify, elements, _, geometry, directory = file_create_script
    request_path = directory / "demande.json"
    request = request_path.read_text(encoding="utf-8")
    request_path.unlink()
    (directory / "configuration.json").write_text(request, encoding="utf-8")
    main.__globals__["ESSAI"] = "FENETRE_AUTO_CREATION"
    if not valid_dimensions:
        geometry.get_length.return_value = 1400.0
    tkinter = ModuleType("tkinter")
    root = Mock()
    tkinter.Tk = Mock(return_value=root)
    tkinter.Label = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", tkinter)

    def run_loop():
        assert (directory / "plugin.pret").exists()
        request_path.write_text(request, encoding="utf-8")
        (directory / "demande.prete").touch()
        callbacks = {call.args[0]: call.args[1] for call in root.after.call_args_list}
        callbacks[200]()
        if valid_dimensions:
            callbacks[15000]()

    root.mainloop.side_effect = run_loop
    if valid_dimensions:
        main()
        verify(directory)
    else:
        with pytest.raises(RuntimeError, match="Dimensions relues inattendues"):
            main()
        assert (directory / "creation.demarree").exists()
        assert not (directory / "reponse.prete").exists()
    root.destroy.assert_called_once_with()
    elements.create_rectangular_beam_points.assert_called_once()
    elements.delete_elements.assert_not_called()
    with pytest.raises(FileExistsError):
        main()
    elements.create_rectangular_beam_points.assert_called_once()


@pytest.mark.parametrize("failure", ["confirmation", "different_thread"])
def test_p0_08_auto_create_rejects_unsafe_setup(tk_auto_script, failure):
    main, root, directory = tk_auto_script
    test_name = "CADIA_P0_08_CREATION"
    request = {"essai": test_name, "identifiant": "a" * 32}
    (directory / "configuration.json").write_text(json.dumps(request), encoding="utf-8")
    create = Mock()
    main.__globals__.update(
        ESSAI="FENETRE_AUTO_CREATION", _test_file_create=create,
        CONFIRMATION_CREATION="" if failure == "confirmation" else "COPIE_VIDE_ET_SAUVEGARDEE",
        threading=SimpleNamespace(get_ident=Mock(side_effect=[1, 2])),
    )

    def run_loop():
        (directory / "demande.json").write_text(json.dumps(request), encoding="utf-8")
        (directory / "demande.prete").touch()
        root.after.call_args_list[0].args[1]()

    root.mainloop.side_effect = run_loop
    expected_error = ValueError if failure == "confirmation" else RuntimeError
    with pytest.raises(expected_error):
        main()
    create.assert_not_called()
    assert not (directory / "reponse.prete").exists()


@pytest.mark.parametrize("valid_confirmation", [True, False])
def test_p0_08_auto_create_observer_verifies_response(tk_auto_script, monkeypatch, valid_confirmation):
    main, _, directory = tk_auto_script
    test_name = "CADIA_P0_08_CREATION"
    identifier = "a" * 32
    (directory / "configuration.json").write_text(json.dumps({
        "essai": test_name, "identifiant": identifier,
    }), encoding="utf-8")

    def simulate_plugin(_delay):
        if not (directory / "plugin.pret").exists():
            (directory / "plugin.pret").touch()
        elif (directory / "demande.prete").exists():
            response = {
                "essai": test_name, "identifiant": identifier, "element_id": 10,
                "marqueur": "cadia:CADIA_TEST:" + identifier,
                "dimensions_mm": {"largeur": 100.0, "hauteur": 200.0, "longueur": 1500.0},
                "ids_retrouves": [10],
            }
            (directory / "reponse.json").write_text(json.dumps(response), encoding="utf-8")
            (directory / "reponse.prete").write_text(
                identifier if valid_confirmation else "b" * 32, encoding="utf-8",
            )

    monkeypatch.setattr("time.sleep", simulate_plugin)
    wait = main.__globals__["_wait_for_tk_auto"]
    if valid_confirmation:
        wait(directory, create_piece=True)
    else:
        with pytest.raises(ValueError, match="Confirmation de modification automatique invalide"):
            wait(directory, create_piece=True)


@pytest.fixture
def file_delete_script(transport_script, tmp_path, monkeypatch):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_all_identifiable_element_ids = Mock(side_effect=[[10], []])
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    elements.delete_elements = Mock()
    attributes.get_user_attribute = Mock(return_value="cadia:CADIA_TEST:" + "a" * 32)
    geometry.get_width = Mock(return_value=100.0)
    geometry.get_height = Mock(return_value=200.0)
    geometry.get_length = Mock(return_value=1500.0)
    for module in (elements, attributes, geometry):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    (tmp_path / "demande.json").write_text(json.dumps({
        "essai": "CADIA_P0_08_SUPPRESSION", "identifiant": "b" * 32,
        "creation": "a" * 32, "element_id": 10,
    }), encoding="utf-8")
    main = transport_script["main"]
    main.__globals__.update(
        ESSAI="FICHIER_SUPPRESSION", DOSSIER_FICHIER=str(tmp_path),
        CONFIRMATION_SUPPRESSION="SUPPRIMER_PIECE_TEST_CONFIRME",
    )
    return main, transport_script["_verify_file_delete"], elements, attributes, geometry, tmp_path


def test_p0_08_delete_verifies_selected_marked_piece_and_absent_id(file_delete_script):
    main, verify, elements, _, _, directory = file_delete_script
    main()
    verify(directory)
    elements.delete_elements.assert_called_once_with([10])
    assert (directory / "suppression.demarree").read_text(encoding="utf-8") == "b" * 32
    assert (directory / "reponse.prete").read_text(encoding="utf-8") == "b" * 32
    with pytest.raises(FileExistsError):
        main()
    elements.delete_elements.assert_called_once()


@pytest.mark.parametrize("reason", [
    "confirmation", "other_elements", "selection", "marker", "dimensions", "claimed", "bad_request",
])
def test_p0_08_delete_rejects_unsafe_preconditions(file_delete_script, reason):
    main, _, elements, attributes, geometry, directory = file_delete_script
    if reason == "confirmation":
        main.__globals__["CONFIRMATION_SUPPRESSION"] = ""
    elif reason == "other_elements":
        elements.get_all_identifiable_element_ids.side_effect = [[10, 11]]
    elif reason == "selection":
        elements.get_active_identifiable_element_ids.return_value = [11]
    elif reason == "marker":
        attributes.get_user_attribute.return_value = "autre"
    elif reason == "dimensions":
        geometry.get_length.return_value = 1400.0
    elif reason == "claimed":
        (directory / "suppression.demarree").write_text("b" * 32, encoding="utf-8")
    else:
        (directory / "demande.json").write_text("{}", encoding="utf-8")
    with pytest.raises((ValueError, FileExistsError)):
        main()
    elements.delete_elements.assert_not_called()
    assert not (directory / "reponse.prete").exists()


def test_p0_08_delete_does_not_claim_success_if_id_remains(file_delete_script):
    main, _, elements, _, _, directory = file_delete_script
    elements.get_all_identifiable_element_ids.side_effect = [[10], [10]]
    with pytest.raises(RuntimeError, match="ID encore identifiable"):
        main()
    elements.delete_elements.assert_called_once_with([10])
    assert (directory / "suppression.demarree").exists()
    assert not (directory / "reponse.prete").exists()


def test_p0_08_delete_verifier_rejects_mismatched_response(file_delete_script):
    main, verify, _, _, _, directory = file_delete_script
    main()
    response_path = directory / "reponse.json"
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["element_id"] = 11
    response_path.write_text(json.dumps(response), encoding="utf-8")
    with pytest.raises(ValueError, match="Réponse de suppression invalide"):
        verify(directory)


@pytest.mark.parametrize("case", ["valid", "selection", "changed_request", "thread", "unauthorized_id"])
def test_p0_08_auto_delete_checks_request_and_reuses_guards(file_delete_script, monkeypatch, case):
    main, verify, elements, _, _, directory = file_delete_script
    request_path = directory / "demande.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    request_path.unlink()
    (directory / "configuration.json").write_text(json.dumps(request), encoding="utf-8")
    main.__globals__.update(
        ESSAI="FENETRE_AUTO_SUPPRESSION", ID_SUPPRESSION_AUTORISE=11 if case == "unauthorized_id" else 10,
    )
    if case == "selection":
        elements.get_active_identifiable_element_ids.return_value = [11]
    if case == "thread":
        main.__globals__["threading"] = SimpleNamespace(get_ident=Mock(side_effect=[1, 2]))
    tkinter = ModuleType("tkinter")
    root = Mock()
    tkinter.Tk = Mock(return_value=root)
    tkinter.Label = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", tkinter)

    def run_loop():
        assert (directory / "plugin.pret").exists()
        sent = dict(request, element_id=11) if case == "changed_request" else request
        request_path.write_text(json.dumps(sent), encoding="utf-8")
        (directory / "demande.prete").touch()
        callbacks = {call.args[0]: call.args[1] for call in root.after.call_args_list}
        callbacks[200]()
        if case == "valid":
            callbacks[15000]()

    root.mainloop.side_effect = run_loop
    if case == "valid":
        main()
        verify(directory)
        assert "fin de la suppression" in tkinter.Label.call_args.kwargs["text"]
        elements.delete_elements.assert_called_once_with([10])
        with pytest.raises(FileExistsError):
            main()
        elements.delete_elements.assert_called_once()
    else:
        with pytest.raises((ValueError, RuntimeError)):
            main()
        elements.delete_elements.assert_not_called()
        assert not (directory / "reponse.prete").exists()


@pytest.mark.parametrize("valid_confirmation", [True, False])
def test_p0_08_auto_delete_observer_validates_response(tk_auto_script, monkeypatch, valid_confirmation):
    main, _, directory = tk_auto_script
    request = {
        "essai": "CADIA_P0_08_SUPPRESSION", "identifiant": "b" * 32,
        "creation": "a" * 32, "element_id": 10,
    }
    (directory / "configuration.json").write_text(json.dumps(request), encoding="utf-8")

    def simulate_plugin(_delay):
        if not (directory / "plugin.pret").exists():
            assert not (directory / "demande.json").exists()
            (directory / "plugin.pret").touch()
        elif (directory / "demande.prete").exists():
            assert json.loads((directory / "demande.json").read_text(encoding="utf-8")) == request
            response = dict(request, id_absent_des_identifiables=True)
            (directory / "reponse.json").write_text(json.dumps(response), encoding="utf-8")
            (directory / "reponse.prete").write_text(
                request["identifiant"] if valid_confirmation else "c" * 32, encoding="utf-8",
            )

    monkeypatch.setattr("time.sleep", simulate_plugin)
    wait = main.__globals__["_wait_for_tk_auto"]
    if valid_confirmation:
        wait(directory, delete_piece=True)
    else:
        with pytest.raises(ValueError, match="Confirmation de modification automatique invalide"):
            wait(directory, delete_piece=True)


def test_p0_08_external_delete_wait_checks_completed_response(file_delete_script, monkeypatch, capsys):
    main, verify, _, _, _, directory = file_delete_script
    monkeypatch.setattr("time.sleep", lambda _: main())
    main.__globals__["_wait_for_file_response"](
        directory, "CADIA_P0_08_SUPPRESSION", verify,
        read_request=main.__globals__["_read_delete_identifier"],
    )
    assert "Réponse de suppression vérifiée" in capsys.readouterr().out


def test_p0_08_delete_request_uses_verified_creation(file_create_script, monkeypatch, tmp_path):
    main, _, _, _, _, creation_directory = file_create_script
    main()
    make_directory = Mock(return_value=str(tmp_path / "suppression"))
    (tmp_path / "suppression").mkdir()
    monkeypatch.setattr("tempfile.mkdtemp", make_directory)
    with pytest.raises(ValueError, match="ID autorisé"):
        main.__globals__["_prepare_delete_test"](creation_directory, expected_element_id=11)
    make_directory.assert_not_called()
    delete_directory = main.__globals__["_prepare_delete_test"](creation_directory)
    request = json.loads((delete_directory / "demande.json").read_text(encoding="utf-8"))
    assert request["creation"] == "a" * 32
    assert request["element_id"] == 10
    assert request["essai"] == "CADIA_P0_08_SUPPRESSION"
    (creation_directory / "reponse.prete").write_text("mauvais", encoding="utf-8")
    with pytest.raises(ValueError, match="Confirmation de création invalide"):
        main.__globals__["_prepare_delete_test"](creation_directory)
    make_directory.assert_called_once()


@pytest.fixture
def p0_09_script(monkeypatch):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_all_identifiable_element_ids = Mock(return_value=[])
    elements.create_rectangular_beam_points = Mock(return_value=10)
    geometry.get_width = Mock(return_value=0.0)
    elements.delete_elements = Mock()
    attributes.get_user_attribute = Mock(side_effect=["", "cadia:CADIA_TEST:P0-09_ZERO"])
    attributes.set_user_attribute = Mock()
    cadwork = ModuleType("cadwork")
    cadwork.point_3d = Mock(side_effect=lambda *coordinates: coordinates)
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "attribute_controller", attributes)
    monkeypatch.setitem(sys.modules, "geometry_controller", geometry)
    monkeypatch.setitem(sys.modules, "cadwork", cadwork)
    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-09" / "P0-09.py"
    main = runpy.run_path(str(script))["main"]
    return main, elements


def test_p0_09_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-09.py").read_bytes() == (root / "P0-09" / "P0-09.py").read_bytes()


@pytest.mark.parametrize("reason", ["confirmation", "case", "existing"])
def test_p0_09_blocks_unsafe_setup(p0_09_script, reason):
    main, elements = p0_09_script
    main.__globals__.update(
        CONFIRMATION="" if reason == "confirmation" else "FICHIER_TEST_VIDE_ET_SAUVEGARDE",
        CAS="AUCUN" if reason == "case" else "DIMENSION_ZERO",
    )
    if reason == "existing":
        elements.get_all_identifiable_element_ids.return_value = [10]
        with pytest.raises(ValueError, match="éléments identifiables"):
            main()
    else:
        main()
    elements.create_rectangular_beam_points.assert_not_called()
    sys.modules["geometry_controller"].get_width.assert_not_called()
    elements.delete_elements.assert_not_called()


def test_p0_09_zero_dimension_marks_but_never_deletes_created_piece(p0_09_script, capsys):
    main, elements = p0_09_script
    main.__globals__.update(
        CONFIRMATION="FICHIER_TEST_VIDE_ET_SAUVEGARDE", CAS="DIMENSION_ZERO",
    )
    elements.get_all_identifiable_element_ids.side_effect = [[], [10]]
    main()
    elements.create_rectangular_beam_points.assert_called_once()
    sys.modules["geometry_controller"].get_width.assert_not_called()
    elements.delete_elements.assert_not_called()
    sys.modules["attribute_controller"].set_user_attribute.assert_called_once_with(
        [10], 2, "cadia:CADIA_TEST:P0-09_ZERO",
    )
    assert "Dimension 0: retour 10" in capsys.readouterr().out


def test_p0_09_zero_dimension_stops_if_created_id_is_uncertain(p0_09_script):
    main, elements = p0_09_script
    main.__globals__.update(CONFIRMATION="FICHIER_TEST_VIDE_ET_SAUVEGARDE", CAS="DIMENSION_ZERO")
    elements.get_all_identifiable_element_ids.side_effect = [[], [10, 11]]
    with pytest.raises(RuntimeError, match="incohérents"):
        main()
    sys.modules["attribute_controller"].set_user_attribute.assert_not_called()
    elements.delete_elements.assert_not_called()


@pytest.mark.parametrize("case", ["DIMENSION_ZERO", "ID_INEXISTANT"])
def test_p0_09_preserves_errors_and_does_not_run_other_case(p0_09_script, case):
    main, elements = p0_09_script
    main.__globals__.update(CONFIRMATION="FICHIER_TEST_VIDE_ET_SAUVEGARDE", CAS=case)
    tested = (
        elements.create_rectangular_beam_points if case == "DIMENSION_ZERO"
        else sys.modules["geometry_controller"].get_width
    )
    other = (
        sys.modules["geometry_controller"].get_width if case == "DIMENSION_ZERO"
        else elements.create_rectangular_beam_points
    )
    tested.side_effect = RuntimeError("erreur Cadwork simulée")
    with pytest.raises(RuntimeError, match="erreur Cadwork simulée"):
        main()
    tested.assert_called_once()
    other.assert_not_called()
    elements.delete_elements.assert_not_called()


def test_p0_09_invalid_id_returns_without_modification(p0_09_script, capsys):
    main, elements = p0_09_script
    main.__globals__.update(CONFIRMATION="FICHIER_TEST_VIDE_ET_SAUVEGARDE", CAS="ID_INEXISTANT")
    main()
    sys.modules["geometry_controller"].get_width.assert_called_once_with(2147483647)
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()
    assert "ID inexistant: retour 0.0" in capsys.readouterr().out


@pytest.fixture
def p0_10_script(monkeypatch, tmp_path):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    cadwork = ModuleType("cadwork")
    ids = []
    markers = {}

    def create(*_args):
        element_id = len(ids) + 1
        ids.append(element_id)
        return element_id

    def set_marker(element_ids, number, value):
        assert number == 2 and len(element_ids) == 1
        markers[element_ids[0]] = value

    elements.get_all_identifiable_element_ids = Mock(side_effect=lambda: ids.copy())
    elements.create_rectangular_beam_points = Mock(side_effect=create)
    elements.delete_elements = Mock()
    attributes.get_user_attribute = Mock(side_effect=lambda element_id, _number: markers.get(element_id, ""))
    attributes.set_user_attribute = Mock(side_effect=set_marker)
    geometry.get_width = Mock(return_value=100.0)
    cadwork.point_3d = Mock(side_effect=lambda *coordinates: coordinates)
    for module in (elements, attributes, geometry, cadwork):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-10" / "P0-10.py"
    main = runpy.run_path(str(script))["main"]
    main.__globals__["__file__"] = str(tmp_path / "P0-10.py")
    return main, elements, attributes, geometry, ids, markers


def test_p0_10_copies_match():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-10.py").read_bytes() == (root / "P0-10" / "P0-10.py").read_bytes()


@pytest.mark.parametrize("reason", ["confirmation", "existing"])
def test_p0_10_blocks_unsafe_setup(p0_10_script, reason):
    main, elements, _, _, ids, _ = p0_10_script
    if reason == "existing":
        ids.append(999)
        main.__globals__["CONFIRMATION"] = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
        with pytest.raises(ValueError, match="éléments identifiables"):
            main()
    else:
        main()
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()


def test_p0_10_measures_100_marked_elements_without_deleting(p0_10_script, capsys):
    main, elements, attributes, geometry, ids, markers = p0_10_script
    main.__globals__["CONFIRMATION"] = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
    original_handlers = logging.getLogger().handlers[:]
    main()
    assert logging.getLogger().handlers == original_handlers
    assert len(ids) == len(markers) == 100
    assert len(set(markers.values())) == 100
    assert all(value.startswith("cadia:CADIA_TEST:P0-10:") for value in markers.values())
    assert elements.create_rectangular_beam_points.call_count == 100
    assert attributes.set_user_attribute.call_count == 100
    assert [call.args[0] for call in geometry.get_width.call_args_list] == ids
    elements.delete_elements.assert_not_called()
    output = capsys.readouterr().out
    assert "Créations confirmées : 100" in output
    assert "Largeurs relues sur éléments distincts : 100" in output
    assert "Éléments examinés pour la recherche : 100" in output
    assert "Correspondances du marqueur : 1" in output
    assert "Lecture de 1000 éléments distincts : non mesurée." in output
    log = Path(main.__globals__["__file__"]).with_name("P0-10.log").read_text(encoding="utf-8")
    assert "Créations confirmées : 100" in log
    assert "Lecture de 1000 éléments distincts : non mesurée." in log


def test_p0_10_stops_without_deletion_after_creation_error(p0_10_script, capsys):
    main, elements, _, geometry, ids, markers = p0_10_script
    main.__globals__["CONFIRMATION"] = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
    create = elements.create_rectangular_beam_points.side_effect

    def fail_after_three(*args):
        if len(ids) == 3:
            raise RuntimeError("échec de création simulé")
        return create(*args)

    elements.create_rectangular_beam_points.side_effect = fail_after_three
    with pytest.raises(RuntimeError, match="échec de création simulé"):
        main()
    assert len(ids) == len(markers) == 3
    geometry.get_width.assert_not_called()
    elements.delete_elements.assert_not_called()
    assert "Marqueurs confirmés avant arrêt : 3" in capsys.readouterr().out
    log = Path(main.__globals__["__file__"]).with_name("P0-10.log").read_text(encoding="utf-8")
    assert "Traceback (most recent call last)" in log
    assert "RuntimeError: échec de création simulé" in log


def test_p0_10_rejects_missing_marker_during_search(p0_10_script, capsys):
    main, elements, attributes, _, _, markers = p0_10_script
    main.__globals__["CONFIRMATION"] = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
    read_marker = attributes.get_user_attribute.side_effect
    calls = {}

    def missing_on_search(element_id, number):
        calls[element_id] = calls.get(element_id, 0) + 1
        if element_id == 100 and calls[element_id] == 3:
            return ""
        return read_marker(element_id, number)

    attributes.get_user_attribute.side_effect = missing_on_search
    with pytest.raises(RuntimeError, match="marqueurs retrouvés inattendus"):
        main()
    assert len(markers) == 100
    elements.delete_elements.assert_not_called()
    assert "Correspondances du marqueur" not in capsys.readouterr().out


def test_p0_10_log_appends_between_runs(p0_10_script):
    main, elements, _, _, _, _ = p0_10_script
    main()
    main()
    log = Path(main.__globals__["__file__"]).with_name("P0-10.log").read_text(encoding="utf-8")
    assert log.count("BLOQUÉ: fichier de test vide") == 2
    elements.create_rectangular_beam_points.assert_not_called()


def test_p0_10_refuses_to_run_if_log_cannot_be_opened(p0_10_script, tmp_path):
    main, elements, _, _, _, _ = p0_10_script
    main.__globals__.update(
        CONFIRMATION="FICHIER_TEST_VIDE_ET_SAUVEGARDE",
        __file__=str(tmp_path / "missing" / "P0-10.py"),
    )
    with pytest.raises(OSError):
        main()
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()


def test_p0_10_stops_if_log_write_fails_after_creation(p0_10_script, monkeypatch):
    main, elements, _, _, ids, markers = p0_10_script
    main.__globals__["CONFIRMATION"] = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
    handler = main.__globals__["_FileHandler"]
    original_open = handler._open

    class FailingStream:
        def __init__(self, stream):
            self.stream = stream

        def write(self, text):
            if "Création 1 :" in text:
                raise OSError("écriture du journal impossible")
            return self.stream.write(text)

        def flush(self):
            self.stream.flush()

        def close(self):
            self.stream.close()

    monkeypatch.setattr(handler, "_open", lambda self: FailingStream(original_open(self)))
    with pytest.raises(OSError, match="écriture du journal impossible"):
        main()
    assert len(ids) == 1
    assert not markers
    elements.delete_elements.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10.log").read_text(encoding="utf-8")
    assert "OSError: écriture du journal impossible" in log


@pytest.fixture
def p0_10_width_diagnostic(monkeypatch, tmp_path):
    elements = ModuleType("element_controller")
    attributes = ModuleType("attribute_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_all_identifiable_element_ids = Mock(return_value=[1, 2, 3])
    elements.create_rectangular_beam_points = Mock()
    elements.delete_elements = Mock()
    markers = {1: "cadia:CADIA_TEST:P0-10:token:1", 2: "cadia:CADIA_TEST:P0-10:token:2", 3: "other"}
    attributes.get_user_attribute = Mock(side_effect=lambda element_id, _: markers[element_id])
    attributes.set_user_attribute = Mock()
    geometry.get_width = Mock(side_effect=lambda element_id: {1: 100.0, 2: 99.99999999999999}[element_id])
    for module in (elements, attributes, geometry):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    script = Path(__file__).resolve().parents[1] / "phase0" / "P0-10-DIAG" / "P0-10-DIAG.py"
    main = runpy.run_path(str(script))["main"]
    main.__globals__["__file__"] = str(tmp_path / "P0-10-DIAG.py")
    return main, elements, attributes, geometry, markers


def test_p0_10_width_diagnostic_blocks_without_confirmation(p0_10_width_diagnostic):
    main, elements, attributes, geometry, _ = p0_10_width_diagnostic
    main()
    elements.get_all_identifiable_element_ids.assert_not_called()
    attributes.get_user_attribute.assert_not_called()
    geometry.get_width.assert_not_called()


def test_p0_10_width_diagnostic_logs_raw_values_without_changes(p0_10_width_diagnostic):
    main, elements, attributes, geometry, _ = p0_10_width_diagnostic
    main.__globals__["CONFIRMATION"] = "LECTURE_SEULE_P0_10"
    main()
    assert [call.args[0] for call in geometry.get_width.call_args_list] == [1, 2]
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()
    attributes.set_user_attribute.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "ID: 2 | marqueur: cadia:CADIA_TEST:P0-10:token:2 | largeur brute: 99.99999999999999" in log
    assert "Éléments marqués P0-10 lus : 2" in log
    assert "Largeurs différentes de 100.0 : 1" in log


def test_p0_10_width_diagnostic_reports_missing_markers(p0_10_width_diagnostic):
    main, _, _, geometry, markers = p0_10_width_diagnostic
    main.__globals__["CONFIRMATION"] = "LECTURE_SEULE_P0_10"
    markers.update({1: "", 2: ""})
    with pytest.raises(RuntimeError, match="Aucun élément identifiable marqué P0-10"):
        main()
    geometry.get_width.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "Aucun élément identifiable marqué P0-10" in log
    assert "masqués définitivement" in log


def test_p0_10_width_diagnostic_preserves_read_errors(p0_10_width_diagnostic):
    main, elements, attributes, geometry, _ = p0_10_width_diagnostic
    main.__globals__["CONFIRMATION"] = "LECTURE_SEULE_P0_10"
    geometry.get_width.side_effect = RuntimeError("lecture simulée impossible")
    with pytest.raises(RuntimeError, match="lecture simulée impossible"):
        main()
    elements.delete_elements.assert_not_called()
    attributes.set_user_attribute.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "RuntimeError: lecture simulée impossible" in log


def test_p0_10_width_measurement_reads_and_searches_existing_elements(p0_10_width_diagnostic):
    main, elements, attributes, geometry, markers = p0_10_width_diagnostic
    main.__globals__.update(CONFIRMATION="LECTURE_SEULE_P0_10", MODE="MESURE")
    elements.get_all_identifiable_element_ids.return_value = list(range(1, 101))
    markers.update({i: f"cadia:CADIA_TEST:P0-10:{'a' * 32}:{i}" for i in range(1, 101)})
    geometry.get_width.side_effect = lambda element_id: 100.009 if element_id == 42 else 100.0
    main()
    assert geometry.get_width.call_count == 200
    assert elements.get_all_identifiable_element_ids.call_count == 2
    elements.create_rectangular_beam_points.assert_not_called()
    elements.delete_elements.assert_not_called()
    attributes.set_user_attribute.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "Temps brut des 100 lectures de largeur, boucle Python comprise (ms)" in log
    assert "Largeurs validées : 100 | tolérance d'essai (mm) : 0.01" in log
    assert "Éléments examinés pour la recherche : 100" in log
    assert "Correspondances exactes du marqueur : 1 | ID : 100" in log
    assert "Temps de recherche par marqueur, liste et boucle comprises (ms)" in log


@pytest.mark.parametrize("width", [100.011, float("nan")])
def test_p0_10_width_measurement_refuses_invalid_widths(p0_10_width_diagnostic, width):
    main, elements, attributes, geometry, markers = p0_10_width_diagnostic
    main.__globals__.update(CONFIRMATION="LECTURE_SEULE_P0_10", MODE="MESURE")
    elements.get_all_identifiable_element_ids.return_value = list(range(1, 101))
    markers.update({i: f"cadia:CADIA_TEST:P0-10:{'a' * 32}:{i}" for i in range(1, 101)})
    geometry.get_width.side_effect = lambda element_id: width if element_id == 42 else 100.0
    with pytest.raises(RuntimeError, match="Lecture de largeur non validée"):
        main()
    assert elements.get_all_identifiable_element_ids.call_count == 1
    elements.delete_elements.assert_not_called()
    attributes.set_user_attribute.assert_not_called()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "Largeur hors tolérance ou non finie, ID : 42" in log
    assert "Temps de recherche par marqueur" not in log


def test_p0_10_width_measurement_refuses_incomplete_group(p0_10_width_diagnostic):
    main, elements, _, geometry, markers = p0_10_width_diagnostic
    main.__globals__.update(CONFIRMATION="LECTURE_SEULE_P0_10", MODE="MESURE")
    elements.get_all_identifiable_element_ids.return_value = list(range(1, 100))
    markers.update({i: f"cadia:CADIA_TEST:P0-10:{'a' * 32}:{i}" for i in range(1, 100)})
    geometry.get_width.side_effect = lambda _: 100.0
    with pytest.raises(RuntimeError, match="groupe complet de 100"):
        main()
    assert geometry.get_width.call_count == 99
    assert elements.get_all_identifiable_element_ids.call_count == 1


def test_p0_10_width_measurement_refuses_mixed_groups(p0_10_width_diagnostic):
    main, elements, _, geometry, markers = p0_10_width_diagnostic
    main.__globals__.update(CONFIRMATION="LECTURE_SEULE_P0_10", MODE="MESURE")
    elements.get_all_identifiable_element_ids.return_value = list(range(1, 101))
    markers.update({i: f"cadia:CADIA_TEST:P0-10:{'a' * 32}:{i}" for i in range(1, 101)})
    markers[100] = f"cadia:CADIA_TEST:P0-10:{'b' * 32}:100"
    geometry.get_width.side_effect = lambda _: 100.0
    with pytest.raises(RuntimeError, match="groupe complet de 100"):
        main()
    assert elements.get_all_identifiable_element_ids.call_count == 1


def test_p0_10_width_measurement_rejects_missing_marker(p0_10_width_diagnostic):
    main, elements, attributes, geometry, markers = p0_10_width_diagnostic
    main.__globals__.update(CONFIRMATION="LECTURE_SEULE_P0_10", MODE="MESURE")
    elements.get_all_identifiable_element_ids.return_value = list(range(1, 101))
    markers.update({i: f"cadia:CADIA_TEST:P0-10:{'a' * 32}:{i}" for i in range(1, 101)})
    geometry.get_width.side_effect = lambda _: 100.0
    attributes.get_user_attribute.side_effect = (
        lambda element_id, _: "" if attributes.get_user_attribute.call_count > 100 and element_id == 100
        else markers[element_id]
    )
    with pytest.raises(RuntimeError, match="correspondance du marqueur inattendue"):
        main()
    log = Path(main.__globals__["__file__"]).with_name("P0-10-DIAG.log").read_text(encoding="utf-8")
    assert "Temps de recherche par marqueur" not in log


@pytest.fixture
def p0_11_script():
    root = Path(__file__).resolve().parents[1] / "phase0"
    assert (root / "P0-11.py").read_bytes() == (root / "P0-11" / "P0-11.py").read_bytes()
    return runpy.run_path(str(root / "P0-11" / "P0-11.py"))["main"]


@pytest.mark.parametrize(
    ("mode", "module_name", "names"),
    [
        ("ENDTYPE", "endtype_controller", ("create_new_endtype", "set_endtype_id_start")),
        ("MACHINE", "machine_controller", ("calculate_btl_machine_data", "export_btl")),
        ("CONNECTEUR", "connector_axis_controller", ("check_axis", "create_standard_connector")),
    ],
)
def test_p0_11_target_lists_all_public_names_without_calling_them(
    p0_11_script, monkeypatch, capsys, mode, module_name, names
):
    module = ModuleType(module_name)
    for name in names:
        setattr(module, name, Mock())
    module._private = Mock()
    monkeypatch.setitem(sys.modules, module_name, module)
    p0_11_script.__globals__["MODE"] = mode
    p0_11_script()
    output = capsys.readouterr().out
    assert f"Module chargé: {module_name}" in output
    for name in names:
        assert f"nom non vérifié: {name}" in output
        getattr(module, name).assert_not_called()
    assert "_private" not in output


@pytest.mark.parametrize(("mode", "module_name"), [
    ("ENDTYPE", "endtype_controller"), ("MACHINE", "machine_controller"),
    ("CONNECTEUR", "connector_axis_controller"),
    ("ELEMENTS", "element_controller"),
])
def test_p0_11_target_reports_and_propagates_import_failure(
    p0_11_script, monkeypatch, capsys, mode, module_name
):
    original_import = builtins.__import__

    def failing_import(name, *args, **kwargs):
        if name == module_name:
            raise ModuleNotFoundError("module simulé absent")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", failing_import)
    p0_11_script.__globals__["MODE"] = mode
    with pytest.raises(ModuleNotFoundError, match="module simulé absent"):
        p0_11_script()
    assert f"ÉCHEC de l'import du module {module_name}" in capsys.readouterr().out


def test_p0_11_rejects_invalid_mode(p0_11_script):
    p0_11_script.__globals__["MODE"] = "INVALIDE"
    with pytest.raises(ValueError, match="MODE doit être"):
        p0_11_script()


def test_p0_11_default_does_not_import_target_controllers(p0_11_script, monkeypatch):
    original_import = builtins.__import__

    def forbid_target(name, *args, **kwargs):
        if name in ("endtype_controller", "machine_controller", "connector_axis_controller", "element_controller"):
            raise AssertionError("Le mode par défaut ne doit pas importer ce module")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", forbid_target)
    p0_11_script()


def test_p0_11_elements_lists_present_and_missing_candidates_without_calling_them(
    p0_11_script, monkeypatch, capsys
):
    module = ModuleType("element_controller")
    module.create_drilling_points = Mock()
    module.cut_cross_lap = Mock()
    module.unrelated = Mock()
    monkeypatch.setitem(sys.modules, "element_controller", module)
    p0_11_script.__globals__["MODE"] = "ELEMENTS"
    p0_11_script()
    output = capsys.readouterr().out
    assert "Module chargé: element_controller" in output
    assert "nom non vérifié: create_drilling_points" in output
    assert "nom non vérifié: cut_cross_lap" in output
    assert "nom absent de l'inventaire: cut_t_lap" in output
    assert "Nombre de noms candidats présents: 2 / 27" in output
    assert "unrelated" not in output
    module.create_drilling_points.assert_not_called()
    module.cut_cross_lap.assert_not_called()
    module.unrelated.assert_not_called()


@pytest.fixture
def file_read_script(transport_script, tmp_path, monkeypatch):
    elements = ModuleType("element_controller")
    geometry = ModuleType("geometry_controller")
    elements.get_active_identifiable_element_ids = Mock(return_value=[10])
    geometry.get_width = Mock(return_value=200.0)
    geometry.get_height = Mock(return_value=400.0)
    geometry.get_length = Mock(return_value=3000.0)
    monkeypatch.setitem(sys.modules, "element_controller", elements)
    monkeypatch.setitem(sys.modules, "geometry_controller", geometry)
    (tmp_path / "demande.json").write_text(
        json.dumps({"essai": "CADIA_P0_08_LECTURE", "identifiant": "a" * 32}),
        encoding="utf-8",
    )
    main = transport_script["main"]
    main.__globals__.update(ESSAI="FICHIER_LECTURE", DOSSIER_FICHIER=str(tmp_path))
    return main, transport_script["_verify_file_read"], elements, geometry, tmp_path


def test_p0_08_file_read_returns_selection_and_dimensions(file_read_script, capsys):
    main, verify, elements, geometry, directory = file_read_script
    main()
    verify(directory)
    assert json.loads((directory / "reponse.json").read_text(encoding="utf-8")) == {
        "essai": "CADIA_P0_08_LECTURE", "identifiant": "a" * 32, "element_id": 10,
        "dimensions_mm": {"largeur": 200.0, "hauteur": 400.0, "longueur": 3000.0},
    }
    assert (directory / "reponse.prete").read_text(encoding="utf-8") == "a" * 32
    elements.get_active_identifiable_element_ids.assert_called_once_with()
    for read in (geometry.get_width, geometry.get_height, geometry.get_length):
        read.assert_called_once_with(10)
    assert "Réponse vérifiée" in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        main()


@pytest.mark.parametrize("ids", [[], [10, 11], [0], [True]])
def test_p0_08_file_read_rejects_wrong_selection(file_read_script, ids):
    main, _, elements, geometry, directory = file_read_script
    elements.get_active_identifiable_element_ids.return_value = ids
    with pytest.raises(ValueError):
        main()
    geometry.get_width.assert_not_called()
    assert not (directory / "reponse.json").exists()


@pytest.mark.parametrize("value", [0.0, float("nan"), float("inf")])
def test_p0_08_file_read_rejects_invalid_dimensions(file_read_script, value):
    main, _, _, geometry, directory = file_read_script
    geometry.get_width.return_value = value
    with pytest.raises(ValueError, match="Dimensions invalides"):
        main()
    assert not (directory / "reponse.json").exists()


def test_p0_08_file_read_verifier_rejects_other_request(file_read_script):
    main, verify, _, _, directory = file_read_script
    main()
    response_path = directory / "reponse.json"
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["identifiant"] = "b" * 32
    response_path.write_text(json.dumps(response), encoding="utf-8")
    with pytest.raises(ValueError, match="différente de la demande"):
        verify(directory)


def test_p0_08_external_wait_reads_only_completed_response(file_read_script, monkeypatch, capsys):
    main, _, _, _, directory = file_read_script
    wait = main.__globals__["_wait_for_file_read"]
    sleep = Mock(side_effect=lambda _: main())
    monkeypatch.setattr("time.sleep", sleep)
    wait(directory)
    sleep.assert_called_once_with(0.2)
    assert "Réponse vérifiée" in capsys.readouterr().out
    with pytest.raises(FileExistsError, match="avant le début"):
        wait(directory)


def test_p0_08_external_wait_times_out(file_read_script):
    main, _, _, _, directory = file_read_script
    with pytest.raises(TimeoutError, match="Aucune réponse complète"):
        main.__globals__["_wait_for_file_read"](directory, timeout=0)


def test_p0_08_process_test_requires_explicit_python(transport_script, capsys, monkeypatch):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="PROCESSUS", PYTHON_EXTERNE="")
    start = Mock()
    monkeypatch.setattr("subprocess.Popen", start)
    main()
    start.assert_not_called()
    assert "BLOQUÉ: indiquez le chemin du Python externe" in capsys.readouterr().out


def test_p0_08_thread_returns_before_worker_finishes(transport_script, capsys, monkeypatch, tmp_path):
    main = transport_script["main"]
    main.__globals__["ESSAI"] = "THREAD"
    worker_started = threading.Event()
    release_worker = threading.Event()
    real_thread = threading.Thread
    workers = []

    def wait_in_worker(seconds):
        assert seconds == 5
        worker_started.set()
        if not release_worker.wait(timeout=10):
            raise TimeoutError("Le test n'a pas libéré le fil.")

    def create_worker(*args, **kwargs):
        worker = real_thread(*args, **kwargs)
        workers.append(worker)
        return worker

    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr("time.sleep", wait_in_worker)
    monkeypatch.setattr("threading.Thread", create_worker)
    try:
        main()
        assert worker_started.wait(timeout=2)
        result_path = next(tmp_path.iterdir())
        assert result_path.read_text(encoding="utf-8").startswith("DÉMARRÉ")
        assert "fin du fil non confirmée" in result_path.read_text(encoding="utf-8")
        assert "Démarrage du fil confirmé" in capsys.readouterr().out
    finally:
        release_worker.set()
        for worker in workers:
            worker.join(timeout=3)
    assert not workers[0].is_alive()
    assert result_path.read_text(encoding="utf-8").startswith("TERMINÉ")


def test_p0_08_thread_reports_unconfirmed_start(transport_script, capsys, monkeypatch, tmp_path):
    main = transport_script["main"]
    main.__globals__["ESSAI"] = "THREAD"
    started = Mock()
    started.wait.return_value = False
    worker = Mock()
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr("threading.Event", Mock(return_value=started))
    monkeypatch.setattr("threading.Thread", Mock(return_value=worker))

    main()

    started.wait.assert_called_once_with(timeout=2)
    assert next(tmp_path.iterdir()).read_text(encoding="utf-8").startswith("EN ATTENTE")
    output = capsys.readouterr().out
    assert "démarrage du fil non confirmé" in output
    assert "Démarrage du fil confirmé" not in output


def test_p0_08_process_test_uses_a_separate_process(transport_script, capsys):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="PROCESSUS", PYTHON_EXTERNE=sys.executable)
    main()
    output = capsys.readouterr().out
    parent = int(output.split("Processus Cadwork ou lanceur (PID): ")[1].splitlines()[0])
    child = int(output.split("Processus Python externe (PID): ")[1].splitlines()[0])
    assert parent != child
    assert "Échange interprocessus vérifié sur 127.0.0.1." in output
    assert "démarrage inclus" in output


def test_p0_08_process_test_reports_child_failure(transport_script, monkeypatch, capsys):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="PROCESSUS", PYTHON_EXTERNE=sys.executable)
    listener = Mock()
    listener.getsockname.return_value = ("127.0.0.1", 12345)
    listener.accept.side_effect = TimeoutError("aucune connexion")
    socket_context = Mock()
    socket_context.__enter__ = Mock(return_value=listener)
    socket_context.__exit__ = Mock(return_value=False)
    child = Mock()
    child.poll.return_value = 1
    child.returncode = 1
    child.communicate.return_value = ("", "échec du Python externe")
    monkeypatch.setattr(socket, "socket", Mock(return_value=socket_context))
    monkeypatch.setattr("subprocess.Popen", Mock(return_value=child))
    with pytest.raises(RuntimeError, match="échec du Python externe"):
        main()
    assert "Échange interprocessus vérifié" not in capsys.readouterr().out
    child.kill.assert_not_called()


@pytest.mark.parametrize("delay", [-1, 1, 6, True])
def test_p0_08_process_test_rejects_unexpected_delay(transport_script, monkeypatch, capsys, delay):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="PROCESSUS", PYTHON_EXTERNE=sys.executable, ATTENTE_SECONDES=delay)
    start = Mock()
    monkeypatch.setattr("subprocess.Popen", start)
    main()
    start.assert_not_called()
    assert "BLOQUÉ: ATTENTE_SECONDES doit être 0 ou 5." in capsys.readouterr().out


def test_p0_08_fluidity_probe_waits_five_seconds(transport_script, capsys):
    main = transport_script["main"]
    main.__globals__.update(ESSAI="PROCESSUS", PYTHON_EXTERNE=sys.executable, ATTENTE_SECONDES=5)
    main()
    output = capsys.readouterr().out
    assert "DÉBUT observation" in output
    assert "FIN observation" in output
    duration = float(output.split("Temps total, démarrage inclus (ms): ")[1].splitlines()[0])
    assert duration >= 5000
