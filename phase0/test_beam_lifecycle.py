# Script 2 : Recherche des modules d'action avec affichage coloré (ANSI)
import sys

def main():
    # Codes ANSI pour la couleur (fonctionne dans la plupart des terminaux / consoles Python)
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    print(f"{HEADER}{BOLD}=== [CADIA PHASE 0] : RECHERCHE DES MODULES D'ACTION ==={ENDC}")
    try:
        import cadwork
        
        for name in dir(cadwork):
            if name.startswith('_'):
                continue
            obj = getattr(cadwork, name)
            t_str = str(type(obj))
            if 'module' in t_str or 'pybind' in t_str:
                attrs = [a for a in dir(obj) if not a.startswith('_')]
                print(f"{OKGREEN}Module/Objet{ENDC} '{OKBLUE}{name}{ENDC}' ({t_str}) -> {attrs[:25]}")
                
    except Exception as e:
        print(f"{FAIL}Erreur : {e}{ENDC}")

if __name__ == "__main__":
    main()




# Script 2 : Recherche des objets API (ex: element_controller, api, ou classes de création)
import sys

def main():
    print("=== CADIA PHASE 0 : RECHERCHE DES FONCTIONS D'API ===")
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



