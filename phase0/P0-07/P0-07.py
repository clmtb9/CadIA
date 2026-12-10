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
    if not isinstance(ELEMENT_ID, int) or ELEMENT_ID <= 0:
        print("BLOQUÉ: remplacez ELEMENT_ID par l'ID de test relevé en P0-04.")
        return

    import element_controller

    print("ID saisi:", ELEMENT_ID)
    guid = element_controller.get_element_cadwork_guid(ELEMENT_ID)
    print("GUID relu:", guid)
    print("Comparez cet ID et ce GUID aux rapports avant/après sauvegarde, réouverture et")
    print("changement de fichier. Ce script ne crée et ne supprime aucun élément.")


if __name__ == "__main__":
    main()
