"""P0-05: inspect available marker-related names without calling unknown functions."""

import sys


KEYWORDS = ("attribute", "user", "marker", "tag", "name", "search", "find", "element")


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
    found = False
    for module_name, module in sorted(sys.modules.items()):
        if module is None or "controller" not in module_name.lower():
            continue
        candidates = [
            member
            for member in dir(module)
            if not member.startswith("_")
            and any(keyword in member.lower() for keyword in KEYWORDS)
        ]
        if candidates:
            found = True
            print("Module:", module_name)
            for member in candidates:
                print("  candidat non vérifié:", member)
    if not found:
        print("Aucun candidat visible dans les contrôleurs déjà chargés.")
    print("Aucune méthode candidate n'a été appelée.")
    print("Documentez la méthode, sa signature et sa source avant un essai de persistance.")
    print("Vérifiez ensuite le marqueur cadia:<plan>:<op> après sauvegarde et réouverture.")


if __name__ == "__main__":
    main()
