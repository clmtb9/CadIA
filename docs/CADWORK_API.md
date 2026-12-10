# Inventaire de l'API Cadwork (CwAPI3D)

| Fonction | Signature | Source (doc/test) | Statut (vérifié / non vérifié) | Version Cadwork |
|---|---|---|---|---|
| `cadwork.point_3d` | `(x: float, y: float, z: float) -> cadwork.point_3d` | Script historique `phase0/test_beam_lifecycle.py`; signature à confirmer | Non vérifié | Cible 2025; version historique à confirmer |
| `element_controller.create_rectangular_beam_points` | `(arg0: float, arg1: float, arg2: cadwork.point_3d, arg3: cadwork.point_3d, arg4: cadwork.point_3d) -> int` | Essai réel antérieur consigné dans `docs/STATE.md`; script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `visualization_controller.set_color` | `(arg0: list[int], arg1: int) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `element_controller.get_element_cadwork_guid` | `(arg0: int) -> str` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |
| `element_controller.delete_elements` | `(arg0: list[int]) -> None` | Essai réel antérieur déclaré dans `docs/STATE.md`; ancien script `phase0/test_beam_lifecycle.py` | Vérifié lors de l'essai antérieur; non reproduit cette session | Cible 2025; version historique à confirmer |

Les autres opérations d'inspection, de lecture, de marquage, de sélection, de création
d'assemblages/usinages, et de communication avec Cadwork restent **non vérifiées**. Les scripts
P0 les recherchent par inspection sans appeler les fonctions inconnues.

