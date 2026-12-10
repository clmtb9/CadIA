# Script 1 : Vérification de l'environnement Python dans Cadwork
# À exécuter depuis Cadwork (dans le module Python de Cadwork ou via l'interpréteur embarqué).

import sys
import platform

def main():
    print("=== CADIA PHASE 0 : ENVIRONNEMENT PYTHON CADWORK ===")
    print(f"Python version: {sys.version}")
    print(f"Platform: {platform.platform()}")
    print(f"Executable: {sys.executable}")
    
    # Test d'import de l'API Cadwork (selon nommage standard de l'éditeur, ex: cadwork, cwAPI3D, etc.)
    # À adapter selon la doc officielle Cadwork 2026.
    try:
        import cadwork
        print("Module 'cadwork' importé avec succès.")
    except ImportError:
        try:
            import cwAPI3D
            print("Module 'cwAPI3D' importé avec succès.")
        except ImportError:
            print("ATTENTION : Aucun module 'cadwork' ou 'cwAPI3D' trouvé directement dans sys.path. Vérifiez l'environnement.")

if __name__ == "__main__":
    main()
