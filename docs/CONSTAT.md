# Constat à jour et plan — CadIA (10/12/2026)

## 1. Constat

### Dépôts
- **CadIA** : `https://github.com/clmtb9/CadIA.git`, branche `main`, remote `origin` de `D:\Data\VS CODE\CadIA`.
  Historique réécrit : commits propres, **aucun fichier KeyCycle/LiteLLM dans l'historique de `main`** (push forcé sur un dépôt qui ne contenait que mes propres pushs).
- **KeyCycle** : `https://github.com/clmtb9/KeyCycle`, `main` restauré à `f57185b` depuis `D:\Data\VS CODE\KeyCycle`. Indépendant de CadIA.
- Copies de sécurité conservées : `D:\Data\VS CODE\KeyCycle-V2` et la branche locale `backup-local-main`.

### Code
| Élément | État |
|---|---|
| `contracts/`, `cadia_engine/`, `cadia_api/`, `cadia_link/` | Présents, **17 tests passent** (Python 3.12.3) |
| `fake_cadwork/adapter.py` | Simulation, utilisée par l'API et les tests |
| `cadwork_plugin/src/real_adapter.py` | `RealCadwork` (CwAPI3D), testé seulement avec des modules simulés |
| `cadwork_plugin/src/plugin.py` | Squelette : `create_beam` renvoie un ID fictif (9999) |
| `phase0/` | Scripts de validation Cadwork 2026 (cycle de vie d'une poutre vérifié) |
| `apps/studio_web/` | Uniquement `manifest.json` : pas d'interface |
| `docs/CADWORK_API.md` | 4 fonctions CwAPI3D vérifiées |

### Écarts connus
1. `set_color` : `RealCadwork` attend un identifiant de couleur Cadwork (entier), `FakeCadwork` un RGB.
2. `docs/STATE.md` annonce 16 tests (il y en a 17) et déclare la Phase 7 « validée » alors que Cadwork réel, LLM et interface ne sont pas faits.
3. Lancer `pytest tests` et non `pytest` seul.
4. Non validé : exécution réelle dans Cadwork 2026, fournisseur LLM, CadIA Studio, signature/packaging.

## 2. Plan (Option 1 puis Option 2)

### Étape A — Cohérence documentaire
- Corriger `docs/STATE.md` (17 tests, état réel des phases).
- Unifier le contrat de couleur (`color_id` entier partout, y compris `FakeCadwork`).

### Étape B — Option 1 : Cadwork 2026 réel
1. Dans Cadwork 2026, exécuter `RealCadwork` sur `TestPython.3d` : créer, lire (GUID), colorer, supprimer une poutre.
2. Brancher `plugin.py` sur `RealCadwork` (remplacer l'ID fictif), en gardant `FakeCadwork` pour les tests.
3. Ajouter la relecture de scène (source de vérité) et l'empreinte avant exécution ; toute nouvelle fonction CwAPI3D est d'abord consignée dans `docs/CADWORK_API.md`.
4. Fournisseur LLM : il propose uniquement des plans conformes aux schémas `contracts` ; le moteur valide, l'utilisateur approuve via `plan_hash` avec expiration, aucun code produit par le LLM n'est exécuté.

**Critère de sortie** : flux `chat → validate → execute` joué de bout en bout dans Cadwork, test reproductible.

### Étape C — Option 2 : CadIA Studio
1. Choix du socle : web local (`apps/studio_web`) ou Tauri 2.
2. Client HTTP vers `http://127.0.0.1:8000` : `/health`, `/api/chat`, `/api/plan/validate`, `/api/execute`.
3. Écrans : état de connexion, saisie de la demande, résumé du plan avec `plan_hash` et expiration, bouton d'approbation explicite.

### Étape D — Industrialisation
Signature de l'exécutable Windows, installateur, documentation utilisateur.

## 3. Décisions attendues
- Web local ou Tauri pour Studio.
- Fournisseur LLM (API externe ou modèle local).
- Suppression éventuelle de `KeyCycle-V2` et `backup-local-main` (conservés pour l'instant).
