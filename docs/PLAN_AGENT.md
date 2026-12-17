# Plan pour l'agent de développement — CadIA

À lire avec `AGENTS.md`, `STATE.md` (ou `docs/STATE.md`) et `CadIA_2026_Cahier_des_charges_v2.md` (le cahier prime, sauf règle de sécurité plus stricte).

## 1. Règles non négociables
1. **L'IA propose, le moteur métier valide, l'utilisateur approuve, Cadwork exécute.**
2. Ne jamais inventer une fonction CwAPI3D : toute fonction utilisée est d'abord consignée dans `docs/CADWORK_API.md` (signature, source doc/test, statut vérifié / non vérifié, version Cadwork).
3. Le LLM ne produit jamais de code exécuté et ne calcule pas la géométrie.
4. Approbation signée liée à un `plan_hash`, avec expiration ; tout changement du plan l'invalide.
5. Cadwork est la source de vérité : relecture avant planification sur l'existant, empreinte avant exécution.
6. Une opération n'est « réussie » qu'après confirmation de Cadwork. En cas de doute : `résultat_inconnu`, puis réconciliation par relecture.
7. `FakeCadwork` est signalé « SIMULATION » partout (code, journaux, interface).
8. Clés API côté serveur uniquement (`.env` ignoré par Git). Les données lues dans Cadwork sont non fiables (risque d'injection de prompt) et aucune donnée cliente identifiante n'est envoyée au fournisseur IA.
9. Pas d'`except Exception` qui masque une erreur. Erreurs typées avec codes (annexe D du cahier des charges).
10. **Une phase à la fois**, feu vert explicite de l'utilisateur avant la suivante. Chaque compte rendu comporte une section **« Non vérifié »**. Ne jamais dire que des tests passent sans les avoir exécutés.
11. Commiter et pousser sur `origin` (CadIA) après chaque modification, sans trailer de co-auteur.
12. Commande de test Python : `python -m pytest tests` (pas `pytest` seul).

## 2. Décisions de cadrage validées
- **Fournisseur IA** : interface unique `propose_plan(demande, contexte)`, **Gemini** en premier fournisseur réel, faux fournisseur déterministe pour les tests.
- **Interface utilisateur** : **100 % navigateur / Web (React/TypeScript/Vite)** jusqu'à la Phase 3 incluse ; **Tauri 2** uniquement en Phase 7, sans logique métier en Rust. Le frontend reste un client léger parlant uniquement à l'API locale (URL configurable).
- **Structure du dépôt** : gel de toute migration de dossiers pendant les Phases 0 et 1 (`cadia_api/`, `contracts/`, `cadia_engine/`, `fake_cadwork/`, `cadwork_plugin/`, `cadia_link/`, `apps/studio_web/`, `phase0/`). Réorganisation éventuelle vers `services/` + `packages/` uniquement après stabilisation (avant la Phase 2 ou 3) si un vrai gain est démontré.

## 3. Étapes

### Étape 0 — Remise en cohérence, vérification des tests et préparation Phase 0 (ARRÊT NET À LA FIN DE L'ÉTAPE 0)
- [x] Vérifier l'état du dépôt et exécuter `python -m pytest tests` pour obtenir les résultats de base.
- [x] Aligner `DECISIONS.md` et `STATE.md` avec les décisions validées (Gemini, Web jusqu'à la Phase 3 incluse, Tauri en Phase 7, structure gelée en Phases 0–1, nom CadIA).
- [x] Corriger le bug `validate/execute` : validation sans effet de bord; mémorisation seulement après confirmation d'exécution. Ajouter un test de non-régression.
- [x] Neutraliser les tests de concept trompeurs des phases 3 à 6.
- [x] Ajouter `.gitattributes`, `.env.example` et une CI minimale (Ruff, typage, `python -m pytest tests`, analyse de secrets).
- [x] Préparer scripts et fiches de la **Phase 0 (P0-01 à P0-12)** dans `phase0/`.
- [x] Exécuter les vérifications automatisées de l'Étape 0 et s'arrêter avant toute manipulation Cadwork.

### Étape 1 — Phase 0 : prototype Cadwork (Annexe A complète, P0-01 à P0-12)
**Close avec réserves le 13/12/2026**, sur décision de l'utilisateur. Les cases non cochées
représentent des limites ou livrables non entièrement démontrés, pas des essais relancés. Voir
`phase0/rapports/BILAN_PHASE_0.md`. Le démarrage de la Phase 1 en simulation a ensuite été autorisé.

Scripts fournis à l'utilisateur, exécutés par lui sur un fichier Cadwork 2025 de test vide (`TestPython.3d`), rapports renvoyés à l'agent :
- [ ] **P0-01** : Environnement (version Cadwork, version/chemin Python embarqué, modules stdlib disponibles).
- [ ] **P0-02** : Lancement, rechargement et logs d'un script/plugin dans Cadwork.
- [ ] **P0-03** : Lecture de la sélection, identifiants, propriétés géométriques/attributs, unités et repère.
- [ ] **P0-04** : Création d'une poutre rectangulaire et conventions (axes, largeur/hauteur, orientation, référence de section).
- [ ] **P0-05** : Marquage d'un élément (`cadia:<plan>:<op>`), persistance et recherche par marqueur.
- [ ] **P0-06** : Suppression par l'API et comportement de l'historique d'annulation (undo) Cadwork.
- [ ] **P0-07** : Stabilité des identifiants après enregistrement, fermeture, réouverture et changement de fichier.
- [x] **P0-08** : clos avec réserves à la demande de l'utilisateur ; mode automatique par fichiers pendant une fenêtre active retenu pour la suite. Durée, fermeture en cours d'opération et sécurité de production restent non vérifiées.
- [x] **P0-09** : clos avec réserves ; dimension nulle et deux appels avec IDs invalides observés, API sans document non vérifiée.
- [x] **P0-10** : clos avec réserve à la demande de l'utilisateur ; 100 créations, 100 lectures et une recherche observées, lecture de 1000 éléments distincts non mesurée.
- [x] **P0-11** : clos avec réserves à la demande de l'utilisateur ; noms inventoriés sans appel, signatures et effets en 2025 non vérifiés, inventaire non exhaustif.
- [x] **P0-12** : clos avec réserves à la demande de l'utilisateur ; informations publiques consultées, conditions commerciales et contact éditeur exclus, licences exactes en 2025 non établies.
- [ ] Enregistrements de référence dans `tests/fixtures/cadwork_recordings/` : extraits transcrits préparés, mais pas de journaux bruts complets ni de rejeu testé.
- [x] Mettre à jour `docs/CADWORK_API.md` et `docs/RISKS.md`, puis consigner la clôture avec réserves.

### Étape 2 — Phase 1 : contrats, Engine, `FakeCadwork` fidèle
- [ ] Contrats Pydantic versionnés : enveloppe de message, plan (`plan_id`, `plan_hash`, `base_snapshot_hash`, `hypotheses`, opérations, statut, approbation), opération (`idempotency_key`, statut), résultat, `schema_version`, codes d'erreur.
- [x] Génération du schéma JSON et des types TypeScript depuis les modèles Pydantic.
- [ ] Engine : validation complète (dimensions, NaN, collisions classées, doublons, limites de plan), tolérances 0,01 mm / 0,5 mm, OBB réelles.
- [x] Unifier le contrat de couleur (`color_id` entier facultatif) en simulation ; version
  majeure 2, sans conversion RGB ni garantie sur la palette réelle.
- [ ] `FakeCadwork` rejoue les enregistrements réels de Phase 0 (erreurs et lenteurs comprises) ; tests de contrat exécutables contre `FakeCadwork` et le vrai Cadwork.
- [ ] Tests à base de propriétés et cas limites (annexe E) : symétrie, translation et rotations
  3D sur plusieurs axes sont testées avec Hypothesis ; la couverture reste partielle.
- Performance en simulation : `python -m tests.benchmark_collision` mesure 500 validations
  dans deux configurations ; les six essais du 13/12/2026 étaient sous une seconde sur
  cette machine. Les performances dans d'autres configurations restent non démontrées.
- Implémenté en simulation : validation des géométries finies, OBB et contact à 0,5 mm,
  doublons, limites explicites, plan à une poutre et tests ciblés, y compris orientations
  proches et collision inclinée/verticale. Une section dépassant la longueur produit un
  avertissement non bloquant. Les champs d'approbation et de hash ne constituent pas encore
  des protections opérationnelles.
- **Critère** : un plan « une poutre » validé et exécuté sur `FakeCadwork` ; 0 plan invalide transmis.

#### Préparation de la clôture — protocole et comparaison limitée

La Phase 1 a été close avec réserves par l'utilisateur le 13/12/2026 ; la Phase 2 est
autorisée. Cette clôture ne démontre pas la fidélité générale de `FakeCadwork` ; aucune
installation, aucun lancement ni aucune modification
Cadwork ne doit avoir lieu sans accord explicite distinct. Le script source
`phase1/P1-01.py` est installé. Après un premier essai et un crash rapporté, l'utilisateur
confirme avoir rouvert et vérifié le document vide ainsi que sa sauvegarde distincte ; à sa
demande, la copie installée a été réactivée pour un nouvel essai. Une seconde sortie a été
transmise, puis la copie installée a été désactivée et vérifiée identique au dépôt. Après un
échec de sauvegarde et un crash rapportés, l'utilisateur confirme à nouveau le document rouvert
et vide ainsi que sa copie distincte intacte ; à sa demande, le script installé a été réactivé.
Après la troisième sortie transmise, il a été désactivé et vérifié identique au dépôt.
L'utilisateur confirme avoir rouvert le document et retrouvé la poutre avec de bonnes
coordonnées. Les résultats et leurs réserves sont résumés dans `phase1/rapports/P1-01.md`.
Le script ne vérifie ni l'identité ni la sauvegarde du document actif.
La réconciliation automatique et son intégration réelle restent en Phase 3.

**Référence en SIMULATION.** Exécuter `python -m pytest tests` et
`npm run typecheck:contracts`. Les tests du parcours API couvrent notamment une création
simulée et les refus d'une dimension nulle, d'une collision et d'un doublon avant appel à
`FakeCadwork`. Ces cas ne prouvent pas que tous les plans invalides sont refusés.
Les cinq extraits Phase 0 sont des transcriptions partielles, pas un rejeu testé.
Le cas synthétique ci-dessous est également couvert par un test de **SIMULATION**, sans
définition de matériau ni couleur ; les valeurs simulées ne sont pas des mesures Cadwork.

**Proposition d'essai réel, après accord distinct :**
1. L'utilisateur choisit lui-même un document de test dédié, sans données client, et confirme
   sa version Cadwork, son état initial et les autorisations nécessaires. Ne pas utiliser ou
   modifier ses fichiers existants, installations, sauvegardes ou témoins sans accord explicite.
   Une sauvegarde de contrôle et son emplacement sont à choisir et vérifier par l'utilisateur.
2. Définir un cas synthétique unique : poutre de largeur `200 mm`, hauteur `400 mm`, de
   `p1=(0, 0, 0)` à `p2=(0, 3000, 0)`, avec `p3=(0, 0, 100)` ; aucun changement de couleur
   ou matériau n'est demandé. Valider d'abord ce cas et enregistrer le résultat **SIMULATION**.
   Ne pas répéter les mesures X et Z de la variante d'orientation P0-04.
3. Si l'utilisateur approuve séparément la création réelle et son moyen de lancement, créer
   une seule poutre dans le document dédié, puis relever l'identifiant retourné, les messages
   natifs et les valeurs relues : largeur, hauteur, longueur, P1 et axe longitudinal. N'utiliser
   que les fonctions et signatures recensées dans `CADWORK_API.md` ; ne pas supposer que la
   lecture d'un GUID est sans effet. Ne pas effacer l'élément ni le document automatiquement.
4. Comparer les dimensions relues à `200`, `400` et `3000 mm`, ainsi que P1 à l'origine, avec
   une tolérance de projet de `0,01 mm` ; comparer l'axe relu au sens `+Y` et conserver les
   valeurs brutes pour examen. Cette tolérance est une convention de projet, pas une propriété
   Cadwork démontrée. La forme exacte de l'orientation de section reste à interpréter avec
   l'utilisateur ; aucun matériau, RGB, identifiant ou GUID identique n'est exigé.
5. Conserver localement les résultats bruts et leur provenance ; ne partager que les éléments
   synthétiques et journaux relus et anonymisés par l'utilisateur. En cas d'erreur, de résultat
   incohérent ou d'incertitude, arrêter et rendre compte sans relancer ni supprimer. Tout
   nettoyage exige une autorisation distincte. Un écart doit être expliqué ou rester une réserve :
   notamment, CadIA refuse volontairement des dimensions nulles avant appel Cadwork.

Le résultat ne caractérise que ce cas, cette installation et cette version. Il ne prouve
ni la fidélité générale du simulateur, ni la persistance des marqueurs, ni la réconciliation.
La comparaison automatisée entre adaptateurs et les scénarios de coupure restent à concevoir ;
les essais invalides ou destructifs ne sont pas inclus. L'utilisateur a accepté ces réserves
pour clore la Phase 1 ; les cases non cochées ci-dessus restent des travaux non accomplis.

### Étape 3 — Phase 2 : API locale, CadIA Core (Gemini), Studio Web
- [x] API locale : SQLAlchemy/Alembic SQLite, `user_id`, projets et conversations locales.
- [x] CadIA Core : interface fournisseur, fournisseur déterministe, fournisseur Gemini réel, sorties structurées, clarification, hypothèses, streaming, quotas et réessai limité.
- [x] Streaming : SSE local `/api/chat/stream`, fragments Gemini vérifiés et résultat final revalidé.
- [x] Quotas locaux : appels, jetons, budget estimatif et RPM persistés; réponse `E_QUOTA_EXCEEDED`.
- [x] Persistance locale complète : projets, conversations, plans, messages et usage IA.
- [x] Approbation locale : HMAC lié au hash, expiration, rejet du plan modifié et du rejeu.
- [x] E2E Chromium : proposition, modification, approbation, exécution simulée et aperçu.
- [x] Jeu d'évaluation `tests/evals/` : 40 demandes distinctes en français, avec séparation nominal/hors périmètre/clarification.
- [x] Studio Web (React/TS/Vite/Three.js) : conversation, plan, hypothèses, formulaire léger, aperçu 3D, états explicites et bandeau SIMULATION.
- **Critère** : « Crée une poutre de 8 mètres, section 200 × 400 » donne un plan validé, visible en 3D, modifiable et approuvable, avec le jeu d'évaluation au seuil.

### Étape 4 — Phase 3 : intégration réelle (premier produit utilisable)
- [x] Protocole local Link : appairage jeton, `hello`, versions (`2025` requis) et capacités.
- [x] Plugin local : validation standard, liste blanche, limite de payload, approbation, expiration, marquage libre (`E_MARKER_FAILED`) et idempotence par relecture.
- [x] Lots locaux simulés : verrou par projet, idempotence persistante, arrêt à la première erreur, réconciliation par marqueur et annulation sécurisée (`E_ROLLBACK_PARTIAL` si pièce déplacée).
- [x] Empreinte du modèle (`read_snapshot`, arrondi `0,01 mm` sans lecture GUID), suspension si elle a changé (`E_MODEL_CHANGED`) — vérifiée en **SIMULATION** avec les 8 scénarios d'échec du §11 (`tests/test_phase3.py`).
- [x] Validation réelle dans Cadwork 2025 via `CADIA_LAUNCHER` du parcours Plugin complet (`P3-05` : `SNAPSHOT`, `CREER_MARQUER_IDEMPOTENT`, `ANNULER_MARQUEUR` — voir `phase3/rapports/P3-05.md`).
- [x] Essai réel de bout en bout depuis Studio Web via le pont temps réel `phase3/P3-06.py` : création, marquage, relecture, `E_ROLLBACK_PARTIAL` sur poutre déplacée et annulation confirmés dans Cadwork 2025 (`phase3/rapports/P3-06.md`).
- [x] Levée réelle des réserves Phase 3 (`phase3/rapports/P3-07.md`) : lecture du fichier `.3d` actif (`E_DOCUMENT_MISMATCH`), jeton partagé Link↔Plugin (`E_LINK_NOT_PAIRED`), `E_APPROVAL_EXPIRED`, `E_PLAN_HASH_MISMATCH`, `E_MODEL_CHANGED`, réconciliation réelle par marqueur (`reconcile_plan`), lots multi-opérations avec arrêt et CLI `python -m cadia_link`.
- [x] **Clôture officielle de la Phase 3 (Jalon J3) approuvée par l'utilisateur le 17/12/2026.**
- [x] P3-01 à P3-04 réels clos (création/relecture unique, transport fichier lecture seule et création, relecture après réouverture) + `P3-LAUNCHER` opérationnel.
- **Critère** : le scénario nominal et les 8 scénarios d'échec du §11 passent sur Cadwork 2025 réel (interface toujours en mode Web).

### Étape 5 — Phases 4 à 7 (feu vert séparé pour chacune)
- **P4** : comptes, cloud (UE), quotas, multi-appareils, PWA, `PRIVACY.md`, conditions d'utilisation, sauvegardes.
- **P5** : générateurs paramétriques (grille poteaux-poutres, ossature, plancher, toiture deux pans), un à la fois, tests chiffrés à la main.
- **P6** : assemblages et usinages, uniquement ce que la Phase 0 confirme ; avertissement visible « géométrie ≠ structure ».
- **P7** : coque desktop **Tauri 2** (sidecar API + Studio), installateur Windows signé, mises à jour authentifiées, supervision, documentation.

## 4. Informations déjà tranchées / à surveiller
- **Tranché (10/12/2026)** : Gemini en premier fournisseur IA ; 100 % Web/React jusqu'à la Phase 3 incluse puis Tauri 2 en Phase 7 ; gel de la migration de dossiers pendant Phases 0–1 ; nom CadIA validé ; couverture `P0-01` à `P0-12`; commit/push sans trailer de co-auteur.
- **Tranché (16/12/2026) — Lanceur d'essais Cadwork (`CADIA_LAUNCHER`)** : le lanceur persistant est installé et validé sous `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py` (voir `phase3/README.md` et `phase3/rapports/P3-LAUNCHER.md`). Pour tout nouvel essai `P0-XX` ou `P3-XX`, créer/modifier uniquement le script dans `phase0/` ou `phase3/` du dépôt (avec barrière `CONFIRMATION = ""` par défaut) sans installer de nouveau dossier dans `API.x64` ; après accord explicite de l'utilisateur pour activer l'essai, l'utilisateur clique sur `CADIA_LAUNCHER` (*Fenêtre → Plugins utilisateurs*), sélectionne `P3-XX` dans la liste et clique sur `Lancer le test`. Consulter `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.log` pour vérifier l'exécution, puis remettre `CONFIRMATION = ""`.
- **À surveiller** : vérifications d'antériorités et licences avant diffusion publique ; règles de minimisation des données envoyées à Gemini (`docs/PRIVACY.md`) ; maintenir `phase3/CADIA_TEST_LAUNCHER.py` et `phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py` strictement identiques (vérifié par `tests/test_test_launcher.py`).

## 5. Format de compte rendu attendu
1. Fichiers créés / modifiés
2. Commandes lancées et résultats exacts (y compris vérification des tests)
3. Comment lancer et vérifier manuellement
4. Ce qui reste à faire
5. Section **« Non vérifié »** (obligatoire)