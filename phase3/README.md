# Essais Cadwork Phase 3 et utilisation de `CADIA_LAUNCHER`

Ce guide explique aux agents de développement et à l'utilisateur comment préparer et exécuter les essais Cadwork (`P0-XX` et `P3-XX`) via le lanceur persistant **`CADIA_LAUNCHER`**, sans recopier un plugin dans `API.x64` ni redémarrer Cadwork à chaque essai.

## 1. Emplacements de référence

- **Sources dans le dépôt (doivent rester strictement identiques, vérifié par `tests/test_test_launcher.py`)** :
  - `phase3/CADIA_TEST_LAUNCHER.py`
  - `phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py`
- **Copie installée dans Cadwork 2025** :
  - `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py`
- **Journal d'exécution du lanceur** :
  - `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.log`

## 2. Procédure standard pour les prochains agents (nouvel essai `P3-XX`)

1. **Ne rien installer dans `API.x64`** : `CADIA_LAUNCHER` surveille automatiquement toutes les 2 secondes les dossiers `D:\Data\VS CODE\CadIA\phase0` et `D:\Data\VS CODE\CadIA\phase3` pour tout fichier `P0-*.py` ou `P3-*.py`.
2. **Écrire le script `phase3/P3-XX.py` bloqué par défaut** :
   - Utiliser uniquement la bibliothèque standard Python 3.12 et les fonctions CwAPI3D déjà recensées dans `docs/CADWORK_API.md` (importer `cadwork` avant tout appel retournant un `point_3d`).
   - Ne jamais utiliser `except Exception` (utiliser des exceptions explicites et typées).
   - Inclure une constante `CONFIRMATION = ""` en tête de script qui bloque toute action Cadwork tant qu'elle ne vaut pas le jeton `REQUIRED_CONFIRMATION` propre à l'essai.
3. **Demander l'accord explicite de l'utilisateur avant activation** :
   - Expliquer en français simple, étape par étape, ce que le test va faire dans Cadwork et quel document de test dédié / sauvegardé (`TestPython.3d`) doit être ouvert.
   - Une fois l'accord obtenu, activer `CONFIRMATION` dans `phase3/P3-XX.py` uniquement le temps de l'essai.
4. **Exécution par l'utilisateur dans Cadwork** :
   - Dans Cadwork 3D : **Fenêtre → Plugins utilisateurs → `CADIA_LAUNCHER`** (si la fenêtre `CadIA - Lanceur de tests` n'est pas déjà ouverte).
   - Sélectionner **`P3-XX`** dans la liste de gauche (ou cliquer sur **Actualiser**).
   - Cliquer sur **`Lancer le test`** (ou double-cliquer sur `P3-XX`). Le lanceur exécute directement le fichier courant du dépôt avec `runpy` et affiche la sortie à droite.
5. **Après l'essai** :
   - Remettre immédiatement `CONFIRMATION = ""` dans `phase3/P3-XX.py` pour désactiver le script.
   - Lire `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.log` (ainsi que l'éventuel fichier `phase3/transport/P3-XX.response.json`) pour relever les résultats exacts.
   - Consigner le rapport dans `phase3/rapports/P3-XX.md` (avec section limites / non vérifié) et mettre à jour `docs/STATE.md` (et `docs/CADWORK_API.md` si pertinent).

## 3. Contraintes techniques impératives (ne jamais régresser)

- **Règle Cadwork `API.x64\<Nom>\<Nom>.py`** : dans `API.x64`, le fichier `.py` d'entrée **doit** porter exactement le même nom (casse comprise) que son sous-dossier (`CADIA_LAUNCHER\CADIA_LAUNCHER.py`). Un écart (comme `CADIA_LAUNCHER\CADIA_TEST_LAUNCHER.py`) fait planter `3D.EXE` dès le clic, avant toute exécution Python.
- **Accord préalable obligatoire** avant toute écriture ou modification dans `E:\cadwork\USERPROFIL_2025\3d\API.x64\`.
- **Tkinter embarqué dans `3D.EXE`** : n'utiliser que des widgets `tkinter` classiques (`Tk`, `Frame`, `Label`, `Listbox`, `Scrollbar`, `Button`, `Text`) — ni `tkinter.ttk`, ni `tkinter.messagebox` modal Win32, ni `tk.StringVar` — et toujours annuler le minuteur `after_cancel` dans `WM_DELETE_WINDOW` avant `quit()` / `finally: destroy()`.
- **Flux console et `SystemExit`** : dans le Python embarqué de Cadwork, `sys.stdout.write` peut retourner `None` (géré par `TeeOutput`) et un `SystemExit` non intercepté terminerait `3D.EXE` (intercepté dans `run_test_script`).
- **Portée** : `CADIA_LAUNCHER` est un outil de lancement d'essais P0/P3 qui n'appelle lui-même aucune fonction CwAPI3D ; il ne constitue pas le transport Link/Plugin de production.
