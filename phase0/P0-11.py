"""P0-11: inspect controller names without invoking their functions."""

import sys


KEYWORDS = ("assembly", "machin", "tenon", "mortise", "drill", "mill", "cut", "joint")
MODE = "CHARGES"
NOMS_ELEMENTS = (
    "convert_bolt_to_standardconnector",
    "convert_circular_beam_to_drilling",
    "convert_drilling_to_circular_beam",
    "create_drilling_points",
    "create_drilling_vectors",
    "cut_beam_end_profile",
    "cut_corner_lap",
    "cut_cross_lap",
    "cut_diagonal_cut",
    "cut_double_shoulder",
    "cut_double_tenon",
    "cut_element_with_plane",
    "cut_element_with_processing_group",
    "cut_elements_with_miter",
    "cut_elements_with_overmeasure",
    "cut_half_lap",
    "cut_heel_shoulder",
    "cut_log_corner_joint",
    "cut_scarf_diagonal",
    "cut_scarf_straight",
    "cut_scarf_with_wedge",
    "cut_shoulder",
    "cut_simple_scarf",
    "cut_t_lap",
    "delete_processes_keep_cutting_bodies",
    "remove_standard_connector_axis",
    "replace_physical_drillings_with_drilling_axes",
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


@_with_test_log("CADIA PHASE 0 / P0-11 - ASSEMBLAGES ET USINAGES")
def main():
    if MODE in ("ENDTYPE", "MACHINE", "CONNECTEUR", "ELEMENTS"):
        module_name = {
            "ENDTYPE": "endtype_controller",
            "MACHINE": "machine_controller",
            "CONNECTEUR": "connector_axis_controller",
            "ELEMENTS": "element_controller",
        }[MODE]
        try:
            if MODE == "ENDTYPE":
                import endtype_controller as controller
            elif MODE == "MACHINE":
                import machine_controller as controller
            elif MODE == "CONNECTEUR":
                import connector_axis_controller as controller
            else:
                import element_controller as controller
        except ImportError as error:
            print("ÉCHEC de l'import du module {}:".format(module_name), error)
            raise
        names = [name for name in dir(controller) if not name.startswith("_")]
        print("Module chargé:", module_name)
        if MODE == "ELEMENTS":
            names = [name for name in NOMS_ELEMENTS if name in names]
            for name in NOMS_ELEMENTS:
                if name not in names:
                    print("  nom absent de l'inventaire:", name)
        for name in names:
            print("  nom non vérifié:", name)
        if MODE == "ELEMENTS":
            print("Nombre de noms candidats présents:", len(names), "/", len(NOMS_ELEMENTS))
        else:
            print("Nombre de noms publics:", len(names))
        print("Aucune fonction Cadwork n'a été appelée par ce script.")
        print("Vérifiez les candidats dans la documentation officielle; ne les testez pas ici.")
        return
    if MODE != "CHARGES":
        raise ValueError("MODE doit être CHARGES, ENDTYPE, MACHINE, CONNECTEUR ou ELEMENTS.")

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
