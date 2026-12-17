import importlib.util
import pathlib
from types import SimpleNamespace

path = pathlib.Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src" / "real_adapter.py"
spec = importlib.util.spec_from_file_location("real_adapter", path)
assert spec is not None and spec.loader is not None
real_adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real_adapter)


def test_real_adapter_uses_verified_calls_only():
    calls = []
    cw = SimpleNamespace(point_3d=lambda x, y, z: (x, y, z))
    ec = SimpleNamespace(
        create_rectangular_beam_points=lambda w, h, a, b, c: calls.append(("create", w, h, a, b, c)) or [7],
        get_element_cadwork_guid=lambda i: "guid",
        delete_elements=lambda ids: calls.append(("delete", ids)),
        get_all_identifiable_element_ids=lambda: [7],
        get_active_identifiable_element_ids=lambda: [7],
    )
    vc = SimpleNamespace(
        set_color=lambda ids, c: calls.append(("color", ids, c)),
        refresh=lambda: calls.append(("refresh",)),
    )
    ac = SimpleNamespace(
        get_user_attribute=lambda eid, num: "cadia:p:o" if (eid, num) == (7, 2) else "",
        set_user_attribute=lambda ids, num, val: calls.append(("attr", ids, num, val)),
    )
    gc = SimpleNamespace(
        get_width=lambda eid: 100.0,
        get_height=lambda eid: 200.0,
        get_length=lambda eid: 3000.0,
        get_p1=lambda eid: SimpleNamespace(x=0.0, y=0.0, z=0.0),
        get_xl=lambda eid: SimpleNamespace(x=1.0, y=0.0, z=0.0),
        get_yl=lambda eid: SimpleNamespace(x=0.0, y=1.0, z=0.0),
        get_zl=lambda eid: SimpleNamespace(x=0.0, y=0.0, z=1.0),
    )
    uc = SimpleNamespace(
        get_3d_file_name=lambda: "TestPython.3d",
        get_3d_file_path=lambda: r"D:\Data\TestPython.3d",
        api_autostart=lambda name, opt: calls.append(("autostart", name, opt)) or 0,
    )
    adapter = real_adapter.RealCadwork(cw, ec, vc, ac, gc, uc)

    def p(x, y, z):
        return {"x": x, "y": y, "z": z}

    eid = adapter.execute_plan({
        "status": "success",
        "action": "create_rectangular_beam_points",
        "parameters": {
            "width": 100,
            "height": 200,
            "p1": p(0, 0, 0),
            "p2": p(3000, 0, 0),
            "p3": p(0, 0, 1),
            "color_id": 5,
        },
    })
    assert eid == 7
    assert calls[0] == ("create", 100.0, 200.0, (0, 0, 0), (3000, 0, 0), (0, 0, 1))
    assert calls[1] == ("color", [7], 5)
    assert adapter.get_all_identifiable_element_ids() == [7]
    assert adapter.get_active_identifiable_element_ids() == [7]
    adapter.set_user_attribute([7], 2, "cadia:p:o")
    assert calls[2] == ("attr", [7], 2, "cadia:p:o")
    assert adapter.get_user_attribute(7, 2) == "cadia:p:o"
    assert (adapter.get_width(7), adapter.get_height(7), adapter.get_length(7)) == (
        100.0,
        200.0,
        3000.0,
    )
    assert adapter.get_p1(7).x == 0.0
    assert adapter.get_xl(7).x == 1.0
    adapter.delete_elements([7])
    assert calls[3] == ("delete", [7])
    adapter.refresh()
    assert calls[4] == ("refresh",)
    assert adapter.get_3d_file_name() == "TestPython.3d"
    assert adapter.get_3d_file_path().endswith("TestPython.3d")
    assert adapter.check_autostart("CADIA_LAUNCHER") == 0
    assert calls[5] == ("autostart", "CADIA_LAUNCHER", -1)
