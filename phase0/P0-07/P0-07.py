"""P0-07: read the GUID of a manually recorded ID after save/reopen/file changes."""

ELEMENT_ID = 0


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


@_with_test_log("CADIA PHASE 0 / P0-07 - STABILITÉ DES IDENTIFIANTS")
def main():
    if type(ELEMENT_ID) is not int or ELEMENT_ID <= 0:
        print("BLOQUÉ: remplacez ELEMENT_ID par l'ID de test relevé en P0-04.")
        return

    import element_controller

    print("ID saisi:", ELEMENT_ID)
    selected_ids = element_controller.get_active_identifiable_element_ids()
    print("IDs actifs identifiables:", selected_ids)
    if selected_ids != [ELEMENT_ID]:
        print("BLOQUÉ: sélectionnez uniquement la pièce de test correspondant à l'ID saisi.")
        return
    print("Attention: la lecture peut créer et enregistrer un GUID absent sur la pièce.")
    guid = element_controller.get_element_cadwork_guid(ELEMENT_ID)
    if not isinstance(guid, str) or not guid.strip():
        raise RuntimeError("GUID vide ou invalide; résultat incertain.")
    print("GUID relu:", guid)
    print("Comparez cet ID et ce GUID aux rapports avant/après sauvegarde, réouverture et")
    print("changement de fichier. Ce script ne crée et ne supprime aucun élément, mais peut")
    print("enregistrer un GUID absent sur la pièce.")


if __name__ == "__main__":
    main()
