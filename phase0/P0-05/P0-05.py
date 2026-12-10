"""P0-05: write or search a test marker in user attribute 2."""


ACTION = "RECHERCHER"
CONFIRMATION = ""
ATTRIBUT = 2
MARQUEUR = "cadia:p0-05:essai"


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


@_with_test_log("CADIA PHASE 0 / P0-05 - MARQUEUR")
def main():
    if ACTION not in ("ECRIRE", "RECHERCHER"):
        raise ValueError("ACTION doit être ECRIRE ou RECHERCHER.")
    if ACTION == "ECRIRE" and CONFIRMATION != "COPIE_TEST_SAUVEGARDEE":
        print("BLOQUÉ: sauvegardez une copie du fichier de test et confirmez dans le script.")
        return

    import attribute_controller
    import element_controller

    if ACTION == "ECRIRE":
        ids = element_controller.get_active_identifiable_element_ids()
        if len(ids) != 1:
            print("BLOQUÉ: sélectionnez exactement une pièce de test; nombre:", len(ids))
            return
        element_id = ids[0]
        current = attribute_controller.get_user_attribute(element_id, ATTRIBUT)
        if current != "":
            print("BLOQUÉ: l'attribut 2 contient déjà une valeur; rien n'a été écrit.")
            return
        print("Écriture du marqueur sur l'ID sélectionné:", element_id)
        attribute_controller.set_user_attribute([element_id], ATTRIBUT, MARQUEUR)
        actual = attribute_controller.get_user_attribute(element_id, ATTRIBUT)
        if actual != MARQUEUR:
            raise RuntimeError("Écriture non confirmée par relecture; vérifier la pièce dans Cadwork.")
        print("Marqueur relu immédiatement:", actual)
        print("Sauvegardez le fichier de test, fermez-le et rouvrez-le avant la recherche.")
        return

    ids = element_controller.get_all_identifiable_element_ids()
    matches = [
        element_id for element_id in ids
        if attribute_controller.get_user_attribute(element_id, ATTRIBUT) == MARQUEUR
    ]
    print("Éléments examinés:", len(ids))
    print("IDs correspondant exactement au marqueur:", matches)
    print("Les éléments masqués définitivement ne sont pas inclus selon la documentation courante.")
    print("Une recherche sans résultat ne prouve pas l'absence du marqueur dans ces éléments.")


if __name__ == "__main__":
    main()
