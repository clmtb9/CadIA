"""P0-04: create three explicitly authorized test beams along X, Y, and Z."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "JE SUIS SUR TestPython.3d VIDE ET J'AI UNE SAUVEGARDE"
TEST_COLOR_ID = 5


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
        print("BLOQUÉ: vérifiez la sauvegarde et le fichier vide, puis modifiez CONFIRMATION.")
        return

    import cadwork
    import element_controller
    import visualization_controller

    cases = (
        ("X", (0.0, 0.0, 0.0), (3000.0, 0.0, 0.0), (0.0, 0.0, 1000.0)),
        ("Y", (0.0, 1000.0, 0.0), (0.0, 4000.0, 0.0), (0.0, 1000.0, 1000.0)),
        ("Z", (1000.0, 0.0, 0.0), (1000.0, 0.0, 3000.0), (2000.0, 0.0, 0.0)),
    )
    created_ids = []
    try:
        for axis, start, end, orientation in cases:
            points = [cadwork.point_3d(*coordinates) for coordinates in (start, end, orientation)]
            result = element_controller.create_rectangular_beam_points(
                200.0, 400.0, points[0], points[1], points[2]
            )
            ids = list(result) if isinstance(result, (list, tuple)) else [result]
            if not ids:
                raise RuntimeError("Cadwork n'a retourné aucun ID pour l'axe {}.".format(axis))
            created_ids.extend(ids)
            visualization_controller.set_color(ids, TEST_COLOR_ID)
            print("Axe {}: IDs {}, section demandée 200 x 400 mm".format(axis, ids))
    except Exception as error:
        print("Échec explicite: {}: {}".format(type(error).__name__, error))
        if created_ids:
            element_controller.delete_elements(created_ids)
            print("Éléments partiels supprimés par leurs IDs de cette exécution:", created_ids)
        raise
    print("Inspectez les trois pièces, leurs arêtes et leurs dimensions, puis notez les IDs.")
    print("Les pièces restent dans le fichier de test pour P0-03/P0-05/P0-07; ne les gardez pas")
    print("dans un projet réel. La couleur 5 est temporaire, pas un marqueur persistant CADIA_TEST.")


if __name__ == "__main__":
    main()
