# Script 2 : Recherche globale de fonctions utilitaires ou de modules de création (element_controller / element_util / etc.)
import sys

def main():
    print("=== CADIA PHASE 0 : RECHERCHE GLOBALE DES MODULES ET FONCTIONS ===")
    import cadwork
    
    # Listons tous les noms à la racine de cadwork
    all_attrs = dir(cadwork)
    print(f"Total attributs racine cadwork : {len(all_attrs)}")
    
    # Cherchons des objets qui ne sont pas des énumérations (pas de 'value', pas de 'name' uniquement)
    for name in all_attrs:
        if name.startswith('_'):
            continue
        obj = getattr(cadwork, name)
        t_str = str(type(obj))
        # Si c'est un module, ou une classe avec des méthodes d'action
        methods = [m for m in dir(obj) if not m.startswith('_')]
        # Filtrer ceux qui ont des méthodes de création ou de manipulation (create, element, attribute, etc.)
        action_methods = [m for m in methods if any(k in m.lower() for k in ['create', 'element', 'get', 'set', 'delete', 'point', 'vector'])]
        if action_methods:
            print(f"Objet '{name}' ({t_str}) -> méthodes: {action_methods[:15]}")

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



