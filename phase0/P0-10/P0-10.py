"""P0-10: benchmark 100 test beams and their GUID reads, then delete those exact IDs."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "JE SUIS SUR TestPython.3d VIDE ET J'AI UNE SAUVEGARDE"
BEAM_COUNT = 100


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


@_with_test_log("CADIA PHASE 0 / P0-10 - PERFORMANCE")
def main():
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: vérifiez la sauvegarde et le fichier vide, puis modifiez CONFIRMATION.")
        return

    import cadwork
    import element_controller
    import visualization_controller
    from time import perf_counter

    created_ids = []
    try:
        create_started = perf_counter()
        for index in range(BEAM_COUNT):
            y = float(index * 500)
            points = (
                cadwork.point_3d(0.0, y, 0.0),
                cadwork.point_3d(1000.0, y, 0.0),
                cadwork.point_3d(0.0, y, 500.0),
            )
            result = element_controller.create_rectangular_beam_points(
                100.0, 200.0, points[0], points[1], points[2]
            )
            ids = list(result) if isinstance(result, (list, tuple)) else [result]
            if not ids:
                raise RuntimeError("Aucun ID retourné à l'index {}.".format(index))
            created_ids.extend(ids)
            visualization_controller.set_color(ids, 5)
        create_ms = (perf_counter() - create_started) * 1000.0

        read_started = perf_counter()
        guids = [element_controller.get_element_cadwork_guid(element_id) for element_id in created_ids]
        read_ms = (perf_counter() - read_started) * 1000.0
        print("Créations réalisées:", len(created_ids))
        print("Temps création + couleur (ms):", round(create_ms, 3))
        print("GUID relus:", len(guids))
        print("Temps lecture GUID des éléments créés (ms):", round(read_ms, 3))
        print("Lecture de 1000 éléments distincts: non mesurée, fonction de liste non vérifiée.")
        print("Recherche par marqueur: non mesurée, fonction de marqueur non vérifiée.")
    finally:
        if created_ids:
            element_controller.delete_elements(created_ids)
            print("Éléments de cet essai supprimés:", len(created_ids))


if __name__ == "__main__":
    main()
