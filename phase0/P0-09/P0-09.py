"""P0-09: probe a zero dimension and a nonexistent ID with explicit output."""

CAS = "AUCUN"
CONFIRMATION = ""
REQUIRED_CONFIRMATION = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
NONEXISTENT_ELEMENT_ID = 2147483647


def _with_test_log(title):
    def decorate(function):
        def run():
            print()
            print("=" * 72)
            print()
            print(">>> {}".format(title))
            print("=" * 72)
            try:
                return function()
            finally:
                print()
                print("=" * 72)
                print()
                print("<<< FIN {}".format(title))
                print("=" * 72)

        return run

    return decorate


@_with_test_log("CADIA PHASE 0 / P0-09 - CAS D'ERREUR")
def main():
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: fichier de test vide et sauvegarde séparée non confirmés.")
        return
    if CAS not in ("DIMENSION_ZERO", "ID_INEXISTANT"):
        print("BLOQUÉ: choisissez un seul cas DIMENSION_ZERO ou ID_INEXISTANT.")
        return

    import element_controller

    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        raise ValueError("Des éléments identifiables existent; essai refusé.")
    print("Aucun élément identifiable trouvé; vérifiez aussi les éléments masqués dans Cadwork.")
    print("En cas d'erreur, copiez toute la console et ne relancez pas.", flush=True)

    if CAS == "DIMENSION_ZERO":
        import cadwork

        print("Une pièce pourrait être créée malgré l'erreur; aucune suppression automatique.", flush=True)
        points = (
            cadwork.point_3d(0.0, 0.0, 0.0),
            cadwork.point_3d(1000.0, 0.0, 0.0),
            cadwork.point_3d(0.0, 0.0, 500.0),
        )
        result = element_controller.create_rectangular_beam_points(
            0.0, 200.0, points[0], points[1], points[2]
        )
        print("Dimension 0: retour {!r}".format(result))
        remaining_ids = element_controller.get_all_identifiable_element_ids()
        print("Éléments identifiables après l'appel :", remaining_ids)
        if remaining_ids:
            if type(result) is not int or result <= 0 or remaining_ids != [result]:
                raise RuntimeError("Résultat et éléments créés incohérents; ne rien supprimer ni relancer.")
            import attribute_controller

            if attribute_controller.get_user_attribute(result, 2) != "":
                raise RuntimeError("Attribut 2 non vide; ne rien écraser ni supprimer.")
            marker = "cadia:CADIA_TEST:P0-09_ZERO"
            attribute_controller.set_user_attribute([result], 2, marker)
            if attribute_controller.get_user_attribute(result, 2) != marker:
                raise RuntimeError("Marqueur non confirmé; ne rien supprimer ni relancer.")
            print("Marqueur relu :", marker)
        print("Vérifiez aussi visuellement le fichier. Aucune suppression n'a été effectuée.")
    else:
        import geometry_controller

        print("Lecture de la largeur pour l'ID supposé inexistant :", NONEXISTENT_ELEMENT_ID, flush=True)
        result = geometry_controller.get_width(NONEXISTENT_ELEMENT_ID)
        print("ID inexistant: retour {!r}".format(result))


if __name__ == "__main__":
    main()
