"""P0-12: print a manual checklist; no network, legal conclusion, or API calls."""


ITEMS = (
    "Version exacte de Cadwork 2026 et modules installés",
    "Licence/module requis pour l'API Python CwAPI3D",
    "Droit d'écrire et d'exécuter un script sur le poste de l'utilisateur",
    "Conditions de développement et de distribution d'un plugin commercial",
    "Obligations de licence, attribution, signature ou programme partenaire",
    "Réponse écrite de l'éditeur et coordonnées du contact",
    "Date, nom du document consulté et URL/document fourni par l'éditeur",
)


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


@_with_test_log("CADIA PHASE 0 / P0-12 - LICENCE")
def main():
    print("Aucune conclusion juridique n'est produite par ce script.")
    for index, item in enumerate(ITEMS, 1):
        print("[ ] {}. {}".format(index, item))
    print("Ne transmettez aucun document client; consignez uniquement les réponses éditeur.")


if __name__ == "__main__":
    main()
