# P3-LAUNCHER — Lanceur persistant P0/P3

- Date initiale : 14/12/2026 ; réparation et vérification réelle : 16/12/2026.
- Cadwork : 2025 build 533 déclaré.
- Document utilisé : `TestPython.3d`.
- Copie installée réparée : `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py`.
- Copie identique au dépôt (`phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py` et `phase3/CADIA_TEST_LAUNCHER.py`) : vérifiée par SHA-256 (`8CF9389A3CC29491E01636F504E95DA7DF5D18FC7AD16305382F9917C0730EAD`).

## Historique (14/12/2026)

- Lors de l'essai initial, la copie avait été placée sous `CADIA_LAUNCHER\CADIA_TEST_LAUNCHER.py` (nom de fichier différent du nom de dossier dans `API.x64`).
- Cadwork avait crashé au clic sans fenêtre ni message ; la copie avait été suspendue.

## Diagnostic et réparation (16/12/2026)

- **Cause structurelle identifiée** : dans `API.x64`, Cadwork exige `<NomPlugin>\<NomPlugin>.py` (`CADIA_LAUNCHER\CADIA_LAUNCHER.py`).
- **Durcissements ajoutés** :
  1. Contrôle automatique du chemin `API.x64\<Nom>\<Nom>.py` (`validate_cadwork_plugin_path`).
  2. Widgets `tkinter` classiques uniquement (`Tk`, `Frame`, `Label`, `Listbox`, `Scrollbar`, `Button`, `Text`), sans `ttk`, sans `messagebox` modal Win32 et sans `StringVar`, avec gestionnaire `WM_DELETE_WINDOW` et `after_cancel`.
  3. `TeeOutput` tolérant `sys.stdout is None` ou un retour `None` de `write()` dans le Python embarqué.
  4. Interception de `SystemExit` dans `runpy.run_path` pour empêcher un `sys.exit()` de fermer `3D.EXE`.
  5. Journalisation synchrone étape par étape dans `CADIA_LAUNCHER.log` et mode `DIAGNOSTIC_SANS_TK`.

## Résultat réel dans Cadwork (16/12/2026)

Après accord explicite de l'utilisateur, la vérification s'est déroulée en deux étapes dans Cadwork (`pid=13412`, `tid=2952`) :

1. **Étape A (`DIAGNOSTIC_SANS_TK`)** à `11:49:00` : exécution sans crash en `174 ms`, validation du chemin `API.x64` et découverte de `17` scripts P0/P3.
2. **Étape B (`FENETRE`)** à `11:50:21` (prise en compte sans redémarrer Cadwork dans le même processus `pid=13412`) :
   - Import de `tkinter`, création de la fenêtre `CadIA - Lanceur de tests` et entrée dans `mainloop` confirmées à `11:50:22.315`.
   - Lancement depuis la fenêtre de `D:\Data\VS CODE\CadIA\phase0\P0-01.py` à `11:50:29.431`, terminé sans erreur (`code=0`) à `11:50:29.750` (`319 ms`).
   - L'utilisateur confirme la rotation de la vue 3D dans Cadwork pendant l'ouverture de la fenêtre.
   - Fermeture propre de la fenêtre à `11:54:34.089` (après plus de 4 minutes d'ouverture et d'actualisations périodiques) : `fermeture fenetre demandee` → `ETAPE 6: sortie mainloop` → `ETAPE 7: fenetre detruite proprement` à `11:54:34.139`.

Extrait de `CADIA_LAUNCHER.log` :

```text
2026-12-16T11:49:00.256+01:00 [pid=13412 tid=2952] ETAPE 1: demarrage script=E:\cadwork\userprofil_2025\3d\api.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py mode=DIAGNOSTIC_SANS_TK
2026-12-16T11:49:00.288+01:00 [pid=13412 tid=2952] ETAPE 2: chemin plugin valide
2026-12-16T11:49:00.300+01:00 [pid=13412 tid=2952] mode DIAGNOSTIC_SANS_TK demarre
2026-12-16T11:49:00.430+01:00 [pid=13412 tid=2952] mode DIAGNOSTIC_SANS_TK termine (17 tests decouverts)
2026-12-16T11:50:21.575+01:00 [pid=13412 tid=2952] ETAPE 1: demarrage script=E:\cadwork\userprofil_2025\3d\api.x64\CADIA_LAUNCHER\CADIA_LAUNCHER.py mode=FENETRE
2026-12-16T11:50:21.596+01:00 [pid=13412 tid=2952] ETAPE 2: chemin plugin valide
2026-12-16T11:50:21.608+01:00 [pid=13412 tid=2952] ETAPE 3: import tkinter
2026-12-16T11:50:21.816+01:00 [pid=13412 tid=2952] ETAPE 4: creation fenetre Tk
2026-12-16T11:50:22.315+01:00 [pid=13412 tid=2952] ETAPE 5: entree mainloop
2026-12-16T11:50:29.431+01:00 [pid=13412 tid=2952] debut execution script: D:\Data\VS CODE\CadIA\phase0\P0-01.py
2026-12-16T11:50:29.750+01:00 [pid=13412 tid=2952] fin execution script: D:\Data\VS CODE\CadIA\phase0\P0-01.py (code=0)
2026-12-16T11:54:34.089+01:00 [pid=13412 tid=2952] fermeture fenetre demandee
2026-12-16T11:54:34.106+01:00 [pid=13412 tid=2952] ETAPE 6: sortie mainloop
2026-12-16T11:54:34.139+01:00 [pid=13412 tid=2952] ETAPE 7: fenetre detruite proprement
```

## Limites et points non vérifiés

- Dans `CADIA_LAUNCHER.log`, seul `phase0/P0-01.py` (inspection d'environnement et présence du module `cadwork`, sans appel de contrôleur CwAPI3D) figure comme script exécuté à `11:50:29` ; l'utilisateur déclare l'essai CwAPI3D également vérifié, mais aucune trace distincte d'un autre script (`P0-03`, `P3-02`, etc.) n'est présente dans `CADIA_LAUNCHER.log` à `12:00:02`. Les scripts modifiant le modèle restent soumis à leurs barrières `CONFIRMATION` et à un accord distinct par essai.
- Le fonctionnement du lanceur de tests ne constitue pas un transport Link/Plugin durable de production.
