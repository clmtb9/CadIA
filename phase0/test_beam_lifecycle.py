# Script final de test Phase 0 : Création -> Tag -> Read -> Suppression d'une poutre
import sys

def main():
    HEADER = '\033[95m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    print(f"{HEADER}{BOLD}=== [CADIA PHASE 0] : TEST CYCLE DE VIE D'UNE POUTRE ==={ENDC}")
    
    try:
        import element_controller
        import cadwork
        
        print(f"{OKGREEN}1. Recherche et instanciation des points via cadwork.point...{ENDC}")
        # Testons cadwork.point ou cadwork.point_3d
        if hasattr(cadwork, 'point'):
            p1 = cadwork.point(0.0, 0.0, 0.0)
            p2 = cadwork.point(3000.0, 0.0, 0.0)
        elif hasattr(cadwork, 'point_3d'):
            p1 = cadwork.point_3d(0.0, 0.0, 0.0)
            p2 = cadwork.point_3d(3000.0, 0.0, 0.0)
        else:
            raise Exception("Aucune classe point ou point_3d trouvée dans cadwork")
            
        print(f"{OKGREEN}Points créés avec succès.{ENDC}")
        
        if hasattr(element_controller, 'create_rectangular_beam_points'):
            print(f"{OKGREEN}2. Appel de create_rectangular_beam_points...{ENDC}")
            element_ids = element_controller.create_rectangular_beam_points(p1, p2, 100.0, 200.0)
            print(f"{OKGREEN}Poutre(s) créée(s) avec ID : {element_ids}{ENDC}")
            
            if element_ids:
                beam_id = element_ids[0]
                
                print(f"{OKGREEN}3. Lecture des propriétés de la poutre ID {beam_id}...{ENDC}")
                guid = element_controller.get_element_cadwork_guid(beam_id)
                print(f"   -> GUID Cadwork : {guid}")
                
                print(f"{OKGREEN}4. Suppression de la poutre de test...{ENDC}")
                element_controller.delete_elements([beam_id])
                print(f"{OKGREEN}Poutre supprimée avec succès ! Phase 0 validée.{ENDC}")
            else:
                print(f"{WARNING}Aucun ID retourné par la création.{ENDC}")
        else:
            print(f"{FAIL}La méthode create_rectangular_beam_points n'existe pas dans element_controller.{ENDC}")
            
    except Exception as e:
        print(f"{FAIL}Erreur lors du test du cycle de vie : {e}{ENDC}")

if __name__ == "__main__":
    main()

