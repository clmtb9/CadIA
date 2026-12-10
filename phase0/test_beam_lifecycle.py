# Script 2 : Test d'inspection des sous-modules de cadwork (ex: element_controller, beam_controller, etc.)
import sys

def main():
    print("=== CADIA PHASE 0 : RECHERCHE DES MODULES DE CONTRÔLE CADWORK ===")
    try:
        import cadwork
        all_attrs = [attr for attr in dir(cadwork) if not attr.startswith('_')]
        
        # Cherchons tous les attributs qui se terminent par 'controller' ou 'api' ou similaire, ou affichons tous les noms courts
        controllers = [a for a in all_attrs if 'controller' in a.lower() or 'manager' in a.lower() or 'utility' in a.lower() or 'api' in a.lower()]
        print(f"Contrôleurs / gestionnaires trouvés : {controllers}")
        
        # Listons tous les attributs pour voir les noms des sous-modules
        print(f"Liste complète des 214 attributs : {all_attrs}")

    except Exception as e:
        print(f"Erreur : {e}")

if __name__ == "__main__":
    main()


