"""P1-01: prepared Cadwork comparison; disabled until separately authorized."""

import math


CONFIRMATION = ""
REQUIRED_CONFIRMATION = "P1_FICHIER_DEDIE_SAUVEGARDE_EXECUTION_AUTORISEE"
TOLERANCE_MM = 0.01


def main():
    print("P1-01: comparaison Cadwork réelle, script préparé mais désactivé par défaut.")
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: accord distinct requis avant installation ou exécution.")
        return

    import cadwork
    import element_controller
    import geometry_controller

    print("Vérifiez vous-même le document actif, sa sauvegarde et Cadwork 2025 build 533.")
    print("Ce script ne peut pas vérifier l'identité du document actif.")
    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        raise RuntimeError("Éléments identifiables présents : arrêt avant création.")
    print("Aucun élément identifiable ; cela ne prouve pas l'absence d'éléments masqués.")
    print("Création demandée : 200 x 400 x 3000 mm, axe +Y, sans couleur ni matériau demandés.")
    print("Après tout résultat incertain, ne relancez pas et ne supprimez rien.")

    points = (
        cadwork.point_3d(0.0, 0.0, 0.0),
        cadwork.point_3d(0.0, 3000.0, 0.0),
        cadwork.point_3d(0.0, 0.0, 100.0),
    )
    try:
        element_id = element_controller.create_rectangular_beam_points(
            200.0, 400.0, *points
        )
        print("ID brut retourné :", repr(element_id))
        if type(element_id) is not int:
            raise RuntimeError("ID non entier : résultat incertain.")
        after_ids = element_controller.get_all_identifiable_element_ids()
        print("IDs identifiables après création :", repr(after_ids))
        if len(after_ids) != 1 or after_ids[0] != element_id:
            raise RuntimeError("ID non confirmé parmi les éléments identifiables.")

        width = geometry_controller.get_width(element_id)
        height = geometry_controller.get_height(element_id)
        length = geometry_controller.get_length(element_id)
        p1 = geometry_controller.get_p1(element_id)
        xl = geometry_controller.get_xl(element_id)
        measurements = (
            ("largeur", width, 200.0),
            ("hauteur", height, 400.0),
            ("longueur", length, 3000.0),
            ("P1.x", p1.x, 0.0),
            ("P1.y", p1.y, 0.0),
            ("P1.z", p1.z, 0.0),
        )
        for label, value, expected in measurements:
            print("{} : {!r} mm ; attendu : {!r} mm".format(label, value, expected))
        print("Axe XL brut :", repr((xl.x, xl.y, xl.z)), "; sens attendu : +Y.")
        for label, value, expected in measurements:
            if not math.isfinite(value) or not (
                expected - TOLERANCE_MM <= value <= expected + TOLERANCE_MM
            ):
                raise ValueError("Écart ou valeur non finie pour {} : arrêt.".format(label))
        print("Dimensions et P1 dans la tolérance de projet de 0,01 mm.")
        print("L'axe et l'orientation restent à examiner ; la fidélité n'est pas démontrée.")
    finally:
        print("Une création peut avoir eu lieu. Ne relancez pas et ne supprimez rien.")
        print("Conservez la sortie complète localement et faites vérifier le résultat.")


if __name__ == "__main__":
    main()
