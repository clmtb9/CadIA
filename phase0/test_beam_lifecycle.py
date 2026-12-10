# Script final de test Phase 0 : Création -> Tag -> Read -> Suppression d'une poutre
import sys

def main():
    print("==================================================")
    print("=== [CADIA PHASE 0] TEST CYCLE DE VIE D'UNE POUTRE ===")
    print("==================================================")
    
    try:
        import element_controller
        import cadwork
        
        print("[INFO] 1. Instanciation des points de départ et de fin...")
        if hasattr(cadwork, 'point'):
            p1 = cadwork.point(0.0, 0.0, 0.0)
            p2 = cadwork.point(3000.0, 0.0, 0.0)
        elif hasattr(cadwork, 'point_3d'):
            p1 = cadwork.point_3d(0.0, 0.0, 0.0)
            p2 = cadwork.point_3d(3000.0, 0.0, 0.0)
        else:
            raise Exception("Aucune classe point ou point_3d trouvée dans cadwork")
            
        print("[SUCCÈS] Points créés avec succès.")
        
        if hasattr(element_controller, 'create_rectangular_beam_points'):
            print("[INFO] 2. Appel de create_rectangular_beam_points (100x200 mm)...")
            element_ids = element_controller.create_rectangular_beam_points(p1, p2, 100.0, 200.0)
            print(f"[SUCCÈS] Poutre(s) créée(s) avec ID : {element_ids}")
            
            if element_ids:
                beam_id = element_ids[0]
                
                print(f"[INFO] 3. Lecture des propriétés de la poutre ID {beam_id}...")
                guid = element_controller.get_element_cadwork_guid(beam_id)
                print(f"   -> GUID Cadwork : {guid}")
                
                print(f"[INFO] 4. Suppression de la poutre de test ID {beam_id}...")
                element_controller.delete_elements([beam_id])
                print("[SUCCÈS] Poutre supprimée avec succès ! Phase 0 validée à 100%.")
            else:
                print("[ATTENTION] Aucun ID retourné par la création.")
        else:
            print("[ERREUR] La méthode create_rectangular_beam_points n'existe pas dans element_controller.")
            
    except Exception as e:
        print(f"[ERREUR CRITIQUE] Une exception est survenue : {e}")

if __name__ == "__main__":
    main()


