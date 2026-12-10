# Script 2 : Recherche des modules importables par `import` direct (comme element_controller, element_util, etc.) ou via pkgutil
import sys
import pkgutil

def main():
    HEADER = '\033[95m'
    OKGREEN = '\033[92m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    print(f"{HEADER}{BOLD}=== [CADIA PHASE 0] : RECHERCHE DE TOUS LES MODULES DISPONIBLES ==={ENDC}")
    
    try:
        import cadwork
        print(f"{OKGREEN}Module cadwork chargé.{ENDC} Chemin : {getattr(cadwork, '__file__', 'inconnu')}")
        
        # Testons l'importation de modules par nom usuel Cadwork Python API
        for name in ['element_controller', 'attribute_controller', 'geometry_controller', 'file_controller', 'element_util']:
            try:
                mod = __import__(name)
                print(f"{OKGREEN}Import direct réussi :{ENDC} {name} -> {[m for m in dir(mod) if not m.startswith('_')][:10]}")
            except ImportError:
                pass
                
        # Listons les attributs de cadwork qui se terminent par controller ou util ou similar
        for attr in dir(cadwork):
            if any(k in attr.lower() for k in ['controller', 'util', 'element', 'create', 'beam']):
                print(f"   -> cadwork.{attr} ({type(getattr(cadwork, attr))})")
                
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



