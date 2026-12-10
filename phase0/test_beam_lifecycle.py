# Script 2 : Recherche des objets API de création
import sys

def main():
    print("=== CADIA PHASE 0 : RECHERCHE DES CLASSES ET MODULES ===")
    import cadwork
    for name in dir(cadwork):
        if not name.startswith('_'):
            item = getattr(cadwork, name)
            t = str(type(item))
            if 'module' in t or 'class' in t:
                methods = [m for m in dir(item) if not m.startswith('_')]
                print(f"{name} ({t}) -> {methods[:10]}")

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



