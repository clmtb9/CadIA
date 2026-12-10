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
- **Dépôt distant** : `https://github.com/clmtb9/KeyCycle.git`, branche `main`. C'est le dépôt d'origine de KeyCycle, réutilisé pour CadIA : le nom du dépôt ne correspond donc pas au contenu actuel.
- **Historique** : le distant contenait une copie parallèle de l'historique CadIA (mêmes commits, empreintes différentes), d'où un refus de push initial. Le local a été réaligné sur `origin/main` (sans push forcé), puis le commit `RealCadwork` a été ajouté dessus.
- **Branche `backup-local-main`** (locale uniquement) : ancien historique local, conservé par précaution. Elle contient aussi des artefacts de build KeyCycle. À supprimer quand tu veux.
- **Le dépôt contient encore l'historique KeyCycle** : les fichiers retirés restent récupérables via Git.
- **Suppression** : la suppression des fichiers KeyCycle est faite dans la copie de travail et dans l'index Git.

## 4. Points d'attention
1. Prévoir un dépôt dédié à CadIA (ou renommer `KeyCycle`) pour lever l'ambiguïté.
2. Lancer `pytest tests` et non `pytest` seul.
3. `docs/STATE.md` annonce « 16 tests » ; il y en a maintenant 17.
4. `set_color` : `RealCadwork` attend un identifiant de couleur Cadwork (entier), `FakeCadwork` un RGB. À unifier dans le contrat.

## 5. Prochaines étapes
1. Option 1 : exécuter `RealCadwork` dans Cadwork 2026 sur `TestPython.3d`, puis consigner les nouvelles fonctions dans `docs/CADWORK_API.md`.
2. Option 2 : construire CadIA Studio (web local ou Tauri) sur `http://127.0.0.1:8000`.
