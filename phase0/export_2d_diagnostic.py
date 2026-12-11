"""Essai limité : export natif de la vue visible vers le presse-papiers 2D 5."""

CONFIRMATION = ""


def main():
    if CONFIRMATION != "REMPLACER_PRESSE_PAPIERS_5":
        print("BLOQUÉ : le presse-papiers 2D n° 5 serait remplacé.")
        return

    import element_controller
    import shop_drawing_controller

    selected_ids = element_controller.get_active_identifiable_element_ids()
    if not selected_ids:
        print("BLOQUÉ : sélectionnez au moins un élément de test.")
        return

    print("Éléments sélectionnés identifiables :", len(selected_ids))
    print("L'export concerne les éléments visibles exportables, pas uniquement la sélection.")
    print("Le contenu précédent du presse-papiers 2D n° 5 sera remplacé.")
    shop_drawing_controller.export_2d_hidden_lines_with_clipboard(5, False)
    print("Appel d'export terminé. Résultat non confirmé : vérifiez le presse-papiers dans Cadwork 2D.")
    print("Couleurs, remplissages, noms et longueurs restent à vérifier.")


if __name__ == "__main__":
    main()
