"""P0-09: probe a zero dimension and a nonexistent ID with explicit output."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "JE SUIS SUR TestPython.3d VIDE ET J'AI UNE SAUVEGARDE"
NONEXISTENT_ELEMENT_ID = -1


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
        print("BLOQUÉ: vérifiez la sauvegarde et le fichier vide, puis modifiez CONFIRMATION.")
        return

    import cadwork
    import element_controller

    points = (
        cadwork.point_3d(0.0, 0.0, 0.0),
        cadwork.point_3d(1000.0, 0.0, 0.0),
        cadwork.point_3d(0.0, 0.0, 500.0),
    )
    zero_dimension_id = None
    try:
        result = element_controller.create_rectangular_beam_points(
            0.0, 200.0, points[0], points[1], points[2]
        )
        ids = list(result) if isinstance(result, (list, tuple)) else [result]
        if ids:
            zero_dimension_id = ids[0]
        print("Dimension 0: retour {!r}".format(result))
    except Exception as error:
        print("Dimension 0: exception {}: {}".format(type(error).__name__, error))
    finally:
        if zero_dimension_id is not None:
            element_controller.delete_elements([zero_dimension_id])
            print("Élément éventuellement créé supprimé par son ID retourné:", zero_dimension_id)

    try:
        result = element_controller.get_element_cadwork_guid(NONEXISTENT_ELEMENT_ID)
        print("ID inexistant: retour {!r}".format(result))
    except Exception as error:
        print("ID inexistant: exception {}: {}".format(type(error).__name__, error))
    print("Aucun document ouvert: à tester manuellement, sans supposer de fonction de connexion.")


if __name__ == "__main__":
    main()
