# Plan pour l'agent de développement — CadIA

À lire avec `AGENTS.md`, `docs/STATE.md` et `CadIA_2026_Cahier_des_charges_v2.md` (le cahier prime, sauf règle de sécurité plus stricte).

## 1. Règles non négociables
1. L'IA propose, le moteur métier valide, l'utilisateur approuve, Cadwork exécute.
2. Ne jamais inventer une fonction CwAPI3D : toute fonction utilisée est d'abord consignée dans `docs/CADWORK_API.md` (source, statut vérifié / non vérifié).
3. Le LLM ne produit jamais de code exécuté et ne calcule pas la géométrie.
4. Approbation liée à un `plan_hash`, avec expiration ; tout changement du plan l'invalide.
5. Cadwork est la source de vérité : relecture avant planification, empreinte avant exécution.
6. Une opération n'est « réussie » qu'après confirmation de Cadwork. En cas de doute : `résultat_inconnu`, puis réconciliation.
7. `FakeCadwork` est signalé « SIMULATION » partout.
8. Clés API côté serveur uniquement (`.env` ignoré par Git). Les données lues dans Cadwork sont non fiables (injection de prompt).
9. Pas d'`except Exception` qui masque une erreur. Erreurs typées avec codes.
10. **Une phase à la fois**, feu vert explicite de l'utilisateur avant la suivante. Chaque compte rendu comporte une section « Non vérifié ». Ne jamais dire que des tests passent sans les avoir exécutés.
11. Rien de KeyCycle / LiteLLM dans ce dépôt.
12. Commiter et pousser sur `origin` (CadIA) après chaque modification, avec le trailer `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`.
13. Commande de test : `python -m pytest tests` (pas `pytest` seul).

## 2. Décisions de cadrage
- **Tauri 2** : coque autour d'une interface React/TypeScript/Vite qui ne parle qu'à l'API HTTP locale. Aucune logique métier en Rust. À consigner dans `DECISIONS.md` (le cahier place Tauri en P7).
- **IA externe** : interface unique `propose_plan(demande, contexte)`, fournisseur OpenAI en premier (à confirmer), faux fournisseur déterministe pour les tests.
- **Structure du dépôt** : le cahier prévoit `services/` et `packages/`, le dépôt actuel a `cadia_api/`, `contracts/`, etc. Décision à demander à l'utilisateur avant toute migration.

## 3. Étapes

### Étape 0 — Remise en cohérence (court)
- [ ] Consigner les décisions de cadrage dans `docs/DECISIONS.md`.
- [ ] Corriger le bug validate/execute : la validation ne doit pas modifier l'état de l'Engine (la boîte n'est enregistrée qu'à l'exécution confirmée). Ajouter un test de non-régression `validate` puis `execute`.
- [ ] Remplacer les tests de concept des phases 3 à 7 par des tests réels, ou les supprimer.
- [ ] Ajouter `.gitattributes`, `.env.example`, CI (Ruff, typage, pytest, analyse de secrets).

### Étape 1 — Phase 0 : terminer le prototype Cadwork
Scripts fournis à l'utilisateur, exécutés par lui sur `TestPython.3d`, rapports renvoyés à l'agent.
- [ ] Marquage d'un élément (nom, attribut utilisateur, groupe) et recherche par marqueur.
- [ ] Les identifiants survivent-ils à l'enregistrement / réouverture ? (R6)
- [ ] Conventions : axes, unités, référence de section, sens des angles. (R4)
- [ ] Transport : comment Cadwork reçoit des commandes depuis l'extérieur sans se bloquer. Plan B : mode fichier / déclenchement manuel. (R1)
- [ ] Version et modules du Python embarqué. (R3)
- [ ] Inventaire des assemblages / usinages natifs. (R2)
- [ ] Ce qui peut être relu pour l'empreinte du modèle.
- [ ] Enregistrements de référence dans `tests/fixtures/cadwork_recordings/`.
- [ ] Mettre à jour `CADWORK_API.md` et `RISKS.md`, proposer le go/no-go.

### Étape 2 — Phase 1 : contrats, Engine, `FakeCadwork` fidèle
- [ ] Contrats : enveloppe de message, plan (`plan_id`, `plan_hash`, `base_snapshot_hash`, `hypotheses`, opérations, statut, approbation), opération (`idempotency_key`, statut), résultat, `schema_version`, codes d'erreur.
- [ ] Génération des schémas JSON puis des types TypeScript.
- [ ] Engine : validation complète (dimensions, NaN, collisions classées, doublons, limites de plan), tolérances 0,01 mm / 0,5 mm, OBB réelles.
- [ ] Unifier le contrat de couleur (`color_id` entier partout).
- [ ] `FakeCadwork` rejoue les enregistrements réels (erreurs et lenteurs comprises) ; tests de contrat exécutables contre le vrai Cadwork.
- [ ] Tests à base de propriétés (Hypothesis) et cas limites.
- **Critère** : un plan « une poutre » validé et exécuté sur `FakeCadwork` ; 0 plan invalide transmis.

### Étape 3 — Phase 2 : API locale, CadIA Core, Studio dans Tauri
- [ ] API : SQLAlchemy / Alembic (SQLite), `user_id` partout, jeton local, projets, conversations, plans, versions.
- [ ] CadIA Core : interface fournisseur, sorties structurées strictes, faible température, réessai limité, clarification, hypothèses visibles, confirmation des unités, quotas et budget, mode dégradé sans IA.
- [ ] Jeu d'évaluation `tests/evals/` : au moins 40 demandes en français ; seuil ≥ 90 % de plans conformes, 0 erreur d'unité non détectée.
- [ ] Studio (React/TS/Vite, Three.js) : conversation, plan avec hypothèses, formulaire de paramètres, aperçu 3D, états explicites, bandeau SIMULATION.
- [ ] Coque Tauri 2 : lancement et surveillance de l'API (sidecar), identité CadIA propre.
- **Critère** : « Crée une poutre de 8 mètres, section 200 × 400 » donne un plan validé, visible en 3D, modifiable et approuvable.

### Étape 4 — Phase 3 : intégration réelle (premier produit utilisable)
- [ ] Link : processus de session utilisateur, WebSocket sortant authentifié, appairage, `hello` avec versions et capacités.
- [ ] Plugin : bibliothèque standard seulement, validation minimale indépendante, écoute sur `127.0.0.1` avec jeton, marquage, idempotence.
- [ ] Approbation signée (HMAC) liée au `plan_hash`, expiration (15 min par défaut), rejet du rejeu, verrou d'exécution.
- [ ] Exécution par lots, arrêt entre deux lots, arrêt à la première erreur, `résultat_inconnu` puis réconciliation, annulation par marqueur.
- [ ] Empreinte du modèle, suspension si elle a changé.
- **Critère** : le scénario nominal et les 8 scénarios d'échec du §11 passent sur Cadwork 2026 réel.

### Étape 5 — Phases 4 à 7 (feu vert séparé pour chacune)
- **P4** : comptes, quotas, multi-appareils, `PRIVACY.md`, conditions d'utilisation, sauvegardes.
- **P5** : générateurs paramétriques (grille poteaux-poutres, ossature, plancher, toiture deux pans), un à la fois, tests chiffrés à la main.
- **P6** : assemblages et usinages, uniquement ce que la Phase 0 confirme ; avertissement « géométrie ≠ structure ».
- **P7** : installateur Windows signé, mises à jour authentifiées, supervision, documentation.

## 4. Informations à demander à l'utilisateur
1. Fournisseur IA et modèle (OpenAI ou autre).
2. Structure du dépôt : migrer vers `services/` + `packages/` ou garder l'existante.
3. Exécution des scripts Phase 0 dans Cadwork et renvoi des rapports.
4. Accord pour envoyer des descriptions de projets au fournisseur IA (§7.3).

## 5. Format de compte rendu attendu
Fichiers créés / modifiés, comment lancer, comment vérifier, ce qui reste à faire, et une section **« Non vérifié »**.
