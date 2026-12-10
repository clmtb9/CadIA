"""P0-03: inspect controllers and read one selected test element."""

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


@_with_test_log("CADIA PHASE 0 / P0-03 - LECTURE SEULE")
def main():
    modules = {}
    for name in CONTROLLERS:
        try:
            module = importlib.import_module(name)
        except ImportError as error:
            print("Import impossible pour {}: {}: {}".format(name, type(error).__name__, error))
            continue
        modules[name] = module
        print("Module:", name)
        public_names = [member for member in dir(module) if not member.startswith("_")]
        for member in public_names:
            print("  ", member)
    if "element_controller" not in modules or "attribute_controller" not in modules:
        print("BLOQUÉ: les contrôleurs de sélection et d'attributs sont requis.")
        return

    ids = modules["element_controller"].get_active_identifiable_element_ids()
    print("Nombre d'éléments actifs identifiables:", len(ids))
    if len(ids) != 1:
        print("BLOQUÉ: sélectionnez exactement une pièce de test, puis relancez.")
        return

    element_id = ids[0]
    print("ID de la pièce sélectionnée:", element_id)
    attributes = modules["attribute_controller"]
    print("Nom:", repr(attributes.get_name(element_id)))
    print("Matériau:", repr(attributes.get_element_material_name(element_id)))
    value = attributes.get_user_attribute(element_id, 1)
    print("Attribut utilisateur 1:", repr(value))
    print("Une valeur vide peut aussi signaler un ID invalide ou un attribut non défini.")
    if "geometry_controller" not in modules:
        print("BLOQUÉ: contrôleur de géométrie requis pour lire les dimensions.")
        return
    geometry = modules["geometry_controller"]
    print("Largeur API (mm selon documentation):", geometry.get_width(element_id))
    print("Hauteur API (mm selon documentation):", geometry.get_height(element_id))
    print("Longueur API (mm selon documentation):", geometry.get_length(element_id))
    print("Une dimension nulle peut également signaler un ID invalide.")
    try:
        importlib.import_module("cadwork")
    except ImportError as error:
        print("BLOQUÉ: import cadwork impossible: {}: {}".format(type(error).__name__, error))
        return
    for label, read_point in (
        ("Origine P1 (mm selon documentation)", geometry.get_p1),
        ("Axe local longueur XL", geometry.get_xl),
        ("Axe local largeur YL", geometry.get_yl),
        ("Axe local hauteur ZL", geometry.get_zl),
    ):
        try:
            point = read_point(element_id)
        except TypeError as error:
            print("ÉCHEC lecture {}: {}: {}".format(label, type(error).__name__, error))
            raise
        print("{}: ({}, {}, {})".format(label, point.x, point.y, point.z))
    print("Un vecteur nul peut signaler un ID invalide; conventions à confirmer.")
    print("Lecture seule: aucun élément ni attribut n'a été modifié par ce script.")


if __name__ == "__main__":
    main()
