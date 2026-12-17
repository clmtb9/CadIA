# État d'avancement du projet (STATE)

Dernière mise à jour : 17/12/2026.

## Phase actuelle : Phase 4 implémentée en local (en attente de validation utilisateur)

Feu vert Phase 4 donné le 17/12/2026 (périmètre sans frais cloud). Tout est vérifié en local/SIMULATION ;
**aucun déploiement cloud, aucun hébergeur, aucun nouvel essai Cadwork réel** dans ce lot.

### Phase 4 — réalisé (voir `tests/test_phase4.py`)

- **Comptes** : inscription/connexion/déconnexion (`/api/auth/*`), mot de passe `scrypt`, sessions
  à jeton haché (expiration 24 h, révocation), quotas par compte, mode strict `CADIA_AUTH_REQUIRED=true`
  (refuse anonyme et jetons de démo). Migration Alembic `20261217_0005` (montée et descente testées).
- **Multi-appareils Link** : appairage par compte, liste, rotation et révocation (`/api/link/devices*`),
  `heartbeat` avec détection de dérive d'horloge (> 60 s), file SQLite locale Link (identité, résultats
  non acquittés, journal), reconnexion à temporisation croissante (`compute_backoff_seconds`), long-polling
  HTTPS (`wait_ms` ≤ 2 s), proxy configurable, `correlation_id` de bout en bout.
- **Confidentialité** : masquage anti-PII avant appel IA, export/import JSON `4.0.0` avec SHA-256,
  suppression de projet et de compte avec confirmation, purge de conservation, diagnostic expurgé,
  journal d'audit des approbations.
- **Studio** : PWA (manifeste, service worker sans cache d'API), brouillons `IndexedDB`, bandeau hors ligne,
  panneau compte/appareils/sauvegarde, conditions d'utilisation à accepter.
- Docs : `PRIVACY.md` réécrit, `TERMS.md` provisoire.

### Non vérifié / hors périmètre Phase 4

- Aucun hébergement cloud, TLS réel, PostgreSQL ni WebSocket ; la file de jobs Link reste **en mémoire**
  côté API (perdue au redémarrage).
- Le jeton d'appareil Link↔Plugin local reste distinct de l'appairage par compte.
- Le masquage anti-PII est à base de motifs (un nom propre sans étiquette passe).
- La purge de conservation est manuelle (pas de tâche planifiée).
- Pas d'e-mail de vérification, de réinitialisation de mot de passe ni de limitation des tentatives de connexion.
- Jeton de session conservé dans `localStorage` (exposé en cas de XSS) ; PWA non testée à l'installation réelle.
- `CONDITIONS` juridiques et contrat de traitement IA non relus (R13, R15).
- Playwright : 2 tests Chromium passés le 17/12/2026 (parcours poutre + compte/appairage/révocation/brouillon
  `IndexedDB`). L'installation réelle de la PWA n'est pas testée.

## Phase précédente : Phase 3 close (Jalon J3 atteint le 17/12/2026)

### Phase 3 — protocole local au 14/12/2026

- CadIA Link utilise urllib standard et vérifie l'appairage, le jeton, `hello`, les versions et les capacités.
- Les endpoints `/api/link/pair` et `/api/link/hello` sont vérifiés en HTTP local.
- Le Plugin utilise uniquement la bibliothèque standard, applique une taille maximale, une liste blanche
  d'actions et vérifie l'approbation/`idempotency_key` avant tout adaptateur.
- Aucun adaptateur Cadwork réel n'est installé, activé ou appelé. Toute réponse de création reste
  `E_CADWORK_NOT_CONNECTED` ou `SIMULATION` tant que l'accord réel n'est pas donné.
- Lots locaux persistants vérifiés : verrou par projet `E_EXECUTION_LOCKED`, idempotence
  `E_PLAN_REPLAYED`, arrêt à la première erreur, résultat inconnu et réconciliation simulée.
- Lot Phase 3 du 16/12/2026 (vérifié en **SIMULATION** locale, sans modification non autorisée de Cadwork) :
  - `FakeCadwork` (`SIMULATION`) et `RealCadwork` exposent les fonctions de relecture géométrique et
    d'attributs utilisateur vérifiées dans `docs/CADWORK_API.md`.
  - Le Plugin standard (`cadwork_plugin/src/plugin.py`, v`0.3.0`) implémente l'empreinte du modèle en
    lecture seule sans lecture de GUID (`read_snapshot` / `compute_model_snapshot`), le refus de
    modèle modifié (`E_MODEL_CHANGED`), l'idempotence par marqueur (`cadia:<plan>:<op>`) vérifiant
    d'abord que l'attribut utilisateur est libre (`E_MARKER_FAILED`), la réconciliation par relecture
    (`reconcile_plan`), et l'annulation confirmée (`rollback_plan`) refusant toute suppression
    silencieuse si la pièce a été déplacée ou modifiée à la main (`E_ROLLBACK_PARTIAL`).
  - L'API locale (`/api/cadwork/snapshot`, `/api/plans/{id}/batch`, `/api/executions/{id}/reconcile`,
    `/api/plans/{id}/rollback`) et `CadIALink` (`FilePluginTransport` à écritures atomiques `.tmp`)
    couvrent le parcours nominal et les **8 scénarios d'échec obligatoires de la section 11** en
    **SIMULATION** (`tests/test_phase3.py`).
  - **P3-05 réel validé le 16/12/2026 dans Cadwork 2025 build 533 via `CADIA_LAUNCHER`** (voir
    [P3-05.md](../phase3/rapports/P3-05.md)) :
    1) `SNAPSHOT` en lecture seule confirmé (`sha256:a91d7cc1...`, `element_count: 0`) ;
    2) blocage préventif vérifié lorsque `414771525` était présent ;
    3) `CREER_MARQUER_IDEMPOTENT` confirmé en `149 ms` : création de `414771542` (`200 × 400 × 3000 mm`),
       marqueur `cadia:p3-05:op-1` relu dans l'attribut 2, puis rejeu retournant
       `reconciled_existing: true` sans aucun doublon (`element_count: 1`) ;
    4) `ANNULER_MARQUEUR` (`rollback_plan`) confirmé en `53 ms` : suppression de `414771542` et
       retour à `sha256:a91d7cc1...`, avec disparition visuelle confirmée par l'utilisateur dès
       mouvement de la vue 3D (`visualization_controller.refresh()` ajouté ensuite dans
       `CADWORK_API.md` et `RealCadwork`, statut non vérifié).
    `phase3/P3-05.py` a été remis à `CONFIRMATION = ""`.
  - **P3-06 réel validé le 16/12/2026 : parcours nominal complet Studio Web → API → `P3-06` → Cadwork 2025**
    (voir [P3-06.md](../phase3/rapports/P3-06.md)) :
    - Depuis le navigateur (`http://127.0.0.1:5173`), proposition de la poutre `200 × 400 × 8000 mm`,
      lecture de l'empreinte initiale (`sha256:a91d7cc1...`), approbation HMAC et exécution réelle
      dans Cadwork 2025 (`pid=13412`) : création et relecture de l'ID `414771543` (GUID
      `{6D4D204B-2C66-478B-91A7-F03A428CA374}`, marqueur
      `cadia:plan-f26ddf10-08cf-43e3-aaf0-d3a353736794:op:1`, `visualization_controller.refresh()`),
      puis annulation confirmée depuis Studio Web supprimant `414771543` et revenant à l'empreinte
      vide `sha256:a91d7cc1...`, suivie de l'arrêt propre du pont (`status: "stopped"`).
    - **P3-07 réel validé le 17/12/2026 : levée complète des réserves du périmètre Phase 3**
      (voir [P3-07.md](../phase3/rapports/P3-07.md)) :
      - `utility_controller.get_3d_file_name()`, `get_3d_file_path()` et `check_autostart()` vérifiés
        en réel dans Cadwork 2025 build 533 (`TestPython.3d`).
      - Refus préventifs réels confirmés dans Cadwork (`0` pièce créée) : `E_LINK_NOT_PAIRED`,
        `E_DOCUMENT_MISMATCH`, `E_APPROVAL_EXPIRED`, `E_PLAN_HASH_MISMATCH`, `E_MODEL_CHANGED`.
      - Cycle réel `execute_plan` (`ID=414774370`) → `reconcile_plan` par marqueur (`reconciled: true`)
        → `rollback_plan` (`element_count: 0`) confirmé, complétant en réel l'ensemble des exigences
        du §11 de la Phase 3 (`P3-05`, `P3-06`, `P3-07`). `phase3/P3-07.py` remis à `CONFIRMATION = ""`.
- P3-02 réel confirmé en lecture seule : le fichier de demande a été traité dans Cadwork 2025
  build 533 et une réponse JSON a été écrite avec l'ID identifiable `414771525`.
  Aucun élément n'a été créé ou supprimé. Le transport durable reste non démontré.
- P3-03 réel confirmé en création/relecture unique : ID `414782845`, IDs identifiables
  `[414782845]`, dimensions `200 × 400 × 3000 mm`, P1 nul. Aucun marquage ni nettoyage.
- P3-04 réel après sauvegarde/réouverture : ID `414782845`, dimensions/P1/XL inchangés,
  GUID `{4871EA41-074A-4A00-9E27-B8E813C31DD9}`. La pièce peut avoir été recréée avant P3-04;
  le changement de GUID ne démontre pas à lui seul une instabilité générale.

### Premier résultat réel P3-01

- P3-01 a créé une poutre dans `TestPython.3d` et relu l'ID `414782845`, le GUID
  `{2EE2714F-2DDA-403E-84EA-4D504F6262C5}`, 200 x 400 x 3000 mm, P1 nul et XL +Y.
- La pièce n'a été ni supprimée ni enregistrée automatiquement; la copie P3-01 installée
  a été désactivée après réception du résultat.
- Ce résultat ne démontre pas encore Link/Plugin, le transport réel, l'annulation ou
  la réconciliation; le transport reste soumis à accord/essai distinct.
- Préparation Phase 3 : transport local par fichiers et file API Link testés, avec idempotence,
  limites de payload, acquittement synthétique et `E_RESULT_UNKNOWN`. Aucun mécanisme n'est installé
  ou lancé dans Cadwork; aucun transport réel n'est déclaré opérationnel.
- Lanceur Tkinter Phase 3 préparé : [CADIA_TEST_LAUNCHER.py](../phase3/CADIA_TEST_LAUNCHER.py)
  découvre P0/P3 toutes les 2 secondes et relance le fichier sélectionné sans recharger Cadwork.
  Son lancement réel dans Cadwork reste soumis à accord distinct.
- P3-LAUNCHER réparé et vérifié dans Cadwork 2025 build 533 le 16/12/2026 : après le crash du
  14/12/2026 causé par `CADIA_LAUNCHER\CADIA_TEST_LAUNCHER.py` (non conforme à la règle
  `API.x64\<Nom>\<Nom>.py`), l'installation autorisée de
  `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py` (identique par SHA-256 à
  [CADIA_LAUNCHER.py](../phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py) et
  [CADIA_TEST_LAUNCHER.py](../phase3/CADIA_TEST_LAUNCHER.py)) a d'abord réussi en mode
  `DIAGNOSTIC_SANS_TK` (`174 ms`, 17 tests découverts), puis ouvert la fenêtre `CadIA - Lanceur de tests`
  dans le même processus Cadwork (`pid=13412`), exécuté `phase0/P0-01.py` (`code=0`, `319 ms`) avec
  rotation de la vue 3D pendant l'ouverture confirmée par l'utilisateur, puis fermé proprement la
  fenêtre (`ETAPE 6` et `ETAPE 7`) après plus de 4 minutes d'ouverture.
  Pour les prochains essais `P0-XX`/`P3-XX`, les agents doivent suivre [phase3/README.md](../phase3/README.md)
  et la règle 14 de `AGENTS.md` (utiliser `CADIA_LAUNCHER` sur les fichiers du dépôt sans installer de
  nouveau plugin dans `API.x64`, en conservant `CONFIRMATION = ""` par défaut et l'accord préalable).
  Voir [P3-LAUNCHER.md](../phase3/rapports/P3-LAUNCHER.md) pour le journal et les réserves.

### Clôture proposée au 14/12/2026

- Phase 2 close avec réserves sur les services externes et l’intégration Cadwork réelle.
- Le parcours nominal est disponible en local : demande, plan, modification, validation,
  approbation locale et aperçu 3D, tous explicitement en **SIMULATION**.
- Le jeu d'évaluation contient 40 cas distincts et vérifie automatiquement le seuil de 90 %.
- Gemini réel a été appelé avec succès avec `gemini-3.5-flash-lite`; un appel 503 a été suivi
  de la reprise après réessai limité. Streaming SSE vérifié côté fournisseur/API; Playwright E2E,
  quotas et budgets sont vérifiés en local.

### Avancement au 14/12/2026

- CadIA Core existe avec une interface fournisseur, un fournisseur déterministe testable et un
  fournisseur Gemini REST servant uniquement depuis une clé serveur `GEMINI_API_KEY`.
- `/api/chat` utilise désormais Core pour proposer une poutre, demander une clarification ou
  signaler une indisponibilité IA. Le parcours reste en **SIMULATION**.
- SQLite, SQLAlchemy et Alembic sont ajoutés pour les projets et conversations locaux.
  L'initialisation et les migrations sont vérifiables sans Cadwork réel.
- Studio Web React/TypeScript/Vite existe avec conversation, plan, hypothèses, statut
  `SIMULATION` et aperçu 3D Three.js simplifié.
- Le jeu d'évaluation contient 40 demandes distinctes couvrant les cas nominal, hors périmètre
  et les informations insuffisantes.
- Gemini réel a été appelé avec succès dans cette session sur une demande synthétique avec
  `gemini-3.5-flash-lite`. Une réponse 503 a confirmé le déclenchement du réessai limité.
  Le flux `streamGenerateContent` SSE a été vérifié avec 8 fragments JSON cumulés pour une même demande.
  Le Studio n'envoie aucun modèle 3D brut ni donnée d'identité au fournisseur; le contexte transmis
  reste limité au projet et au mode.

### Vérifié pour la Phase 2

- Fournisseur Gemini réel vérifié avec `gemini-3.5-flash-lite`, sortie structurée et réessais HTTP.
- Streaming SSE vérifié côté fournisseur, API locale et Studio.
- Quotas locaux vérifiés : appels mensuels, jetons mensuels, budget estimatif et RPM.
- Persistance des projets, conversations, plans et consommation IA dans SQLite/Alembic.
- Playwright Chromium vérifié pour la proposition, modification, approbation et exécution simulée.
- 324 tests exécutés avec succès dans le dernier bilan complet avant la relance finale.

### Non vérifié pour la Phase 2

- Latence répétée, coût réel fournisseur et disponibilité prolongée de Gemini.
- Isolation multi-utilisateurs/production : le mode local reste limité.
- HMAC local uniquement : signature cryptographique réelle, clés rotatives et authentification
  de production réservées à la Phase 3.
- E2E avec le vrai Cadwork, transport réseau réel et exécution confirmée : réservés à la Phase 3.
L'Étape 0 de `PLAN_AGENT.md` a préparé les rapports et scripts `P0-01` à `P0-12`.
L'utilisateur a approuvé la clôture de la Phase 0 le 13/12/2026 avec les réserves du bilan.
La Phase 1 a été autorisée en simulation pour les contrats, la validation d'une poutre et
`FakeCadwork`. L'utilisateur a ensuite autorisé un essai Cadwork limité, puis approuvé sa
clôture avec réserves le 13/12/2026 et autorisé la Phase 2. Cette clôture ne démontre ni la
fidélité générale ni la sûreté d'exécution réelle ; les plantages restent inexpliqués.
Les résultats sont consignés dans `phase0/rapports/` et `phase1/rapports/P1-01.md`.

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
- P0-01 : environnement confirmé. P0-02 : lancement et rechargement confirmés, autres cas
  en attente. P0-03 : lectures observées sur la pièce P0-05 et sur les trois barres de P0-04.
- P0-04 : trois appels ont retourné les IDs X `414780019`, Y `414780018` et Z `414780017`,
  retrouvés parmi les éléments identifiables; `CADIA_TEST` a été relu immédiatement dans
  l'attribut 2 pour chacun. Trois captures de propriétés affichent 200 × 400 × 3000 mm et
  `CADIA_TEST`; l'utilisateur confirme trois pièces distinctes, sans correspondance des fiches
  aux axes. Des vues supplémentaires montrent les trois barres sélectionnées, apparemment
  parallèles aux axes globaux X, Y et Z. La lecture P0-03 confirme l'ID `414780018` et l'axe
  de longueur `(0, 1, 0)` pour la première barre, correspondant au cas Y; elle confirme l'ID
  `414780019` et l'axe `(1, 0, 0)` pour la deuxième, correspondant au cas X; elle confirme l'ID
  `414780017` et l'axe `(0, 0, 1)` pour la barre verticale, correspondant au cas Z. Les fiches
  indiquent `Verre` : le script ne définit pas de matériau et l'origine de cette valeur reste inconnue.
  Un premier point au pied apparent de la barre verticale affiche `(1200, 100, 0)` mm; l'utilisateur
  indique avoir cliqué sur le coin, mais l'accrochage exact reste à confirmer à cause d'une superposition.
  Quatre captures de coins du haut affichent `(1200, 100, 3000)`, `(800, -100, 3000)`,
  `(1200, -100, 3000)` et `(800, 100, 3000)` mm. Après demande du milieu de deux coins opposés,
  une capture affiche `(1000, 0, 3000)` mm. C'est compatible avec un axe centré au sommet de cette
  barre, sans prouver les arêtes au pied. Sur l'extrémité de la barre X, une mesure du milieu
  affiche `(3000, 0, 0)` mm; sur celle de la barre Y, `(0, 4000, 0)` mm. Ces mesures sont
  compatibles avec un axe centré à une extrémité de chacune. Sur l'autre extrémité de Y,
  l'utilisateur confirme la mesure par `Point milieu` : `(0, 1000, 0)` mm. Ses arêtes mesurées
  affichent 200 mm (DX -200, DY 0, DZ 0) et 400 mm (DX 0, DY 0, DZ 400).
  Les arêtes de l'autre extrémité de X affichent 200 mm (DX 0, DY -200, DZ 0) et 400 mm
  (DX 0, DY 0, DZ -400); une première capture indique `(0, -100, -200)` mm au coin visible.
  Après demande du milieu de deux coins opposés, une capture affiche `(0, 0, 0)` mm, le premier
  point fourni au cas X. Au pied de Z, une capture affiche `(1000, 0, 0)` mm, le premier point
  fourni au cas Z; l'utilisateur confirme la mesure par `Point milieu` entre deux coins opposés.
  Les deux extrémités de chaque barre sont ainsi compatibles avec un axe centré dans cet essai.
  Au pied de Z, les arêtes affichent 200 mm (DX 0, DY 200, DZ 0) et 400 mm (DX -400, DY 0, DZ 0).
  Les mesures directes de la face Y affichent 200 mm pour l'arête supérieure (DX -200, DY 0,
  DZ 0) et 400 mm pour l'arête verticale (DX 0, DY 0, DZ -400). Celles de la face X affichent
  200 mm (DX 0, DY 200, DZ 0) et 400 mm (DX 0, DY 0, DZ -400). Sur le dessus de la barre Z,
  les mesures affichent 400 mm (DX 400, DY 0, DZ 0) et 200 mm (DX 0, DY 200, DZ 0).
  Après enregistrement, fermeture et réouverture confirmés par l'utilisateur, trois captures montrent
  `CADIA_TEST` dans l'attribut 2; l'utilisateur confirme avoir contrôlé les trois barres différentes
  une par une. Les IDs ne sont pas visibles; les deux premières captures ne montrent pas clairement
  la barre sélectionnée.
  Variante `ORIENTATION` : après un premier lancement bloqué et réactivation autorisée, les trois
  appels ont retourné X `414786274`, Y `414786273`, Z `414786272`; le script les a retrouvés et
  a relu `CADIA_TEST` immédiatement pour chacun. Une vue montre trois barres; deux captures de
  mesure affichent 400 mm (DX -400, DY 0, DZ 0) et 200 mm (DX 0, DY 0, DZ -200) sur une face,
  puis une capture de coordonnées affiche `(0, 4000, 0)` mm; l'utilisateur confirme une mesure
  par `Point milieu` entre deux coins opposés.
  L'utilisateur précise qu'il s'agit de la barre Y bleue, après avoir d'abord indiqué X rouge;
  P0-03 confirme l'ID `414786273`, les dimensions 200 × 400 × 3000 mm, P1 `(0, 1000, 0)`,
  XL `(0, 1, 0)`, YL `(0, 0, 1)` et ZL `(1, 0, 0)`. Les arêtes observées sont cohérentes avec
  ces axes et inversées par rapport à la face Y mesurée en référence.
  À l'autre extrémité de Y, les captures affichent 400 mm (DX 400, DY 0, DZ 0) et 200 mm
  (DX 0, DY 0, DZ -200); le milieu confirmé par l'utilisateur est `(0, 1000, 0)` mm.
  Une nouvelle sortie P0-03 indique le même ID. Les deux extrémités sont compatibles avec
  un axe centré dans cet essai.
  L'utilisateur demande de ne pas répéter les mesures sur X et Z et confirme que leurs dimensions
  et orientations sont bonnes; aucune mesure détaillée ni lecture d'axes de ces deux barres n'a
  été transmise. La persistance des marqueurs de la variante après réouverture n'est pas testée.
  La copie installée a été remise à `CONFIRMATION = ""`
  et `ESSAI = "REFERENCE"`, puis vérifiée identique au dépôt le 10/12/2026.
- P0-05 : marqueur retrouvé sur une pièce après sauvegarde et réouverture; exhaustivité de la
  recherche et stabilité générale des IDs non démontrées. Usage de l'attribut 2 en production
  non décidé. Le fichier P0-05 contient une pièce et n'est pas vide.
- P0-06 : après confirmation d'un nouveau fichier vide et d'une sauvegarde séparée, l'appel de
  suppression de l'ID créé `414786275` est retourné sans erreur; l'utilisateur a d'abord indiqué
  que la pièce était visible, puis corrigé : elle avait disparu. L'ID n'a pas été relu après
  suppression. L'utilisateur rapporte un Ctrl+Z sans changement visible, sans certitude, et
  demande un nouvel essai. Dans le même fichier confirmé vide et sauvegardé, la création puis
  suppression de l'ID `414786276` ont été demandées; l'utilisateur rapporte que la pièce est
  apparue puis a disparu. L'ID n'a pas été relu après suppression. La copie installée a de nouveau
  été bloquée et vérifiée identique au dépôt. Après un premier puis un deuxième Ctrl+Z pour ce
  second essai, l'utilisateur ne constate aucun changement visible; l'historique contient aussi
  les opérations du premier. Leur cible exacte et le regroupement des opérations ne sont pas prouvés.
- P0-07 : dans une copie de travail et avec une sauvegarde distincte confirmées par l'utilisateur,
  P0-03 a lu l'ID `414780018` avant et après redémarrage. Le premier lancement P0-07 sur la
  pièce sélectionnée a retourné le GUID `{0A666394-5B44-4C21-9FA4-721AE5DE9C37}` avant la
  prochaine sauvegarde. Cet appel peut enregistrer un GUID absent; on ignore s'il existait déjà.
  Après enregistrement, fermeture/réouverture et ouverture d'un autre fichier suivie d'un retour,
  étapes confirmées par l'utilisateur, les nouvelles lectures retournent le même ID et le même GUID.
  Résultat limité à cette pièce; stabilité générale non démontrée. La copie installée a été remise
  à `ELEMENT_ID = 0` et vérifiée identique au dépôt.
- P0-08 : hors Cadwork, un test avec Python de développement 3.12.3 a vérifié l'échange local
  et un fichier temporaire; latence affichée `11,704 ms` pour un seul essai. Cela ne teste ni
  le Python embarqué ni une communication entre processus. L'installation a échoué sur le lecteur
  E:; Windows signalait `Warning` et `Full Repair Needed`. Le dossier P0-08 était absent; une deuxième
  tentative demandée par l'utilisateur a échoué avec la même erreur. Lors d'une nouvelle tentative,
  Windows indique `Healthy` et `OK`. Un fichier binaire de 64 Ko occupait l'emplacement P0-08;
  après autorisation explicite, il a été supprimé et le script installé, puis vérifié identique au
  dépôt. Aucune réparation n'a été effectuée ici; l'origine du fichier et du changement d'état est inconnue.
  Dans Cadwork, un échange socket et un fichier temporaire ont fonctionné dans le même processus;
  la latence affichée était `97,497 ms` pour un essai. Une variante a ensuite échangé avec un
  processus Python enfant distinct : temps total affiché `259,058 ms`, démarrage compris. La copie
  installée est revenue en mode `LOCAL`, identique au dépôt. Lors d'un nouvel essai avec cinq
  secondes d'attente et échange réussi en `5196,555 ms`, l'utilisateur indique que la vue ne
  pivotait pas et que tout s'est figé; il confirme que Cadwork est redevenu réactif après le test.
  La copie installée a de nouveau été remise aux réglages par défaut, identique au dépôt. Un
  processus autonome tel que Link, les appels de contrôleurs depuis un autre thread et la fluidité
  avec d'autres mécanismes restent non vérifiés.
  Variante `THREAD` : le script a annoncé le lancement et sa fin; l'utilisateur rapporte avoir
  tourné la vue sans gel. Le fichier temporaire était encore en attente après cinq secondes :
  la fin du fil n'est pas confirmée et la cause est inconnue. Aucun contrôleur Cadwork ni
  transport n'était testé. La copie installée a été remise en mode `LOCAL`, identique au dépôt.
  Au second essai, le démarrage du fil a été confirmé et l'utilisateur indique avoir pu tourner
  la vue; après cinq secondes, le fichier indiquait encore `DÉMARRÉ`. La fin du fil et la cause
  restent inconnues; aucun contrôleur ni transport n'était testé. La copie installée a été remise
  en mode `LOCAL` et vérifiée identique au dépôt.
- P0-08, variante `FICHIER` du 13/12/2026 : après préparation d'une demande par un processus
  externe, l'utilisateur a lancé P0-08 dans Cadwork et indique que Cadwork est resté actif.
  Le script rapporte une lecture et une écriture en `1,967 ms` pour cet unique essai; le temps
  d'attente du lancement manuel n'est pas compris. Un autre processus externe a vérifié la réponse
  et son identifiant. Aucun contrôleur Cadwork, fil séparé ni transport automatique n'a été testé.
  La copie installée a été remise en mode `LOCAL` et vérifiée identique au dépôt par empreinte.
- P0-08, variante `FICHIER_LECTURE` du 13/12/2026 : après demande préparée par un processus
  externe et lancement manuel dans Cadwork, la sortie rapporte l'ID `414771525` et les dimensions
  `100 × 200 × 2150 mm`; un autre processus externe a vérifié la réponse. La capture des propriétés
  montre les mêmes dimensions réelles, sans afficher l'ID. L'utilisateur confirme que Cadwork est
  resté réactif. Aucun fil séparé ni transport automatique n'a été testé. La copie installée a été
  remise en mode `LOCAL` et vérifiée identique au dépôt par empreinte.
  La première tentative d'installation a échoué avec une erreur de périphérique; la copie précédente
  était intacte et Windows indiquait ensuite `Healthy` et `OK`. Une nouvelle tentative a réussi;
  la cause de la première erreur n'est pas connue.
- P0-08, essai avec processus externe maintenu actif : le même processus a préparé une demande
  puis vérifié une réponse indiquant l'ID `414771525` et `100 × 200 × 2150 mm`, comme les dimensions
  de la capture des propriétés, qui ne montre pas l'ID. L'utilisateur rapporte Cadwork réactif et
  deux lancements; la sortie du premier confirme l'écriture de la réponse avec le même identifiant
  et les mêmes valeurs. Les fichiers de réponse et de fin portent `16:26:32`; le second lancement
  à `16:26:56` signale que la réponse existait déjà et ne l'a pas écrasée. Le déclenchement
  automatique et l'accès aux contrôleurs depuis un autre fil ne sont pas démontrés. La copie
  installée est revenue en mode `LOCAL` et vérifiée identique au dépôt; les fichiers sont conservés.
- P0-08, recherche documentaire du 13/12/2026 : aucun mécanisme de réception périodique dans une
  session ouverte n'a été trouvé dans l'index Python officiel consulté; cela ne prouve pas son absence.
  La documentation courante vise Cadwork 2026; le lancement de plugin à l'ouverture décrit dans
  cette documentation n'a pas été vérifié sur 2025 build 533 et ne prouve pas une réception dans
  la session déjà ouverte. Les attributs calculés ont un autre usage et ne constituent pas une
  solution prouvée. Les sources et limites sont consignées dans le rapport P0-08.

### Squelettes (ne pas considérer comme fonctionnels)

- `cadia_api/main.py` : `/api/chat` renvoie une réponse fixe; aucun fournisseur IA connecté.
- `cadia_api/auth.py` : jetons de démonstration.
- `cadia_link/__init__.py` : aucun appairage ou WebSocket validé.
- `cadwork_plugin/src/plugin.py` : code de démonstration, pas un plugin prêt à l'emploi.
- `apps/studio_web/` : uniquement `manifest.json`.
- `/api/execute` utilise `FakeCadwork` et sa réponse est signalée **SIMULATION**.
- Phase 1 : contrats de plan, opération, résultat et message ; génération JSON Schema et
  TypeScript ; validation d'une poutre et collisions OBB ; parcours simulé avec rejet des cas
  invalides et doublons. Voir `docs/ARCHITECTURE.md` pour les limites.
- Consolidation géométrique : la comparaison des doublons tient compte de la longueur des
  axes ; des tests couvrent les poutres longues presque parallèles et les collisions
  inclinées/verticales dans les deux sens.
- Une section supérieure à la longueur produit l'avertissement non bloquant
  `W_SECTION_EXCEEDS_LENGTH` en validation, exécution et journal de simulation.
- Un plan déclaré `approved` exige un hash, un signataire et une signature renseignés dans le
  modèle Python et le schéma JSON généré. Les types TypeScript ne vérifient pas cette condition ;
  l'authenticité et l'expiration ne sont pas contrôlées.
- Le schéma JSON exprime également les règles Python sur les résultats et la correspondance entre
  le type d'un message et son contenu. Les types TypeScript ne garantissent pas ces conditions.
- Le parcours API de simulation a été vérifié pour un succès, des refus de géométrie, collision
  et doublon, et un échec avant création : ces refus n'ajoutent pas d'élément ni d'état Engine.
  Les trois refus vérifiés ne sont pas transmis à `FakeCadwork` ; ce n'est pas une preuve générale.
  Après création, certains échecs de couleur ou de lecture du GUID sont signalés en HTTP 500
  avec `E_SIMULATION_PARTIAL_EXECUTION`, `result_unknown`, l'identifiant simulé et `SIMULATION`.
  L'élément peut subsister sans être enregistré par l'Engine : ne pas relancer sans réconciliation.
  Aucun verrouillage ni réconciliation automatique n'est implémenté.
- Des propriétés de collision (symétrie, translation commune et rotations 3D sur plusieurs axes)
  sont testées avec Hypothesis, dépendance de test déclarée dans `requirements-test.txt`.
- Des tests en simulation encadrent les seuils de `0,01 mm` pour la longueur, l'orientation
  et les doublons, y compris près des limites de coordonnées ±1 milliard de mm. Les limites
  elles-mêmes et les collisions autour de `0,5 mm` sont testées sur des exemples horizontaux
  et inclinés ; ces cas ne prouvent pas la précision pour toutes les géométries.
- Filtrage géométrique des collisions : `python -m tests.benchmark_collision` mesure trois
  validations successives de 500 poutres espacées, puis trois de 500 poutres inclinées proches.
  Le 13/12/2026 sur cette machine, les temps de validation étaient respectivement de
  `0,135–0,155 s` et `0,358–0,476 s` ; les six essais étaient sous une seconde. Mesures
  propres à ces configurations et à cette machine, sans garantie du pire cas ni de Cadwork.
- Le contrat de simulation utilise `color_id` entier facultatif au lieu de `color_rgb`.
  Le protocole, le plan et la poutre sont en version `2.0.0` : l'ancien RGB et les versions 1
  explicites sont rejetés, sans conversion automatique. Aucun changement de couleur n'est
  simulé si l'identifiant est absent ; la palette et les valeurs valides de Cadwork restent inconnues.
- Les champs de hash et d'approbation sont des données de contrat, sans signature ni contrôle
  d'expiration ou d'empreinte ; aucune exécution Cadwork réelle n'est autorisée par ces champs.
- Les tests de l'adaptateur réel utilisent des modules simulés. Les types TypeScript générés
  et des exemples de contrats sont compilés sans émission par `npm run typecheck:contracts`,
  également prévu en CI après `npm ci --ignore-scripts`.
- Un protocole d'essai Cadwork limité est décrit dans `docs/PLAN_AGENT.md`. Le script source
  `phase1/P1-01.py` reste désactivé dans le dépôt. Les valeurs transmises après un premier
  essai concordent avec la simulation sur les dimensions, P1 et l'axe longitudinal du cas
  synthétique unique. L'utilisateur rapporte un crash sans enregistrement, puis confirme
  avoir rouvert et vérifié le document vide et sa sauvegarde distincte ; il demande la
  réactivation de la copie installée pour un nouvel essai. Une seconde sortie transmet les
  mêmes valeurs ; la copie installée a été désactivée et vérifiée identique au dépôt. La cause
  du crash reste inconnue. Deux captures de mesure transmises sont compatibles avec une
  section de 200 mm selon X et 400 mm selon Z sur la face montrée. Une mesure de point milieu
  confirmée par l'utilisateur indique `(0, 0, 0) mm` et est compatible avec un axe centré à
  cette extrémité. Une autre capture, annoncée comme point milieu, affiche `(0, 3000, 0) mm`,
  compatible avec un axe centré à l'autre extrémité ; voir les réserves du rapport
  `phase1/rapports/P1-01.md`.
- Lors de la vérification de persistance, l'utilisateur rapporte un échec de sauvegarde et un
  crash de Cadwork. Le document, la copie déclarée vide et les deux fichiers `.bak` trouvés
  sont identiques par SHA-256 ; leur validité n'a pas été vérifiée dans Cadwork.
  La cause du crash reste inconnue.
  L'utilisateur demande de recommencer après avoir confirmé le document rouvert et vide et
  la copie distincte intacte ; la copie installée du script a été réactivée à sa demande.
  Une troisième sortie indique les mêmes dimensions et axes. L'utilisateur rapporte un
  enregistrement sans erreur et une poutre visible ; le document sur disque diffère de la
  copie déclarée vide. Il confirme ensuite avoir rouvert le document et retrouvé la poutre
  avec de bonnes coordonnées, sans transmettre les valeurs exactes ni la méthode de contrôle.
  Cette persistance est limitée à cet essai ; la copie installée a été désactivée et vérifiée
  identique au dépôt.

### Non réalisé / en attente

- La fidélité générale et la réconciliation automatique ne sont pas démontrées.
- Les limites et essais non réalisés des rapports P0-01 à P0-12 subsistent malgré la clôture avec
  réserves. Le mode automatique est retenu pour la suite avec les réserves de P0-08.
- La persistance du marquage `CADIA_TEST` a été observée sur les trois barres P0-04 dans cet essai;
  la couleur temporaire des autres scripts n'est pas un substitut persistant.
- Les cinq extraits de Phase 0 ne sont pas un rejeu testé et ne suffisent pas à démontrer
  la fidélité de `FakeCadwork`. Tests de contrat sur Cadwork réel, couverture complète des
  cas géométriques, détection des assemblages intentionnels et autres validations restent à faire.
- L'idempotence, les signatures et le contrôle du hash, de l'expiration et de l'empreinte ne
  sont pas implémentés ; la compilation TypeScript ne garantit pas les validations métier.

## Prochaine action

Le [bilan de Phase 0](../phase0/rapports/BILAN_PHASE_0.md) consigne la clôture approuvée avec
réserves, les observations et les points non démontrés. Attendre l'accord de l'utilisateur
avant toute phase ultérieure, nouvel essai Cadwork ou installation de plugin.
Les conventions de projet dans `docs/ARCHITECTURE.md` sont acceptées par l'utilisateur avec leurs
limites, sans validation générale de Cadwork ; le champ de marquage est configurable par projet et
doit être vérifié libre avant écriture. Les extraits
de référence issus des rapports sont des transcriptions, pas des enregistrements bruts ni un rejeu testé.
Ne lancer aucun nouvel essai sans son accord. Ne pas répéter les mesures sur X et Z de la variante `ORIENTATION` :
distinguer sa confirmation des dimensions et orientations de l'absence de mesures détaillées.
P0-09 est clos avec réserves : sur Cadwork 2025 build 533, `get_element_cadwork_guid(-1)` a produit une
`TypeError` d'arguments incompatibles. Ce résultat ne démontre pas le comportement d'un identifiant
positif inexistant. Une lecture de largeur avec l'ID positif `2147483647`, supposé inexistant dans
un fichier déclaré vide, a renvoyé `0.0` sans erreur affichée. Les deux essais utilisent des
fonctions différentes ; ils ne démontrent pas un comportement général. L'utilisateur confirme
que Cadwork est resté utilisable après chaque essai. La copie installée a été remise en mode inactif
et vérifiée identique au dépôt.
Un appel de création avec dimension 0 a ensuite renvoyé l'ID identifiable `414768709` malgré des
messages natifs signalant notamment une largeur nulle et un corps nul. L'élément a été marqué ;
l'utilisateur ne voit pas de poutre à l'écran mais signale qu'un élément est sélectionnable par
`Ctrl+A`. Sa capture montre le marqueur et des largeur, hauteur et longueur réelles à `0,0 mm`.
Cadwork reste utilisable ; la représentation interne de l'élément reste inconnue et il n'a pas
été supprimé. L'utilisateur choisit de le conserver comme témoin. La copie installée a été remise en mode
inactif et vérifiée identique au dépôt. Obtenir un accord distinct avant toute suppression.
Une tentative ultérieure de sauvegarde du fichier de test a affiché une erreur ; le lien causal
avec l'élément de dimension nulle n'est pas établi. Une copie de contrôle d'une sauvegarde `.3db`
s'est ouverte dans une deuxième fenêtre, sans vérification de son enregistrement. L'utilisateur
indique ne pas avoir besoin de récupérer cette sauvegarde ; ne pas supprimer les fichiers ou copies.
P0-10 est clos avec réserve à la demande de l'utilisateur : le 13 décembre 2026, 100 IDs de création et 100 marqueurs relus ont été
confirmés. Temps cumulé des appels de création : 1 624,913 ms ; temps total incluant contrôles,
marquages et journalisation : 2 663,269 ms. Le script s'est arrêté après la lecture des largeurs :
au moins une valeur différait exactement de `100.0`, sans enregistrer les valeurs ni le temps.
Une capture d'une pièce sélectionnée affiche `100,0 × 200,0 × 1000,0 mm`. Une relecture
diagnostique des 100 mêmes IDs a ensuite trouvé 56 largeurs exactement égales à `100.0` et 44
très légèrement différentes ; écart maximal `0.00000000000728 mm`. Ces écarts suffisent à faire
échouer une égalité stricte, mais leur origine interne et les valeurs de la première lecture ne
sont pas établies. Une nouvelle lecture des 100 IDs distincts a pris `0,125 ms` et une recherche
exacte de marqueur parmi 100 éléments `0,514 ms`, boucles Python comprises, après une première
relecture. Ces mesures uniques ne démontrent ni les performances à froid ni leur répétabilité.
La lecture de 1000 éléments distincts reste non mesurée. Cette clôture ne valide pas la Phase 0.
L'utilisateur rapporte que Cadwork est resté utilisable lors du premier essai.
Aucune suppression automatique ; les copies installées restent activées. Ne pas relancer P0-10 ni
supprimer les pièces sans diagnostic et accord distinct. Une variante de lecture seule des
100 pièces et de recherche de marqueur a été exécutée avec une tolérance d'essai de `0,01 mm`,
après accord de l'utilisateur.
Voir `phase0/rapports/P0-10.md`.
P0-11 est clos avec réserves à la demande de l'utilisateur : le plugin installé et lancé avec accord
n'a affiché aucun nom candidat parmi les
contrôleurs déjà chargés, sans appeler de fonction Cadwork. Il filtre aussi les noms par mots-clés :
ce résultat ne démontre pas l'absence de fonctions. La documentation officielle courante décrit
des fonctions candidates de profils d'extrémité, recensées dans `docs/CADWORK_API.md`.
L'utilisateur indique devoir redémarrer Cadwork pour
afficher un nouveau plugin ; le lancement de P0-11 est confirmé, pas le redémarrage effectif.
Une variante ciblée a importé `endtype_controller` et affiché 23 noms publics en 2025 build 533,
sans appeler de fonction Cadwork. La documentation courante décrit les signatures de 21 de ces noms ;
les deux noms de gestion d'erreur ne figurent pas sur la page consultée. Les signatures et effets
restent non vérifiés en 2025 et l'inventaire
des autres assemblages et usinages incomplet. Une autre variante installée et activée avec accord,
puis lancée par l'utilisateur, a importé `machine_controller` et affiché 19 noms publics sans appeler
de fonction Cadwork. Signatures et effets restent non vérifiés ; la réactivité après l'essai n'a pas
été mesurée, mais l'utilisateur confirme que Cadwork reste utilisable. La documentation machine
courante décrit les signatures de 17 de ces 19
noms ; les deux noms de gestion d'erreur ne figurent pas sur la page consultée. Voir
`docs/CADWORK_API.md` pour les limites et effets documentés. Une variante `CONNECTEUR`, installée et
activée avec accord puis lancée par l'utilisateur, a importé `connector_axis_controller` et affiché
51 noms publics sans appel de fonction. Leurs signatures et effets en 2025 restent non vérifiés ;
l'utilisateur confirme que Cadwork reste utilisable après l'essai.
La documentation courante donne des signatures pour 50 de ces noms ; `get_last_error` ne figure pas
sur la page consultée. Voir `docs/CADWORK_API.md` pour les signatures et risques documentés.
La documentation courante du contrôleur d'éléments décrit aussi des coupes, perçages et assemblages ;
une variante `ELEMENTS`, installée et activée avec accord puis lancée par l'utilisateur, a affiché
les 27 noms candidats présents, sans appel de fonction. Caractère appelable, signatures et effets
restent non vérifiés en 2025. Le mode `ELEMENTS` reste activé ; l'utilisateur confirme que Cadwork
reste utilisable après l'essai.
P0-12 est clos avec réserves à la demande de l'utilisateur et reste partiel au regard du cahier
des charges initial : les conditions de développement et de distribution commerciale et le contact
avec l'éditeur sont exclus. Les informations publiques consultées sont consignées dans son rapport ;
les licences exactes nécessaires en 2025 ne sont pas établies. Cette clôture ne valide pas la Phase 0.
P0-06 reste partiel et P0-07 est concluant pour une pièce. P0-08 est clos avec réserves à la
demande de l'utilisateur : les essais supplémentaires de durée et de fermeture ne seront pas
effectués à ce stade. Le mode automatique par fichiers pendant une fenêtre active est retenu
pour la suite ; ce choix ne valide ni le prototype pour la production ni la Phase 0 complète.
P0-08 : le parcours manuel complet,
des lectures automatiques, ainsi qu'une création et une suppression automatiques dans deux fenêtres
distinctes sont démontrés.
La sûreté générale des contrôleurs dans cette boucle ou depuis un autre fil, la réception après fin du plugin
et les latences représentatives restent non vérifiées. Les fichiers Tk
sont présents dans le programme installé et la documentation Python courante montre une boucle Tk,
sans prouver son chargement, sa fluidité ou son utilisation en transport sur la version 2025.
Un essai de fenêtre Tk sans contrôleur ni transport s'est fermé par minuteur après `4,281 s`
pour une durée prévue de 3 secondes; l'utilisateur a pu tourner la vue. C'est une observation
isolée et un délai maximal n'est pas garanti. La copie installée est revenue en mode `LOCAL` et a
été vérifiée identique au dépôt.
Un essai d'échange par fichier pendant une boucle Tk a réussi sans second clic, sans contrôleur
Cadwork ni code reçu. La réponse externe a été vérifiée en `219,0 ms` depuis son dépôt; la vue
pouvait tourner et la fenêtre s'est fermée après `8,375 s`. Une seule mesure ne suffit pas pour
conclure sur les performances ou la sûreté de production. La copie installée est revenue en mode
`LOCAL`, dossier vidé et identique au dépôt.
Une lecture automatique d'une pièce sélectionnée a réussi pendant cette boucle, dans le même fil
Python que le plugin; l'utilisateur confirme les dimensions et la rotation de la vue après lecture.
Le temps externe observé est `312,0 ms` pour un essai; la fenêtre s'est fermée après `8,031 s`.
La sûreté générale des contrôleurs dans ce contexte n'est pas établie. La copie installée est
revenue en mode `LOCAL`, dossier vidé et identique au dépôt.
Un essai a effectué trois lectures automatiques successives dans la même fenêtre, avec des temps
externes de `203,0`, `203,0` et `219,0 ms`. L'utilisateur confirme les dimensions et la rotation
de la vue après les lectures; la fenêtre s'est fermée après `15,0 s`. La copie installée est revenue
en mode `LOCAL`, dossier vidé et identique au dépôt. Le comportement pendant une interaction ou
sur une durée plus longue reste inconnu.
Une création automatique a ensuite réussi dans un fichier de test déclaré vide et sauvegardé :
la poutre `414789472` a été créée, marquée et retrouvée, puis la réponse externe vérifiée en
`313,0 ms`. L'utilisateur confirme `100 × 200 × 1500 mm` et la rotation de la vue après la
création. La fenêtre s'est fermée après `15,282 s`; aucune suppression n'a été effectuée.
La copie installée est revenue en mode `LOCAL`, dossier et confirmations vidés, et identique au
dépôt. Dans une seconde fenêtre, une suppression automatique autorisée de cette même poutre a
réussi : l'ID était absent des identifiables, l'utilisateur confirme sa disparition et la rotation
de la vue après l'opération. Réponse vérifiée en `203,0 ms`, fenêtre fermée après `15,0 s`. La copie
installée est revenue en mode `LOCAL`, dossier et confirmations vidés, ID autorisé remis à zéro,
et identique au dépôt. La réactivité pendant les opérations et la réception après la fermeture
restent non vérifiées.
Un échange automatique élémentaire a aussi été tenté pendant « Enregistrer sous » : aucune réponse
n'a été observée les cinq premières secondes; une réponse a été vérifiée à `10,828 s`. L'utilisateur
précise qu'elle est apparue après « Annuler », que la boîte a été ouverte deux fois et que Cadwork
était ensuite utilisable. La fenêtre a été fermée manuellement après `82,547 s`; aucun contrôleur
n'a été appelé. L'ordre exact des fermetures n'a pas d'horodatage indépendant. La copie installée
est revenue en mode `LOCAL` et a été vérifiée identique au dépôt.
Un diagnostic de fil à étapes et observation externe a vu le démarrage, mais aucune étape après
1, 3 ou 6 secondes durant 10 secondes d'observation; la cause est inconnue. L'utilisateur
confirme pouvoir tourner la vue. La copie installée est revenue en mode `LOCAL` et a été vérifiée
identique au dépôt. L'ordre précis entre fin du plugin et détection du départ n'est pas établi.
Un essai témoin a confirmé l'étape à une seconde pendant que le plugin attendait; les étapes
après 3 et 6 secondes n'ont pas été observées dans les 10 secondes suivant le démarrage.
La cause reste inconnue et la fluidité pendant l'attente n'a pas été confirmée. La copie installée
est revenue en mode `LOCAL` et a été vérifiée identique au dépôt. Demander l'accord explicite avant
toute installation ou activation. L'archive locale de l'API C++ 2025 mentionne un contrôleur
d'abonnement aux événements, sans fournir son interface; son exposition à Python et son utilité
pour un transport restent inconnues. Aucun appel n'a été effectué. Une inspection des noms des
modules déjà chargés n'a trouvé aucun candidat; les modules absents ne sont pas connus et ce
résultat ne prouve pas l'absence d'un mécanisme ailleurs. La copie installée est revenue en mode
`LOCAL` et a été vérifiée identique au dépôt.
- P0-08, dialogue : l'utilisateur a confirmé que le bouton P0-08 était inaccessible pendant
  « Enregistrer sous ». Après « Annuler » et fermeture, une lecture manuelle de la pièce
  `414771525` a fourni `100 × 200 × 2150 mm` ; la réponse externe et la conformité aux
  propriétés Cadwork ont été vérifiées. Cela ne teste ni réception automatique ni tous les
  dialogues. La copie installée a été remise en mode `LOCAL` et vérifiée identique au dépôt.
- P0-08, fermeture : une demande externe est restée sans réponse après la fermeture confirmée de
  Cadwork. Après réouverture et lancement manuel, la réponse a été vérifiée et l'utilisateur
  confirme les dimensions de la pièce. Ce n'est pas un test de fermeture pendant une opération
  ni de réception automatique. La copie installée est revenue en mode `LOCAL`, identique au dépôt.
- P0-08/P0-09, sans document : l'utilisateur indique que Cadwork 3D se ferme en fermant le fichier
  de test, mais que CI Start peut s'ouvrir sans document pour choisir l'initialisation et le chemin
  d'enregistrement d'un fichier à créer. Aucun plugin n'a été exécuté sans document ; l'accès aux
  contrôleurs CwAPI3D depuis CI Start n'est pas établi et les autres configurations restent inconnues.
- L'utilisateur a accepté le déclenchement manuel à titre provisoire pour un parcours complet de
  Phase 0, avant de retenir le mode automatique pour la suite.
  Une poutre a été créée, relue, marquée, retrouvée puis supprimée via deux demandes et deux clics,
  après autorisations distinctes. Sa présence, ses dimensions puis sa disparition ont été
  confirmées par l'utilisateur; son ID n'était plus dans la liste identifiable. L'utilisateur
  n'a pas observé de blocage pendant la création ou la suppression. La copie installée est revenue
  en mode `LOCAL`, confirmations vides et identique au dépôt.
La Phase 1 est close avec réserves et la Phase 2 est autorisée ; aucun plugin définitif ni
nouvel essai Cadwork ne doit être lancé sans accord distinct. Le produit reste en SIMULATION.
