# État d'avancement du projet (STATE)

Dernière mise à jour : 10/12/2026.

## Phase actuelle : Étape 0 terminée; essais réels Phase 0 à lancer par l'utilisateur

L'Étape 0 de `PLAN_AGENT.md` a préparé les rapports et scripts `P0-01` à `P0-12`.
**Aucun script Cadwork n'a été exécuté pendant cette session.** Les phases 1 et suivantes ne
sont pas validées; l'Étape 1 attend les rapports Cadwork de l'utilisateur.

### Dépôt et décisions validées

- CadIA : `https://github.com/clmtb9/CadIA.git`, branche `main`.
- Nom du projet : **CadIA**.
- Fournisseur IA : interface interchangeable, Gemini premier fournisseur réel; clé côté serveur,
  aucune donnée cliente identifiante envoyée au fournisseur.
- Interface : navigateur Web React/TypeScript/Vite jusqu'à la Phase 3 incluse; Tauri 2 en Phase 7,
  sans logique métier Rust.
- Aucun déplacement ni renommage de paquets pendant les Phases 0 et 1.
- Commit et push sur `origin/main` après modification, sans trailer de co-auteur.

### Réalisé et vérifié

- **API Cadwork antérieure** : création d'une poutre, lecture de son GUID et suppression ont
  été rapportées avant cette session; la version utilisée pour ces essais reste à confirmer.
  Quatre appels sont inventoriés dans
  `docs/CADWORK_API.md`; ces essais ne sont pas reproduits ici.
- **Étape 0** : la validation d'une poutre est maintenant sans effet de bord; seule l'exécution
  confirmée ajoute sa boîte à l'état de l'Engine.
- Les tests de concept P3–P6 sont remplacés par des tests explicitement ignorés.
- Les scripts et modèles de rapports P0-01 à P0-12 existent sous `phase0/`.
- Environnement de développement rapporté lors des tests initiaux : Windows, Python 3.12.3.
- Tests initiaux : 17 passés. Après l'Étape 0 : 10 passés, 4 ignorés (phases futures), une alerte
  de dépréciation tierce. Ruff, mypy et l'analyse de secrets passent.
- Ces vérifications locales ne constituent pas une validation dans Cadwork réel.

### Squelettes (ne pas considérer comme fonctionnels)

- `cadia_api/main.py` : `/api/chat` renvoie une réponse fixe; aucun fournisseur IA connecté.
- `cadia_api/auth.py` : jetons de démonstration.
- `cadia_link/__init__.py` : aucun appairage ou WebSocket validé.
- `cadwork_plugin/src/plugin.py` : code de démonstration, pas un plugin prêt à l'emploi.
- `apps/studio_web/` : uniquement `manifest.json`.
- `/api/execute` utilise `FakeCadwork` et sa réponse est signalée **SIMULATION**.

### Non réalisé / en attente

- Rapports et essais Cadwork complets P0-01 à P0-12, décisions sur les marqueurs, conventions et
  `PluginTransport`, et décision go/no-go.
- Un mécanisme de marqueur textuel `CADIA_TEST` n'est pas encore vérifié; la couleur temporaire
  des scripts n'est pas un substitut persistant.
- Enregistrements réels pour `FakeCadwork`, et phases 1 à 7 selon le cahier des charges.

## Prochaine action

Sur une copie vide de `TestPython.3d` dans Cadwork 2025, suivre les consignes de `phase0/README.md`,
compléter `phase0/rapports/P0-01.md` à `P0-12.md`, puis transmettre les rapports. Aucun code de
Phase 1 ni plugin définitif ne doit être écrit avant leur examen et le feu vert de l'utilisateur.
