# Règles de l'agent de développement CadIA

1. **L'IA propose, le moteur métier valide, l'utilisateur approuve, Cadwork exécute.**
2. Ne jamais inventer de fonction CwAPI3D. Chaque fonction utilisée est inscrite dans
   `docs/CADWORK_API.md` avec sa signature, sa source, son statut et la version Cadwork.
3. Le LLM ne produit jamais de code exécuté et ne calcule pas la géométrie.
4. L'approbation est liée à un `plan_hash` et expire. Cadwork reste la source de vérité :
   relire avant planification et vérifier l'empreinte avant exécution.
5. Seule une exécution confirmée modifie l'état mémorisé de l'Engine.
6. Toute simulation par `FakeCadwork` porte explicitement la mention **SIMULATION**.
7. Ne pas masquer les erreurs avec `except Exception`; utiliser des erreurs explicites et typées.
8. Les clés API sont côté serveur uniquement, dans `.env`; ne jamais envoyer de donnée cliente
   identifiante au fournisseur IA.
9. Ne pas ajouter de dépendance ni de code hors périmètre convenu.
10. Geler toute migration de dossiers pendant les Phases 0 et 1.
11. Une phase à la fois. Pour l'Étape 0, préparer la Phase 0 puis s'arrêter en attendant
    les rapports Cadwork de l'utilisateur.
12. Utiliser `python -m pytest tests` pour les tests. Ne jamais annoncer un résultat sans l'avoir
    exécuté.
13. Après modification, commiter et pousser sur `origin` (`CadIA`, branche `main`), sans
    trailer `Co-authored-by`.
14. **Essais Cadwork via `CADIA_LAUNCHER`** : ne plus copier/installer un plugin séparé dans
    `API.x64` pour chaque nouvel essai `P0-*` ou `P3-*`. Le lanceur persistant est installé sous
    `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py` (sources synchronisées
    `phase3/CADIA_TEST_LAUNCHER.py` et `phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py`). Il découvre
    automatiquement toutes les 2 secondes les fichiers `phase0/P0-*.py` et `phase3/P3-*.py` du
    dépôt et exécute directement le fichier courant (`runpy`), sans copie ni redémarrage de Cadwork.
    Toujours garder une barrière `CONFIRMATION = ""` par défaut dans les scripts modifiant ou lisant
    Cadwork, obtenir l'accord explicite de l'utilisateur avant toute activation ou modification dans
    `API.x64` (où tout plugin doit respecter `API.x64\<NomDossier>\<NomDossier>.py`, casse comprise),
    remettre `CONFIRMATION = ""` après l'essai et expliquer chaque manipulation Cadwork en français
    simple étape par étape.
