"""P0-04: create three explicitly authorized test beams along X, Y, and Z."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "COPIE_P0_04_VIDE_ET_SAUVEGARDEE"
ESSAI = "REFERENCE"
TEST_MARKER = "CADIA_TEST"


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


@_with_test_log("CADIA PHASE 0 / P0-04 - CRÉATION ET ORIENTATION")
def main():
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: préparez une copie P0-04 vide et sa sauvegarde avant confirmation.")
        return
    if ESSAI not in ("REFERENCE", "ORIENTATION"):
        print("BLOQUÉ: ESSAI doit être REFERENCE ou ORIENTATION.")
        return

    import attribute_controller
    import cadwork
    import element_controller

    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        print("BLOQUÉ: des éléments identifiables sont présents:", existing_ids)
        return
    print("Aucun élément identifiable trouvé; cela ne prouve pas l'absence d'éléments masqués.")
    print("Le fichier et sa sauvegarde doivent avoir été vérifiés manuellement.")
    print("En cas d'erreur: ne relancez pas, ne supprimez rien, transmettez toute la sortie.")
    print("Une pièce peut avoir été créée même sans ID retourné ou sans marqueur.")

    orientations = {
        "REFERENCE": ((0.0, 0.0, 1000.0), (0.0, 1000.0, 1000.0), (2000.0, 0.0, 0.0)),
        "ORIENTATION": ((0.0, 1000.0, 0.0), (1000.0, 1000.0, 0.0), (1000.0, 1000.0, 0.0)),
    }
    x_orientation, y_orientation, z_orientation = orientations[ESSAI]
    cases = (
        ("X", (0.0, 0.0, 0.0), (3000.0, 0.0, 0.0), x_orientation),
        ("Y", (0.0, 1000.0, 0.0), (0.0, 4000.0, 0.0), y_orientation),
        ("Z", (1000.0, 0.0, 0.0), (1000.0, 0.0, 3000.0), z_orientation),
    )
    print("Essai demandé:", ESSAI)
    created_ids = []
    for axis, start, end, orientation in cases:
        points = [cadwork.point_3d(*coordinates) for coordinates in (start, end, orientation)]
        print("Création demandée pour l'axe {}: départ {}, arrivée {}, orientation {}.".format(
            axis, start, end, orientation
        ))
        element_id = element_controller.create_rectangular_beam_points(
            200.0, 400.0, points[0], points[1], points[2]
        )
        print("Résultat brut pour l'axe {}: {!r}".format(axis, element_id))
        if type(element_id) is not int or element_id in created_ids:
            raise RuntimeError("ID inattendu ou répété; résultat incertain, arrêt sans suppression.")
        if element_id not in element_controller.get_all_identifiable_element_ids():
            raise RuntimeError("ID non retrouvé; résultat incertain, arrêt sans suppression.")
        created_ids.append(element_id)
        if attribute_controller.get_user_attribute(element_id, 2) != "":
            raise RuntimeError("Attribut 2 non vide; arrêt sans écrasement ni suppression.")
        attribute_controller.set_user_attribute([element_id], 2, TEST_MARKER)
        if attribute_controller.get_user_attribute(element_id, 2) != TEST_MARKER:
            raise RuntimeError("Marquage non confirmé; arrêt sans suppression.")
        print("Axe {}: ID {}, marqueur relu: {}".format(axis, element_id, TEST_MARKER))
    print("Inspectez les trois pièces, leurs arêtes et leurs dimensions, puis notez les IDs.")
    print("Les pièces restent dans la copie de test; ne les gardez pas dans un projet réel.")


if __name__ == "__main__":
    main()
