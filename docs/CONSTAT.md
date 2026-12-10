# Constat à jour — CadIA (10/12/2026)

## 1. Contenu du projet
Le dossier `D:\Data\VS CODE\CadIA` ne contient plus que CadIA. Tout ce qui venait de KeyCycle V2 / LiteLLM a été retiré.

| Élément | État |
|---|---|
| `contracts/`, `cadia_engine/`, `cadia_api/`, `cadia_link/` | Présents, 17 tests passent (Python 3.12.3) |
| `fake_cadwork/adapter.py` | Adaptateur simulé, utilisé par l'API et les tests |
| `cadwork_plugin/src/real_adapter.py` | **Nouveau** : `RealCadwork` (CwAPI3D), mêmes méthodes que `FakeCadwork`. Testé uniquement avec des modules simulés |
| `cadwork_plugin/src/plugin.py` | Squelette : `create_beam` renvoie un ID fictif (9999), non branché sur CwAPI3D |
| `phase0/` | Scripts de validation dans Cadwork 2026 (cycle de vie d'une poutre : vérifié) |
| `apps/studio_web/` | Seulement un `manifest.json` : **pas d'interface CadIA Studio** |
| `docs/CADWORK_API.md` | 4 fonctions CwAPI3D vérifiées (création de poutre, couleur, GUID, suppression) |

Non validé : test réel de `RealCadwork` dans Cadwork 2026, fournisseur LLM, interface Studio, signature/packaging.

## 2. Ce qui a été retiré (copie dans `D:\Data\VS CODE\KeyCycle-V2`)
`src/`, `src-tauri/` (sans `target/`, régénérable), `package.json`, `package-lock.json`, `index.html`, `svelte.config.js`, `tsconfig.json`, `vite.config.ts`, `README_LiteLLm.md`, `LiteLLM_Prompt.md`, `rustup-init.exe`. Copie vérifiée fichier par fichier (empreinte SHA-256, 85 fichiers, 0 écart). `node_modules/` et `src-tauri/target/` ont été supprimés sans copie.

## 3. Situation Git
- **Dépôt CadIA** : `https://github.com/clmtb9/CadIA.git`, branche `main` (remote `origin` de ce dossier).
- **Dépôt KeyCycle** : `https://github.com/clmtb9/KeyCycle`, restauré à son historique propre (`f57185b`) depuis `D:\Data\VS CODE\KeyCycle`. Le mélange CadIA/KeyCycle y est supprimé.
- **Historique CadIA** : il contient encore d'anciens commits KeyCycle (avant `bc2e2a5`), puis les commits CadIA ; les fichiers KeyCycle y sont retirés par le dernier commit de nettoyage.
- **Branche `backup-local-main`** (locale uniquement) : ancien historique local, avec des artefacts de build KeyCycle. À supprimer quand tu veux.

## 4. Points d'attention
1. Lancer `pytest tests` et non `pytest` seul.
3. `docs/STATE.md` annonce « 16 tests » ; il y en a maintenant 17.
4. `set_color` : `RealCadwork` attend un identifiant de couleur Cadwork (entier), `FakeCadwork` un RGB. À unifier dans le contrat.

## 5. Prochaines étapes
1. Option 1 : exécuter `RealCadwork` dans Cadwork 2026 sur `TestPython.3d`, puis consigner les nouvelles fonctions dans `docs/CADWORK_API.md`.
2. Option 2 : construire CadIA Studio (web local ou Tauri) sur `http://127.0.0.1:8000`.
