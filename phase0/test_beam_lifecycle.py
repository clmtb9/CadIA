# Script 3 : Inspection approfondie d'element_controller pour trouver les fonctions de création de poutre (beam)
import sys

def main():
    HEADER = '\033[95m'
    OKGREEN = '\033[92m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    print(f"{HEADER}{BOLD}=== [CADIA PHASE 0] : INSPECTION DE element_controller ==={ENDC}")
    
    try:
        import element_controller
        methods = [m for m in dir(element_controller) if not m.startswith('_')]
        
        # Filtrer pour trouver les méthodes de création (create, delete, add, etc.)
        create_methods = [m for m in methods if any(k in m.lower() for k in ['create', 'beam', 'delete', 'get', 'set'])]
        print(f"{OKGREEN}Méthodes pertinentes dans element_controller :{ENDC}")
        for m in create_methods:
            print(f"   - {m}")
            
    except Exception as e:
        print(f"Erreur : {e}")

if __name__ == "__main__":
    main()







# Script 2 : Recherche des objets API (ex: element_controller, api, ou classes de création)
import sys

def main():
    print(" ")
    print("===  ===")
    print("=== CADIA PHASE 0 : RECHERCHE DES FONCTIONS D'API ===")
    print("===  ===")
    try:
        import cadwork
        
        # Souvent l'API Cadwork expose un module 'api' ou des classes se terminant par 'controller' ou des fonctions spécifiques.
        # Regardons s'il existe d'autres modules importables ou des attributs dans cadwork qui ont des méthodes.
        for attr_name in dir(cadwork):
            if attr_name.startswith('_'):
                continue
            attr = getattr(cadwork, attr_name)
            # Si c'est un module ou une classe, inspectons ses méthodes
            if str(type(attr)).find('module') != -1 or str(type(attr)).find('class') != -1:
                sub_attrs = [a for a in dir(attr) if not a.startswith('_')]
                # Cherchons si l'un de ces sous-attributs contient 'create', 'beam', 'element'
                interesting = [a for a in sub_attrs if any(k in a.lower() for k in ['create', 'beam', 'element', 'get', 'delete'])]
                if interesting:
                    print(f"[{attr_name}] -> {interesting[:15]}")

    except Exception as e:
        print(f"Erreur : {e}")

if __name__ == "__main__":
    main()



