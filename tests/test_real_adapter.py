import importlib.util
import pathlib
from types import SimpleNamespace

path = pathlib.Path(__file__).resolve().parents[1] / "cadwork_plugin" / "src" / "real_adapter.py"
spec = importlib.util.spec_from_file_location("real_adapter", path)
real_adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real_adapter)


def test_real_adapter_uses_verified_calls_only():
    calls = []
    cw = SimpleNamespace(point_3d=lambda x, y, z: (x, y, z))
    ec = SimpleNamespace(
        create_rectangular_beam_points=lambda w, h, a, b, c: calls.append(("create", w, h, a, b, c)) or [7],
        get_element_cadwork_guid=lambda i: "guid",
        delete_elements=lambda ids: calls.append(("delete", ids)),
    )
    vc = SimpleNamespace(set_color=lambda ids, c: calls.append(("color", ids, c)))
    adapter = real_adapter.RealCadwork(cw, ec, vc)

    def p(x, y, z):
        return {"x": x, "y": y, "z": z}
    eid = adapter.execute_plan({
        "status": "success",
        "action": "create_rectangular_beam_points",
        "parameters": {"width": 100, "height": 200, "p1": p(0, 0, 0), "p2": p(3000, 0, 0), "p3": p(0, 0, 1), "color_id": 5},
    })
    assert eid == 7
    assert calls[0] == ("create", 100.0, 200.0, (0, 0, 0), (3000, 0, 0), (0, 0, 1))
    assert calls[1] == ("color", [7], 5)
    adapter.delete_elements([7])
    assert calls[2] == ("delete", [7])
