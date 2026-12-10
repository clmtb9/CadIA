"""P0-06: create then delete only this run's test beam; inspect undo manually."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "JE SUIS SUR TestPython.3d VIDE ET J'AI UNE SAUVEGARDE"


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


@_with_test_log("CADIA PHASE 0 / P0-06 - SUPPRESSION ET UNDO")
def main():
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        print("BLOQUÉ: vérifiez la sauvegarde et le fichier vide, puis modifiez CONFIRMATION.")
        return

    import cadwork
    import element_controller
    import visualization_controller

    beam_id = None
    try:
        points = (
            cadwork.point_3d(0.0, 0.0, 0.0),
            cadwork.point_3d(1500.0, 0.0, 0.0),
            cadwork.point_3d(0.0, 0.0, 500.0),
        )
        result = element_controller.create_rectangular_beam_points(
            100.0, 200.0, points[0], points[1], points[2]
        )
        ids = list(result) if isinstance(result, (list, tuple)) else [result]
        if len(ids) != 1:
            raise RuntimeError("Un seul ID attendu, résultat reçu: {!r}".format(result))
        beam_id = ids[0]
        visualization_controller.set_color([beam_id], 5)
        guid = element_controller.get_element_cadwork_guid(beam_id)
        print("ID créé pour cet essai:", beam_id)
        print("GUID avant suppression:", guid)
        element_controller.delete_elements([beam_id])
        print("Suppression API terminée pour l'ID créé ci-dessus.")
    except Exception as error:
        print("Échec explicite: {}: {}".format(type(error).__name__, error))
        if beam_id is not None:
            element_controller.delete_elements([beam_id])
            print("Nettoyage limité à l'ID créé par cet essai:", beam_id)
        raise
    print("Maintenant, dans Cadwork, faites Ctrl+Z une fois et notez si la pièce réapparaît.")
    print("Notez aussi si une seconde annulation rétablit l'état antérieur à la création.")


if __name__ == "__main__":
    main()
