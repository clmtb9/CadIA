# Script 2 : Recherche des modules d'API fonctionnels (ex: element_controller, element_util, element_3d, ou similaire)
import sys

def main():
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    print(f"{HEADER}{BOLD}=== [CADIA PHASE 0] : RECHERCHE DES FONCTIONNALITÉS 3D / ÉLÉMENTS ==={ENDC}")
    try:
        import cadwork
        
        # Testons l'existence de sous-modules ou de fonctions de création dans le paquet cadwork ou ses dépendances
        # Souvent l'API CwAPI3D possède un module 'element_controller' ou 'element_3d' ou 'element'.
        # Regardons si l'on peut importer d'autres sous-modules ou si des fonctions globales existent.
        
        # Listons tout ce qui ne s'affiche pas dans les types simples
        all_dir = dir(cadwork)
        print(f"{OKGREEN}Nombre total d'attributs dans cadwork :{ENDC} {len(all_dir)}")
        
        # Cherchons des fonctions globales (qui ne sont pas des classes pybind11)
        functions = [x for x in all_dir if not x.startswith('_') and callable(getattr(cadwork, x))]
        print(f"{OKGREEN}Fonctions globales de cadwork :{ENDC} {functions}")
        
    except Exception as e:
        print(f"{FAIL}Erreur : {e}{ENDC}")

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



