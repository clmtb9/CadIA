# Script 2 : Recherche spécifique des fonctions de création (élément, poutre) et des contrôleurs
import sys

def main():
    print("=== CADIA PHASE 0 : RECHERCHE DES FONCTIONS DE CRÉATION ===")
    import cadwork
    
    # Listons tout ce qui contient 'create', 'element', 'beam', 'controller', 'manager' dans l'ensemble des modules/fonctions
    found_items = []
    for name in dir(cadwork):
        if not name.startswith('_'):
            item = getattr(cadwork, name)
            # Inspecter les attributs de l'item lui-même
            sub_names = dir(item)
            for sub in sub_names:
                if any(kw in sub.lower() for kw in ['create', 'add', 'element', 'beam', 'delete', 'get_element']):
                    found_items.append(f"{name}.{sub}")
                    
    print(f"Éléments trouvés liés à create/add/element/beam : {found_items[:50]}")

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



