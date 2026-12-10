# Script final de test Phase 0 : Création -> Couleur/Tag -> Read -> Suppression d'une poutre
import traceback


def _log_info(msg: str) -> None:
    try:
        import utility_controller as uc
        uc.print_to_console(f"[INFO] {msg}")
    except Exception:
        print(f"[INFO] {msg}")


def _log_success(msg: str) -> None:
    try:
        import utility_controller as uc
        uc.print_to_console(f"[SUCCÈS] {msg}")
    except Exception:
        print(f"[SUCCÈS] {msg}")


def _log_warn(msg: str) -> None:
    try:
        import utility_controller as uc
        uc.print_message(f"[ATTENTION] {msg}", 1, 1)
    except Exception:
        print(f"[ATTENTION] {msg}")


def _log_error(msg: str) -> None:
    try:
        import utility_controller as uc
        uc.print_error(f"[ERREUR] {msg}")
    except Exception:
        print(f"[ERREUR] {msg}")


def main():
    _log_info("==================================================")
    _log_info("=== [CADIA PHASE 0] TEST CYCLE DE VIE D'UNE POUTRE ===")
    _log_info("==================================================")

    try:
        import cadwork
        import element_controller as ec
        import visualization_controller as vc

        _log_info("1. Instanciation des points de départ, de fin et de direction...")
        if hasattr(cadwork, "point_3d"):
            p1 = cadwork.point_3d(0.0, 0.0, 0.0)
            p2 = cadwork.point_3d(3000.0, 0.0, 0.0)
            p3 = cadwork.point_3d(0.0, 0.0, 1.0) # vecteur d'orientation / direction par défaut (Z)
        elif hasattr(cadwork, "point"):
            p1 = cadwork.point(0.0, 0.0, 0.0)
            p2 = cadwork.point(3000.0, 0.0, 0.0)
            p3 = cadwork.point(0.0, 0.0, 1.0)
        else:
            raise RuntimeError("Aucune classe point_3d ou point trouvée dans cadwork")

        _log_success("Points et vecteur créés avec succès.")

        if not hasattr(ec, "create_rectangular_beam_points"):
            _log_error("La méthode create_rectangular_beam_points n'existe pas dans element_controller.")
            return

        _log_info("2. Appel de create_rectangular_beam_points (100x200 mm avec 5 arguments)...")
        # Signature vérifiée par l'erreur CwAPI3D :
        # (arg0: float, arg1: float, arg2: cadwork.point_3d, arg3: cadwork.point_3d, arg4: cadwork.point_3d) -> int
        element_ids = ec.create_rectangular_beam_points(100.0, 200.0, p1, p2, p3)

        if not element_ids:
            _log_warn("Aucun ID retourné par la création.")
            return

        beam_id = element_ids[0] if isinstance(element_ids, (list, tuple)) else element_ids
        _log_success(f"Poutre(s) créée(s) avec ID : {element_ids}")

        _log_info(f"3. Application de la couleur Cadwork sur la poutre ID {beam_id}...")
        color_id = 5
        vc.set_color([beam_id] if not isinstance(beam_id, list) else beam_id, color_id)
        _log_success(f"Couleur ID {color_id} appliquée à la poutre.")

        _log_info(f"4. Lecture des propriétés de la poutre ID {beam_id}...")
        guid = ec.get_element_cadwork_guid(beam_id)
        _log_info(f"   -> GUID Cadwork : {guid}")

        _log_info(f"5. Suppression de la poutre de test ID {beam_id}...")
        ec.delete_elements([beam_id] if not isinstance(beam_id, list) else beam_id)
        _log_success("Poutre supprimée avec succès ! Phase 0 validée à 100%.")

    except Exception as e:
        traceback.print_exc()
        _log_error(f"Une exception critique est survenue : {e}")


if __name__ == "__main__":
    main()
