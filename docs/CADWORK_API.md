# Inventaire de l'API Cadwork (CwAPI3D)

| Fonction | Signature | Source (doc/test) | Statut (vérifié / non vérifié) | Version Cadwork |
|---|---|---|---|---|
| `cadwork.point_3d` | `(x: float, y: float, z: float) -> cadwork.point_3d` | Script historique `phase0/test_beam_lifecycle.py`; signature à confirmer | Non vérifié | Cible 2025; version historique à confirmer |
| `element_controller.create_rectangular_beam_points` | `(arg0: float, arg1: float, arg2: cadwork.point_3d, arg3: cadwork.point_3d, arg4: cadwork.point_3d) -> int` | Essai réel antérieur consigné dans `docs/STATE.md`; script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `visualization_controller.set_color` | `(arg0: list[int], arg1: int) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `element_controller.get_element_cadwork_guid` | `(arg0: int) -> str` | Essai réel antérieur déclaré dans `docs/STATE.md`; [documentation officielle courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/) | Vérifié lors de l'essai antérieur; non reproduit cette session. La documentation indique que l'appel peut créer et enregistrer un GUID absent : pas nécessairement une lecture seule. | Cible 2025; version historique à confirmer |
| `element_controller.delete_elements` | `(arg0: list[int]) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `attribute_controller.get_user_attribute` | `(element_id: int, number: int) -> str` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); essai réel P0-03 | Vérifié pour l'attribut 1 d'un élément sélectionné; autres cas non testés | 2025 build 533 |
| `attribute_controller.set_user_attribute` | `(element_id_list: list[int], number: int, user_attribute: str) -> None` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/attribute_controller/); nom présent en P0-05 | Non vérifié : signature, écriture et persistance non testées sur 2025 | Cible 2025 |
| `element_controller.get_active_identifiable_element_ids` | `() -> list[int]` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/); essai réel P0-03 | Vérifié pour un élément actif; autres cas non testés | 2025 build 533 |
| `geometry_controller.get_width` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essai réel P0-03 | Vérifié pour une pièce : 100,0, correspondant à 100 mm dans l'interface; autres cas non testés | 2025 build 533 |
| `geometry_controller.get_height` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essai réel P0-03 | Vérifié pour une pièce : 200,0, correspondant à 200 mm dans l'interface; autres cas non testés | 2025 build 533 |
| `geometry_controller.get_length` | `(element_id: int) -> float` | [Documentation officielle, version courante](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/geometry_controller/); essai réel P0-03 | Vérifié pour une pièce : 2150,0, correspondant à 2150 mm dans l'interface; autres cas non testés | 2025 build 533 |

Les autres opérations d'inspection, de lecture, de marquage, de sélection, de création
d'assemblages/usinages, et de communication avec Cadwork restent **non vérifiées**. P0-03
effectue uniquement les lectures documentées ci-dessus; les noms inspectés ne prouvent pas
le fonctionnement d'une fonction.

