"""P0-03: list already-loaded controller methods without invoking Cadwork functions."""

import sys


def main():
    print("CADIA PHASE 0 / P0-03 - INSPECTION SANS APPEL")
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
