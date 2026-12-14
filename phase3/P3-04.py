"""P3-04: verify one P3-03 piece after manual save/reopen, read-only."""

import math
from pathlib import Path


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P3_PERSISTENCE_TESTPYTHON_REOPEN_AUTHORISED"
ELEMENT_ID = 414782845
EXPECTED_GUID = "{2EE2714F-2DDA-403E-84EA-4D504F6262C5}"
REPORT_PATH = Path(r"D:\Data\VS CODE\CadIA\phase3\transport\P3-04.response.json")
TOLERANCE_MM = 0.01


def main():
    print("P3-04: persistance lecture seule apres sauvegarde/reouverture.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUE: accord distinct requis avant relecture.")
        return

    import cadwork
    import element_controller
    import geometry_controller

    identifiable = element_controller.get_all_identifiable_element_ids()
    if ELEMENT_ID not in identifiable:
        print("BLOQUE: ID P3-03 non retrouve:", ELEMENT_ID)
        return

    guid = element_controller.get_element_cadwork_guid(ELEMENT_ID)
    width = geometry_controller.get_width(ELEMENT_ID)
    height = geometry_controller.get_height(ELEMENT_ID)
    length = geometry_controller.get_length(ELEMENT_ID)
    p1 = geometry_controller.get_p1(ELEMENT_ID)
    xl = geometry_controller.get_xl(ELEMENT_ID)

    result = {
        "status": "ok",
        "execution_mode": "READ_ONLY",
        "element_id": ELEMENT_ID,
        "guid": guid,
        "identifiable_ids": list(identifiable),
        "width": width,
        "height": height,
        "length": length,
        "p1": [p1.x, p1.y, p1.z],
        "xl": [xl.x, xl.y, xl.z],
        "guid_matches_p3": guid == EXPECTED_GUID,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(__import__("json").dumps(result, ensure_ascii=False), encoding="utf-8")

    print("ID:", ELEMENT_ID)
    print("GUID:", repr(guid))
    print("Largeur:", repr(width))
    print("Hauteur:", repr(height))
    print("Longueur:", repr(length))
    print("P1:", repr((p1.x, p1.y, p1.z)))
    print("XL:", repr((xl.x, xl.y, xl.z)))
    print("GUID P3-01/P3-03 attendu:", repr(EXPECTED_GUID))

    if guid != EXPECTED_GUID:
        print("ECART: GUID different; aucune conclusion de persistance.")
    if not all(
        math.isfinite(value)
        for value in (width, height, length, p1.x, p1.y, p1.z, xl.x, xl.y, xl.z)
    ):
        print("ECART: valeur non finie; aucune conclusion.")
    elif (
        abs(width - 200.0) <= TOLERANCE_MM
        and abs(height - 400.0) <= TOLERANCE_MM
        and abs(length - 3000.0) <= TOLERANCE_MM
        and all(abs(value) <= TOLERANCE_MM for value in (p1.x, p1.y, p1.z))
    ):
        print("Dimensions/P1 dans la tolerance de projet de 0,01 mm.")
    else:
        print("ECART: dimensions/P1 hors tolerance de projet.")

    print("Aucune modification, suppression ou sauvegarde automatique.")


if __name__ == "__main__":
    main()
