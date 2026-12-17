# Inventaire de l'API Cadwork (CwAPI3D)

| Fonction | Signature | Source (doc/test) | Statut (vérifié / non vérifié) | Version Cadwork |
|---|---|---|---|---|
| `cadwork.point_3d` | `(x: float, y: float, z: float) -> cadwork.point_3d` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/point_3d/); essai réel P0-04 | Constructeur appelé pour les trois cas P0-04 sans erreur; conventions géométriques non vérifiées | 2025 build 533 |
| `element_controller.create_rectangular_beam_points` | `(arg0: float, arg1: float, arg2: cadwork.point_3d, arg3: cadwork.point_3d, arg4: cadwork.point_3d) -> int` | [Exemple Python officiel courant](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/examples/utility_example/); [documentation C++ courante](https://docs.cadwork.com/projects/cwapi3dcpp/en/latest/controllers/element_controller.html); essais réels P0-04, P0-09, P3-01 et P3-03 | P0-04 : trois IDs retrouvés pour X/Y/Z, mesures compatibles avec un axe centré. P0-09 : largeur nulle, messages natifs d'échec et ID identifiable retourné ; élément marqué et sélectionnable, propriétés affichées à 0,0 mm. Une sauvegarde ultérieure a échoué ; cause exacte inconnue. P3-01/P3-03 : poutre 200 x 400 x 3000 mm créée avec P1 nul, P2 +Y 3000 mm et P3 +Z 100 mm, relue avec l'ID 414782845. Cas unique, aucune généralisation. | 2025 build 533 |
| `visualization_controller.set_color` | `(arg0: list[int], arg1: int) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `visualization_controller.refresh` | `() -> None` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/visualization_controller/); essai réel P3-06 | Appelé sans erreur en création et en suppression lors du parcours temps réel Studio Web → Cadwork (`P3-06`) pendant l'ouverture de deux fenêtres Tkinter (`CADIA_LAUNCHER` + `P3-06`) | 2025 build 533 |
| `utility_controller.get_3d_file_name` | `() -> str` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/utility_controller/); essai réel P3-07 | Vérifié : a retourné `"TestPython.3d"` en P3-07 et permis le blocage réel `E_DOCUMENT_MISMATCH` | 2025 build 533 |
| `utility_controller.get_3d_file_path` | `() -> str` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/utility_controller/); essai réel P3-07 | Vérifié : a retourné le chemin complet du document `.3d` ouvert en P3-07 | 2025 build 533 |
| `utility_controller.check_autostart` | `(api_name: str) -> int` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/utility_controller/); essai réel P3-07 | Vérifié en lecture seule : a retourné `0` pour `"CADIA_LAUNCHER"` en P3-07 | 2025 build 533 |
| `utility_controller.api_autostart` | `(api_name: str, option: int) -> int` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/utility_controller/); essai réel P3-07 | En 2025 build 533, `option=-1` lève `TypeError` (entier non signé) ; préférer `check_autostart` pour la lecture seule | 2025 build 533 |
| `element_controller.get_element_cadwork_guid` | `(arg0: int) -> str` | Essai réel antérieur déclaré dans `docs/STATE.md`; [documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/); essais réels P0-07, P0-09, P3-01 et P3-04 | GUID identique pour une pièce après sauvegarde, réouverture et changement de fichier; stabilité générale non démontrée. L'appel peut créer et enregistrer un GUID absent : pas nécessairement une lecture seule. P0-09 : `-1` rejeté par une `TypeError` d'arguments incompatibles ; identifiant positif inexistant non testé. P3-01 : GUID {2EE2714F-2DDA-403E-84EA-4D504F6262C5} relu pour l'ID 414782845. P3-04 après réouverture : GUID {4871EA41-074A-4A00-9E27-B8E813C31DD9} relu pour le même ID après recréation possible; stabilité générale non démontrée. | 2025 build 533; version historique à confirmer |
| `element_controller.delete_elements` | `(arg0: list[int]) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py`; essais P0-06 et P0-08 | P0-06 : disparition visuelle de deux pièces rapportée sans relecture des IDs. P0-08 : deux autres pièces ont disparu visuellement et leurs IDs étaient absents des éléments identifiables après leurs suppressions distinctes, l'une manuelle et l'autre automatique dans une fenêtre Tk; éléments masqués définitivement exclus | 2025 build 533; version historique à confirmer |
| `attribute_controller.get_user_attribute` | `(element_id: int, number: int) -> str` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); essais réels P0-03 et P0-05 | Vérifié pour l'attribut 1 d'un élément sélectionné et l'attribut 2 après réouverture; autres cas non testés | 2025 build 533 |
| `attribute_controller.set_user_attribute` | `(element_id_list: list[int], number: int, user_attribute: str) -> None` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); essai réel P0-05 | Vérifié pour un élément et l'attribut 2, relu immédiatement et après sauvegarde, fermeture et réouverture; autres cas non testés | 2025 build 533 |
| `element_controller.get_active_identifiable_element_ids` | `() -> list[int]` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/); essai réel P0-03 | Vérifié pour un élément actif; autres cas non testés | 2025 build 533 |
| `shop_drawing_controller.export_2d_hidden_lines_with_clipboard` | `(clipboard_number: int, with_layout: bool) -> None` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/shop_drawing_controller/#cadwork.shop_drawing_controller.export_2d_hidden_lines_with_clipboard) | Un appel en essai a été suivi d'un blocage rapporté de Cadwork, sans confirmation de retour; cause inconnue. Selon la documentation, exporte les éléments visibles exportables, pas uniquement la sélection, et écrase le presse-papiers indiqué. Conservation des couleurs et annotations non établie | 2025 build 533; comportement à examiner |
| `element_controller.get_all_identifiable_element_ids` | `() -> list[int]` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/); essai réel P0-05 | Appel observé avant et après réouverture sur un fichier contenant un élément; exhaustivité non vérifiée; la documentation exclut les éléments masqués définitivement | 2025 build 533 |
| `geometry_controller.get_width` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03, P0-04 et P0-09 | Valeurs lues pour quatre pièces : 100,0 pour le chevron et 200,0 pour les trois barres; conformes aux propriétés affichées. P0-09 : `0.0` renvoyé sans erreur affichée pour l'ID positif `2147483647` supposé inexistant ; signification générale non vérifiée. | 2025 build 533 |
| `geometry_controller.get_height` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Valeurs lues pour quatre pièces : 200,0 pour le chevron et 400,0 pour les trois barres; conformes aux propriétés affichées | 2025 build 533 |
| `geometry_controller.get_length` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Valeurs lues pour quatre pièces : 2150,0 pour le chevron et 3000,0 pour les trois barres; conformes aux propriétés affichées | 2025 build 533 |
| `attribute_controller.get_name` | `(element_id: int) -> str` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); essais P0-03 et P0-04 | `Chevron` pour une pièce; chaîne vide pour les trois barres de test | 2025 build 533 |
| `attribute_controller.get_element_material_name` | `(element_id: int) -> str` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); essais P0-03 et P0-04 | `Contre-collé` pour une pièce et `Verre` pour les trois barres, conformes aux propriétés affichées | 2025 build 533 |
| `geometry_controller.get_p1` | `(element_id: int) -> cadwork.point_3d` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Coordonnées lues sur quatre pièces; P1 correspond au premier point fourni pour les trois barres; référence de section non vérifiée | 2025 build 533 |
| `geometry_controller.get_xl` | `(element_id: int) -> cadwork.point_3d` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Axes lus sur quatre pièces; pour les trois barres, direction de longueur cohérente avec les vues X/Y/Z | 2025 build 533 |
| `geometry_controller.get_yl` | `(element_id: int) -> cadwork.point_3d` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Axes lus sur quatre pièces; orientation de section non vérifiée par mesure | 2025 build 533 |
| `geometry_controller.get_zl` | `(element_id: int) -> cadwork.point_3d` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essais P0-03 et P0-04 | Axes lus sur quatre pièces; orientation de section non vérifiée par mesure | 2025 build 533 |
| `endtype_controller.create_new_endtype` | `(endtype_name: str, end_type_id: int, folder_name: str) -> EndtypeId` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/) ; inspection P0-11 | Nom exposé en 2025 ; signature et comportement non vérifiés. Selon la documentation courante, crée un profil et enregistre la bibliothèque dans la base. Non appelée. | Nom observé en 2025 build 533 ; signature : documentation courante |
| `endtype_controller.get_existing_tenon_ids` | `() -> list[EndtypeId]` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/) ; inspection P0-11 | Nom exposé en 2025 ; selon la documentation courante, liste les IDs de profils de tenon. Signature et comportement non vérifiés ; non appelée. | Nom observé en 2025 build 533 ; signature : documentation courante |
| `endtype_controller.get_endtype_id` | `(name: str) -> EndtypeId` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/) ; inspection P0-11 | Nom exposé en 2025 ; selon la documentation courante, recherche un profil par nom. Signature et comportement non vérifiés ; non appelée. | Nom observé en 2025 build 533 ; signature : documentation courante |
| `endtype_controller.get_endtype_id_start` | `(element_id: ElementId) -> EndtypeId` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/) ; inspection P0-11 | Nom exposé en 2025 ; selon la documentation courante, lit le profil au départ d'un élément. Signature et comportement non vérifiés ; non appelée. | Nom observé en 2025 build 533 ; signature : documentation courante |
| `endtype_controller.set_endtype_id_start` | `(element_id: ElementId, endtype_id: EndtypeId) -> None` | [Documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/) ; inspection P0-11 | Nom exposé en 2025 ; selon la documentation courante, affecte un profil et modifie le document sans enregistrer l'opération pour annulation. Signature et comportement non vérifiés ; non appelée. | Nom observé en 2025 build 533 ; signature : documentation courante |

Dans ces signatures documentées, `ElementId` et `EndtypeId` sont des alias de `int` selon la
documentation officielle courante ; leur correspondance avec Cadwork 2025 reste à vérifier.

### Autres candidats de profils observés en P0-11

Source : [documentation officielle courante des profils d'extrémité](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/endtype_controller/).
Ces noms ont été observés dans Cadwork 2025 build 533 sans être appelés. Leur caractère appelable,
leurs signatures et leurs effets en 2025 restent **non vérifiés**. Les cinq autres candidats de ce
contrôleur sont recensés dans le tableau principal.

| Nom observé | Signature de la documentation courante | Indication de la documentation courante |
|---|---|---|
| `get_endtype_id_end` | `(element_id: ElementId) -> EndtypeId` | Identifiant du profil appliqué en fin d'élément. |
| `get_endtype_id_facet` | `(element_id: ElementId, face_number: int) -> EndtypeId` | Identifiant du profil appliqué sur une face ; index de face à partir de zéro. |
| `get_endtype_name` | `(endtype_id: EndtypeId) -> str` | Recherche du nom dans la bibliothèque. |
| `get_endtype_name_end` | `(element_id: ElementId) -> str` | Nom du profil appliqué en fin d'élément. |
| `get_endtype_name_facet` | `(element_id: ElementId, face_number: int) -> str` | Nom du profil appliqué sur une face ; index de face à partir de zéro. |
| `get_endtype_name_start` | `(element_id: ElementId) -> str` | Nom du profil appliqué en début d'élément. |
| `get_existing_dovetail_dado_ids` | `() -> list[EndtypeId]` | Identifiants des profils de mortaise en queue d'aronde. |
| `get_existing_dovetail_ids` | `() -> list[EndtypeId]` | Identifiants des profils de tenon en queue d'aronde. |
| `get_existing_japanese_tenon_ids` | `() -> list[EndtypeId]` | Identifiants des profils de tenon japonais. |
| `get_existing_lengthening_ids` | `() -> list[EndtypeId]` | Selon la documentation courante, renvoie actuellement les mêmes identifiants que la recherche des tenons, et non des prolongements. |
| `set_endtype_id_end` | `(element_id: ElementId, endtype_id: EndtypeId) -> None` | Affecte un profil en fin ; modification non enregistrée pour annulation. |
| `set_endtype_id_facet` | `(element_id: ElementId, endtype_id: EndtypeId, face_number: int) -> None` | Affecte un profil sur une face ; modification non enregistrée pour annulation. |
| `set_endtype_name_end` | `(element_id: ElementId, name: str) -> None` | Affecte un profil par nom en fin ; modification non enregistrée pour annulation. |
| `set_endtype_name_facet` | `(element_id: ElementId, name: str, face_number: int) -> None` | Affecte un profil par nom sur une face ; modification non enregistrée pour annulation. |
| `set_endtype_name_start` | `(element_id: ElementId, name: str) -> None` | Affecte un profil par nom en début ; modification non enregistrée pour annulation. |
| `start_endtype_dialog` | `() -> int` | Ouvre un dialogue et bloque le script jusqu'à sa fermeture. |
| `clear_errors` | Non trouvée sur la page du contrôleur consultée. | Nom observé uniquement ; signature et effet non vérifiés. |
| `get_last_error` | Non trouvée sur la page du contrôleur consultée. | Nom observé uniquement ; signature et effet non vérifiés. |

### Candidats machine observés en P0-11

Source des signatures et des effets ci-dessous : [documentation officielle courante du contrôleur
machine](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/machine_controller/).
Tous ces noms ont été observés dans Cadwork 2025 build 533 ; aucun n'a été appelé. Les signatures,
le caractère appelable et les effets en 2025 sont **non vérifiés**. Les types des signatures sont
reproduits tels que documentés, sans supposer leur compatibilité avec cette version.

| Nom observé | Signature de la documentation courante | Indication de la documentation courante |
|---|---|---|
| `calculate_btl_machine_data` | `(element_id_list: list[ElementId], btl_version: btl_version) -> None` | Calcule les usinages BTL ; une liste vide vise les éléments visibles appartenant à une liste de production. |
| `calculate_hundegger_machine_data` | `(element_id_list: list[ElementId], hundeggertype: hundegger_machine_type) -> None` | Calcule les usinages Hundegger ; une liste vide vise les éléments visibles appartenant à une liste de production. |
| `export_btl` | `(btl_version: btl_version, file_path: str) -> None` | Exporte les éléments visibles éligibles ; peut afficher une boîte de dialogue. |
| `export_btl_with_presetting` | `(btl_version: btl_version, file_path: str, presetting: str) -> None` | Exporte avec des réglages prédéfinis ; peut afficher une boîte de dialogue. |
| `export_hundegger` | `(hundeggertype: hundegger_machine_type) -> None` | Exporte près du document courant. |
| `export_hundegger_with_file_path` | `(hundeggertype: hundegger_machine_type, file_path: str) -> None` | Exporte vers un chemin ; peut demander confirmation d'écrasement. |
| `export_hundegger_with_file_path_and_presetting` | `(hundeggertype: hundegger_machine_type, file_path: str, presetting: str) -> None` | Exporte avec des réglages prédéfinis ; peut afficher des dialogues. |
| `export_hundegger_with_file_path_and_presetting_silent` | `(hundeggertype: hundegger_machine_type, file_path: str, presetting: str) -> None` | Exporte sans dialogue et écrase les fichiers existants. |
| `export_hundegger_with_file_path_silent` | `(hundeggertype: hundegger_machine_type, file_path: str) -> None` | Exporte sans dialogue et écrase les fichiers existants. |
| `export_weinmann_mfb` | `(mfb_version: weinmann_mfb_version) -> None` | Exporte près du document courant ; licence de préfabrication de murs requise selon la documentation. |
| `get_element_btl_processings` | `(element_id: ElementId, btl_version: btl_version) -> list[ElementId]` | Calcule les usinages BTL et remplace ceux précédemment calculés sur l'élément. |
| `get_element_hundegger_processings` | `(element_id: ElementId, hundeggertype: hundegger_machine_type) -> list[ElementId]` | Calcule les usinages Hundegger et remplace ceux précédemment calculés sur l'élément. |
| `get_processing_btl_parameter_set` | `(reference_element_id: ElementId, processing_id: ElementId) -> list[str]` | Fournit les paramètres BTL sous forme de chaînes. |
| `get_processing_code` | `(reference_element_id: ElementId, processing_id: ElementId) -> str` | Fournit le code d'un usinage. |
| `get_processing_name` | `(reference_element_id: ElementId, processing_id: ElementId) -> str` | Fournit le nom d'un usinage. |
| `get_processing_points` | `(reference_element_id: ElementId, processing_id: ElementId) -> vertex_list` | Fournit les points de début et de fin pour un perçage ; liste vide pour les autres types. |
| `load_hundegger_calculation_set` | `(hundeggertype: hundegger_machine_type, file_path: str) -> None` | Charge et enregistre un jeu de calcul comme configuration standard. |
| `clear_errors` | Non trouvée sur la page du contrôleur machine consultée. | Nom observé uniquement ; signature et effet non vérifiés. |
| `get_last_error` | Non trouvée sur la page du contrôleur machine consultée. | Nom observé uniquement ; signature et effet non vérifiés. |

### Candidats : axes de connecteurs

Source : [documentation officielle courante des axes de connecteurs](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/connector_axis_controller/).
Ces candidats concernent notamment les boulons, vis et goujons. Leurs noms ont été observés dans
Cadwork 2025 build 533, mais leur caractère appelable, leurs signatures et leurs effets dans cette
version sont **non vérifiés**. Aucune fonction n'a été appelée dans cet inventaire.

| Candidat documentaire | Signature de la documentation courante | Indication de la documentation courante |
|---|---|---|
| `connector_axis_controller.check_axis` | `(axis_id: ElementId) -> bool` | Vérifie la capacité d'usinage d'un axe ; contrôle décrit comme ne modifiant rien. |
| `connector_axis_controller.create_blank_connector` | `(diameter: float, start_point: point_3d, end_point: point_3d) -> ElementId` | Crée un axe de connecteur vide dans le modèle. |
| `connector_axis_controller.create_standard_connector` | `(axis_name: str, point1: point_3d, point2: point_3d) -> ElementId` | Crée dans le modèle un axe à partir d'une configuration de connecteur nommée. |
| `connector_axis_controller.get_axis_items_guids` | `(axis_id: ElementId) -> list[str]` | Identifiants des articles attachés aux intersections ; le boulon lui-même est exclu. |

Les autres noms observés sont listés ci-dessous avec les signatures de la même documentation
courante. Leur présence a été observée en 2025 build 533 ; caractère appelable, signatures et
effets restent non vérifiés dans cette version. Aucune de ces fonctions n'a été appelée.

| Nom dans `connector_axis_controller` | Signature de la documentation courante |
|---|---|
| `clear_errors` | `() -> None` |
| `get_axis_item_material` | `(guid: str) -> str` |
| `get_axis_item_name` | `(guid: str) -> str` |
| `get_axis_item_norm` | `(guid: str) -> str` |
| `get_axis_item_order_number` | `(guid: str) -> str` |
| `get_axis_item_strength_category` | `(guid: str) -> str` |
| `get_axis_item_user_field` | `(guid: str, user_item_number: int) -> str` |
| `get_bolt_diameter` | `(axis_id: ElementId) -> float` |
| `get_bolt_item_guid` | `(axis_id: ElementId) -> str` |
| `get_bolt_length` | `(axis_id: ElementId) -> float` |
| `get_bolt_length_automatic` | `(axis_id: ElementId) -> bool` |
| `get_bolt_order_number` | `(axis_id: ElementId) -> str` |
| `get_bolt_over_length` | `(axis_id: ElementId) -> float` |
| `get_counterbore_depth_for_end_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_counterbore_depth_for_start_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_counterbore_diameter_for_end_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_counterbore_diameter_for_start_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_counterbore_is_conical_for_end_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> bool` |
| `get_counterbore_is_conical_for_start_side` | `(axis_id: ElementId, section_index: UnsignedInt) -> bool` |
| `get_intersection_count` | `(axis_id: ElementId) -> int` |
| `get_item_guid_by_name` | `(name: str, item_type: vba_catalog_item_type) -> str` |
| `get_item_guids_at_intersection` | `(axis_id: ElementId, intersection_index: UnsignedInt) -> list[str]` |
| `get_last_error` | Non trouvée sur la page du contrôleur consultée. |
| `get_section_contact_element` | `(axis_id: ElementId, section_index: UnsignedInt) -> ElementId` |
| `get_section_count` | `(axis_id: ElementId) -> int` |
| `get_section_diameter` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_section_length` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_section_material_name` | `(axis_id: ElementId, section_index: UnsignedInt) -> str` |
| `get_section_oblong_drilling_angle` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_section_oblong_drilling_is_enabled` | `(axis_id: ElementId, section_index: UnsignedInt) -> bool` |
| `get_section_oblong_drilling_negative_value` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_section_oblong_drilling_positive_value` | `(axis_id: ElementId, section_index: UnsignedInt) -> float` |
| `get_standard_connector_list` | `() -> list[str]` |
| `import_from_file` | `(file_path: str) -> None` |
| `set_bolt_item` | `(axis_id: ElementId, item_guid: str) -> None` |
| `set_bolt_length` | `(axis_id: ElementId, length: float) -> None` |
| `set_bolt_length_automatic` | `(axis_id: ElementId, length_automatic: bool) -> None` |
| `set_bolt_over_length` | `(axis_id: ElementId, over_length: float) -> None` |
| `set_counterbore_for_end_side` | `(axis_id: ElementId, section_index: UnsignedInt, diameter: float, depth: float, is_conical: bool) -> None` |
| `set_counterbore_for_start_side` | `(axis_id: ElementId, section_index: UnsignedInt, diameter: float, depth: float, is_conical: bool) -> None` |
| `set_diameter` | `(axis_id: ElementId, diameter: float) -> None` |
| `set_item_guids_at_intersection` | `(axis_id: ElementId, intersection_index: UnsignedInt, item_guids: list[str]) -> None` |
| `set_section_diameter` | `(axis_id: ElementId, section_index: UnsignedInt, diameter: float) -> None` |
| `set_section_oblong_drilling_is_disabled` | `(axis_id: ElementId, section_index: UnsignedInt) -> None` |
| `set_section_oblong_drilling_is_enabled` | `(axis_id: ElementId, section_index: UnsignedInt, positive_value: float, negative_value: float, angle: float) -> None` |
| `start_configuration_dialog` | `() -> None` |
| `update_axis_cutting_ability` | `(axis_id_list: list[ElementId]) -> None` |

Selon cette documentation, `import_from_file` ajoute des connecteurs au catalogue,
`update_axis_cutting_ability` peut régénérer ou tenter de corriger les axes et
`set_item_guids_at_intersection` peut échouer ou ne pas appliquer les articles de manière fiable.
Ces indications ne sont pas vérifiées en 2025.

### Pistes documentaires : coupes, perçages et assemblages

Source : [documentation officielle courante du contrôleur d'éléments](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/).
Ces noms ont été relevés dans la documentation, puis observés lors de l'inspection ciblée P0-11
en Cadwork 2025 build 533, sans appel de fonction. Leur caractère appelable, leurs signatures et
leurs effets en 2025 sont **non vérifiés**. Cette liste par mots-clés n'est pas exhaustive.

| Candidat dans `element_controller` | Signature de la documentation courante |
|---|---|
| `convert_bolt_to_standardconnector` | `(element_id_list: list[ElementId], standard_element_name: str) -> None` |
| `convert_circular_beam_to_drilling` | `(element_id_list: list[ElementId]) -> None` |
| `convert_drilling_to_circular_beam` | `(element_id_list: list[ElementId]) -> None` |
| `create_drilling_points` | `(diameter: float, first_point: point_3d, second_point: point_3d) -> ElementId` |
| `create_drilling_vectors` | `(diameter: float, length: float, starting_point: point_3d, drilling_direction: point_3d) -> ElementId` |
| `cut_beam_end_profile` | `(element_id_list: list[ElementId], profile_name: str, on_start_face: bool, on_end_face: bool) -> None` |
| `cut_corner_lap` | `(element_id_list: list[ElementId], depth: float, clearance_base: float, clearance_side: float, backcut: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_cross_lap` | `(element_id_list: list[ElementId], depth: float, clearance_base: float, clearance_side: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_diagonal_cut` | `(element_id_list: list[ElementId], length: float, clearance_length: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_double_shoulder` | `(element_id_list: list[ElementId], connecting_element_id_list: list[ElementId]) -> None` |
| `cut_double_tenon` | `(element_id_list: list[ElementId], depth1: float, depth2: float, clearance: float, backcut: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_element_with_plane` | `(element_id: ElementId, cut_plane_normal_vector: point_3d, distance_from_global_origin: float) -> bool` |
| `cut_element_with_processing_group` | `(soft_element: ElementId, processing: ElementId) -> None` |
| `cut_elements_with_miter` | `(first_id: ElementId, second_id: ElementId) -> bool` |
| `cut_elements_with_overmeasure` | `(hard_element_id_list: list[ElementId], soft_element_id_list: list[ElementId]) -> None` |
| `cut_half_lap` | `(element_id_list: list[ElementId], length: float, clearance_length: float, clearance_depth: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_heel_shoulder` | `(element_id_list: list[ElementId], connecting_element_id_list: list[ElementId]) -> None` |
| `cut_log_corner_joint` | `(settings_name: str, element_id_list: list[ElementId]) -> None` |
| `cut_scarf_diagonal` | `(element_id_list: list[ElementId], length: float, depth: float, clearance_length: float, clearance_depth: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_scarf_straight` | `(element_id_list: list[ElementId], length: float, depth: float, clearance_length: float, clearance_depth: float, clearance_hook: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_scarf_with_wedge` | `(element_id_list: list[ElementId], length: float, depth: float, clearance_length: float, clearance_depth: float, wedge_width: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_shoulder` | `(element_id_list: list[ElementId], connecting_element_id_list: list[ElementId]) -> None` |
| `cut_simple_scarf` | `(element_id_list: list[ElementId], length: float, depth: float, clearance_length: float, clearance_depth: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `cut_t_lap` | `(element_id_list: list[ElementId], depth: float, clearance_base: float, clearance_side: float, backcut: float, drilling_count: UnsignedInt, drilling_diameter: float, drilling_tolerance: float) -> None` |
| `delete_processes_keep_cutting_bodies` | `(element_id_list: list[ElementId], keep_cutting_elements_only: bool) -> list[ElementId]` |
| `remove_standard_connector_axis` | `(guid: str) -> None` |
| `replace_physical_drillings_with_drilling_axes` | `(element_id_list: list[ElementId], mininum_diameter: float, maximum_diameter: float) -> list[ElementId]` |

Selon cette documentation, la coupe par plan modifie l'élément sans annulation, et la coupe en
trait de Jupiter droit supprime d'abord les usinages existants, avec confirmation possible. Le
perçage créé entre deux points est un élément libre et ne découpe pas automatiquement d'autre
élément. La coupe d'onglet renvoie toujours `True`, même si rien n'est coupé. Ces effets ne sont
pas vérifiés en 2025.

Les autres opérations d'inspection, de lecture, de marquage, de sélection, de création
d'assemblages/usinages, et de communication avec Cadwork restent **non vérifiées**. P0-03
effectue des lectures documentées; P0-05 peut modifier l'attribut d'une pièce de test après
confirmation explicite. Les noms inspectés ne prouvent pas le fonctionnement d'une fonction.

Lors de P0-03 sur Cadwork 2025 build 533, les appels renvoyant `point_3d` ont échoué
avec une erreur de conversion avant l'import du module `cadwork`, puis ont renvoyé leurs
coordonnées après cet import. Aucun autre environnement n'a été testé.

