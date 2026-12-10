"""P0-03: inspect documented controllers without invoking Cadwork functions."""

import importlib


CONTROLLERS = ("element_controller", "attribute_controller", "geometry_controller")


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
    for name in CONTROLLERS:
        try:
            module = importlib.import_module(name)
        except ImportError as error:
            print("Import impossible pour {}: {}: {}".format(name, type(error).__name__, error))
            continue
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
