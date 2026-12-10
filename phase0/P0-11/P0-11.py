"""P0-11: inspect loaded API names only; never invoke assembly or machining functions."""

import sys


KEYWORDS = ("assembly", "machin", "tenon", "mortise", "drill", "mill", "cut", "joint")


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


@_with_test_log("CADIA PHASE 0 / P0-11 - ASSEMBLAGES ET USINAGES")
def main():
    found = False
    for module_name, module in sorted(sys.modules.items()):
        if module is None or "controller" not in module_name.lower():
            continue
        members = [name for name in dir(module) if not name.startswith("_")]
        matches = [
            name for name in members
            if any(keyword in name.lower() for keyword in KEYWORDS)
        ]
        if matches:
            found = True
            print("Module:", module_name)
            for name in matches:
                print("  candidat non vérifié:", name)
    if not found:
        print("Aucun nom candidat visible dans les contrôleurs déjà chargés.")
    print("Aucune fonction n'a été importée ou appelée par ce script.")
    print("Vérifiez les candidats dans la documentation officielle; ne les testez pas ici.")


if __name__ == "__main__":
    main()
