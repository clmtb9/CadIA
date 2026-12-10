"""P0-06: create and delete one authorized test beam; inspect undo manually."""

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "COPIE_P0_06_VIDE_ET_SAUVEGARDEE"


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
        print("BLOQUÉ: préparez une copie P0-06 vide et sa sauvegarde avant confirmation.")
        return

    import cadwork
    import element_controller

    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        print("BLOQUÉ: des éléments identifiables sont présents:", existing_ids)
        return
    print("Aucun élément identifiable trouvé; cela ne prouve pas l'absence d'éléments masqués.")
    print("Le fichier et sa sauvegarde doivent avoir été vérifiés manuellement.")
    print("En cas d'erreur: ne relancez pas, ne supprimez rien, transmettez toute la sortie.")
    print("Une pièce peut avoir été créée ou supprimée même si l'appel échoue.")

    points = (
        cadwork.point_3d(0.0, 0.0, 0.0),
        cadwork.point_3d(1500.0, 0.0, 0.0),
        cadwork.point_3d(0.0, 0.0, 500.0),
    )
    print("Création demandée pour la pièce de test.")
    beam_id = element_controller.create_rectangular_beam_points(
        100.0, 200.0, points[0], points[1], points[2]
    )
    print("Résultat brut de la création:", repr(beam_id))
    if type(beam_id) is not int or beam_id <= 0:
        raise RuntimeError("ID inattendu; résultat incertain, arrêt sans suppression.")
    current_ids = element_controller.get_all_identifiable_element_ids()
    if set(current_ids) != {beam_id}:
        raise RuntimeError(
            "Éléments identifiables inattendus: {!r}; arrêt sans suppression.".format(current_ids)
        )

    print("Suppression demandée pour l'ID créé:", beam_id)
    element_controller.delete_elements([beam_id])
    print("L'appel de suppression est terminé; vérifiez visuellement la pièce.")
    print("Dans Cadwork, faites Ctrl+Z une fois et notez si la pièce réapparaît.")
    print("Notez aussi si une seconde annulation rétablit l'état antérieur à la création.")


if __name__ == "__main__":
    main()
