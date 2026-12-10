"""P0-03: list already-loaded controller methods without invoking Cadwork functions."""

import sys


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


@_with_test_log("CADIA PHASE 0 / P0-03 - INSPECTION SANS APPEL")
def main():
    modules = []
    for name, module in sorted(sys.modules.items()):
        if module is not None and "controller" in name.lower():
            modules.append((name, module))
    if not modules:
        print("Aucun module controller déjà chargé.")
    for name, module in modules:
        print("Module:", name)
        public_names = [member for member in dir(module) if not member.startswith("_")]
        for member in public_names:
            print("  ", member)
    print("Aucune fonction Cadwork n'a été appelée.")
    print(
        "Dans Cadwork, sélectionnez manuellement une pièce de test puis relevez dans "
        "l'interface ses IDs, dimensions, axes, matériau, attributs, unité et repère."
    )


if __name__ == "__main__":
    main()
