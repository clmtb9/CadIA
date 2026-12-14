"""P3-01: premier essai réel contrôlé Link/Plugin sans suppression.

Ce script reste désactivé tant que CONFIRMATION n'a pas été remplacée
dans la copie installée. Il ne sauvegarde pas, ne marque pas et ne supprime pas.
"""

import math


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P3_TESTPYTHON_DEDIE_SAUVEGARDE_EXECUTION_AUTORISEE"
TOLERANCE_MM = 0.01


def main():
    print("P3-01: premier essai réel Cadwork 2025, création/relecture unique.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: accord distinct requis avant création dans Cadwork.")
        return

    import cadwork
    import element_controller
    import geometry_controller

    print("Confirmez vous-même que TestPython.3d est ouvert et que sa sauvegarde est séparée.")
    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        print("BLOQUÉ: éléments identifiables présents:", existing_ids)
        print("Le script ne crée rien et ne supprime rien.")
        return

    print("Aucun élément identifiable trouvé; cela ne prouve pas les éléments masqués.")
    print("Création demandée: 200 x 400 x 3000 mm, P1=(0,0,0), P2=(0,3000,0), P3=(0,0,100).")

    try:
        element_id = element_controller.create_rectangular_beam_points(
            200.0,
            400.0,
            cadwork.point_3d(0.0, 0.0, 0.0),
            cadwork.point_3d(0.0, 3000.0, 0.0),
            cadwork.point_3d(0.0, 0.0, 100.0),
        )
        print("ID brut retourné:", repr(element_id))
        if type(element_id) is not int:
            raise RuntimeError("ID non entier: résultat incertain.")

        identifiable = element_controller.get_all_identifiable_element_ids()
        print("IDs identifiables après création:", repr(identifiable))
        if identifiable != [element_id]:
            raise RuntimeError("ID non retrouvé comme unique élément identifiable.")

        width = geometry_controller.get_width(element_id)
        height = geometry_controller.get_height(element_id)
        length = geometry_controller.get_length(element_id)
        p1 = geometry_controller.get_p1(element_id)
        xl = geometry_controller.get_xl(element_id)
        guid = element_controller.get_element_cadwork_guid(element_id)

        measurements = (
            ("largeur", width, 200.0),
            ("hauteur", height, 400.0),
            ("longueur", length, 3000.0),
            ("P1.x", p1.x, 0.0),
            ("P1.y", p1.y, 0.0),
            ("P1.z", p1.z, 0.0),
        )
        for label, value, expected in measurements:
            print("{}: {!r} mm; attendu: {!r} mm".format(label, value, expected))
        print("XL brut:", repr((xl.x, xl.y, xl.z)), "; sens attendu: +Y.")
        print("GUID brut:", repr(guid))

        for label, value, expected in measurements:
            if not math.isfinite(value):
                raise RuntimeError("Valeur non finie pour {}.".format(label))
            if abs(value - expected) > TOLERANCE_MM:
                raise RuntimeError("Écart supérieur à 0,01 mm pour {}.".format(label))
        print("Dimensions et P1 conformes à la tolérance de projet de 0,01 mm.")
    finally:
        print("Aucune suppression ni sauvegarde automatique n'a été demandée.")
        print("En cas d'incertitude, ne relancez pas; conservez toute la sortie.")


if __name__ == "__main__":
    main()
