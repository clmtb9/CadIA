# Script 2 : Test réel du cycle de vie d'une poutre dans Cadwork
# À exécuter dans Cadwork pour identifier et tester les fonctions CwAPI3D réelles.

import sys

def main():
    print("=== CADIA PHASE 0 : TEST DE CRÉATION D'UNE POUTRE ===")
    
    try:
        import cadwork
        print("Module 'cadwork' importé.")
        
        # Inspection rapide des attributs/fonctions disponibles dans le module cadwork
        print("\n--- Inspection du module cadwork ---")
        attributes = [attr for attr in dir(cadwork) if not attr.startswith('_')]
        print(f"Nombre d'attributs/fonctions trouvés : {len(attributes)}")
        # Afficher quelques fonctions liées aux éléments ou poutres (beam)
        beam_related = [attr for attr in attributes if 'beam' in attr.lower() or 'element' in attr.lower() or 'create' in attr.lower()]
        print(f"Fonctions potentielles (beam/element/create) : {beam_related[:30]}")
        
    except ImportError:
        print("Erreur : Impossible d'importer le module 'cadwork'.")
    except Exception as e:
        print(f"Erreur lors de l'exécution : {e}")

if __name__ == "__main__":
    main()

