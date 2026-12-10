"""P0-05: inspect available marker-related names without calling unknown functions."""

import sys


KEYWORDS = ("attribute", "user", "marker", "tag", "name", "search", "find", "element")


def main():
    print("CADIA PHASE 0 / P0-05 - RECHERCHE DE MARQUEUR, INSPECTION SEULE")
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
