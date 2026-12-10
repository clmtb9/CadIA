# Script 2 : Test réel d'inspection approfondie du sous-module 'beam' ou classes associées
import sys

def main():
    print("=== CADIA PHASE 0 : INSPECTION DE CADWORK.BEAM ===")
    try:
        import cadwork
        if hasattr(cadwork, 'beam'):
            beam_module = cadwork.beam
            beam_attrs = [attr for attr in dir(beam_module) if not attr.startswith('_')]
            print(f"Attributs dans cadwork.beam : {beam_attrs[:40]}")
        
        # Vérifions aussi si c'est une classe ou un ensemble de fonctions globales
        print(f"Type de cadwork.beam : {type(cadwork.beam)}")
        
        # Inspection globale pour voir si des fonctions commencent par 'create_' ou 'get_'
        all_globals = [attr for attr in dir(cadwork) if not attr.startswith('_')]
        create_funcs = [f for f in all_globals if 'create' in f.lower() or 'element' in f.lower() or 'beam' in f.lower()]
        print(f"Fonctions globales pertinentes : {create_funcs[:30]}")

    except Exception as e:
        print(f"Erreur : {e}")

if __name__ == "__main__":
    main()

