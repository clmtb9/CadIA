"""P3-03: one read-create-read operation through the file transport."""

import json
from pathlib import Path


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P3_CREATE_ONE_TESTPYTHON_AUTHORISED"
REQUEST_PATH = Path(r"D:\Data\VS CODE\CadIA\phase3\transport\P3-03.request.json")
RESPONSE_PATH = Path(r"D:\Data\VS CODE\CadIA\phase3\transport\P3-03.response.json")


def main():
    print("P3-03: creation/relecture unique via transport fichier.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUE: accord distinct requis avant creation.")
        return
    if not REQUEST_PATH.exists():
        print("BLOQUE: demande P3-03 absente.")
        return

    try:
        request = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("ERREUR: demande JSON invalide:", repr(str(exc)))
        return

    if not isinstance(request, dict) or request.get("action") != "create_one_beam":
        print("BLOQUE: action P3-03 non autorisee.")
        return
    if request.get("width") != 200 or request.get("height") != 400:
        print("BLOQUE: section hors cas P3-03 autorise.")
        return

    import cadwork
    import element_controller
    import geometry_controller

    identifiable_before = element_controller.get_all_identifiable_element_ids()
    if identifiable_before:
        print("BLOQUE: elements identifiables deja presents:", identifiable_before)
        return

    element_id = element_controller.create_rectangular_beam_points(
        200.0,
        400.0,
        cadwork.point_3d(0.0, 0.0, 0.0),
        cadwork.point_3d(0.0, 3000.0, 0.0),
        cadwork.point_3d(0.0, 0.0, 100.0),
    )
    identifiable_after = element_controller.get_all_identifiable_element_ids()

    response = {
        "status": "ok",
        "execution_mode": "SIMULATION",
        "element_id": element_id,
        "identifiable_ids": list(identifiable_after),
        "width": geometry_controller.get_width(element_id),
        "height": geometry_controller.get_height(element_id),
        "length": geometry_controller.get_length(element_id),
        "p1": (
            geometry_controller.get_p1(element_id).x,
            geometry_controller.get_p1(element_id).y,
            geometry_controller.get_p1(element_id).z,
        ),
    }
    RESPONSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESPONSE_PATH.write_text(json.dumps(response, ensure_ascii=False), encoding="utf-8")
    print("REPONSE ECRITE:", RESPONSE_PATH)
    print(json.dumps(response, ensure_ascii=False))


if __name__ == "__main__":
    main()
