# État d'avancement du projet (STATE)

Dernière mise à jour : 10/12/2026. Cette version corrige l'ancien état, qui déclarait à tort les phases 1 à 7 validées.

## Phase actuelle : Phase 0 partielle, avec un squelette technique des phases 1 à 2

Les phases 3 à 7 du cahier des charges ne sont **pas** réalisées. Les tests `tests/test_phase3.py` à `tests/test_phase6.py` sont des tests de concept, sans valeur de validation.

### Dépôts
- CadIA : `https://github.com/clmtb9/CadIA.git`, branche `main`.
- KeyCycle (projet distinct) : `https://github.com/clmtb9/KeyCycle`. Rien de KeyCycle/LiteLLM ne doit revenir dans ce dépôt.

### Réalisé et vérifié
- **Phase 0 (partielle)** : dans Cadwork 2026, une poutre est créée, son GUID lu, puis elle est supprimée (`phase0/test_beam_lifecycle.py`). 4 fonctions CwAPI3D sont consignées dans `docs/CADWORK_API.md`.
- **Contrats** : `contracts/beam.py` (poutre uniquement).
- **Engine minimal** : `cadia_engine/engine.py` (boîte englobante axiale, collision simple).
- **`FakeCadwork`** : `fake_cadwork/adapter.py`.
- **`RealCadwork`** : `cadwork_plugin/src/real_adapter.py`, testé uniquement avec des modules simulés.
- **Tests** : 17 passent (`python -m pytest tests`, Python 3.12.3).

### Squelettes (ne pas considérer comme fonctionnels)
- `cadia_api/main.py` : `/api/chat` renvoie toujours la même poutre de 8 m si le message contient « poutre », « mètres » ou « section ». Aucun LLM.
- `cadia_api/auth.py` : jeton factice.
- `cadia_link/__init__.py` : deux appels HTTP, aucun WebSocket, aucun appairage.
- `cadwork_plugin/src/plugin.py` : `create_beam` renvoie l'ID fictif 9999.
- `apps/studio_web/` : uniquement `manifest.json`.

### Défauts connus
1. **Bug validate/execute** : `validate_and_create_beam` mémorise la boîte à chaque appel. Après `/api/plan/validate`, `/api/execute` du même plan renvoie 400 « Collision détectée ».
2. `/api/execute` n'utilise que `FakeCadwork` ; `RealCadwork` n'est branché nulle part.
3. Aucun `plan_hash`, aucune expiration, aucune approbation : `/api/execute` exécute n'importe quel contrat.
4. `set_color` : `RealCadwork` attend un identifiant de couleur Cadwork (entier), `FakeCadwork` un RGB.
5. Aucun marquage, aucune relecture, aucune empreinte du modèle, aucune base de données, aucun état de plan.

### Non réalisé
Phases 1 (complète), 2, 3, 4, 5, 6, 7 du cahier des charges. Voir `docs/PLAN_AGENT.md`.

## Décisions de cadrage (10/12/2026)
- Interface : **Tauri 2** (coque autour d'une interface React/TypeScript qui ne parle qu'à l'API HTTP).
- IA : **fournisseur externe**, derrière une interface interchangeable.

## Prochaine action
Étape 0 de `docs/PLAN_AGENT.md` : remettre la documentation en cohérence et corriger le bug validate/execute, puis terminer la Phase 0.
