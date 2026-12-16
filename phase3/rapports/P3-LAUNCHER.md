# P3-LAUNCHER — Lanceur persistant P0/P3

- Date : 14/12/2026.
- Cadwork : 2025 build 533 déclaré.
- Document utilisé : `TestPython.3d`.
- Copie installée : `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\CADIA_TEST_LAUNCHER.py`.
- Copie identique au dépôt : vérifiée par SHA-256.

## Résultat

- Le lanceur a été lancé une fois dans Cadwork.
- Cadwork a crashé; aucune fenêtre `CadIA - Lanceur de tests` n'a été observée.
- La copie installée a ensuite été remplacée par une barrière inactive.
- Aucun script P0/P3 n'a été lancé depuis une fenêtre.
- Cadwork a été rouvert; aucune sauvegarde exacte ni message de crash n'a été transmis.
- La copie P3-LAUNCHER n'est pas considérée comme sûre à relancer.

## Limites et diagnostic du 16/12/2026

- La cause exacte du crash natif du 14/12/2026 n'a pas de crashdump Cadwork, mais une anomalie structurelle bloquante a été identifiée sur la copie installée :
  - Dans Cadwork (`API.x64`), le fichier Python d'entrée doit obligatoirement porter le même nom (casse comprise) que son dossier (`API.x64\<NomPlugin>\<NomPlugin>.py`, comme les 24 autres plugins présents dans `E:\cadwork\USERPROFIL_2025\3d\API.x64\`).
  - Or l'installation du 14/12/2026 plaçait `CADIA_TEST_LAUNCHER.py` dans le dossier `CADIA_LAUNCHER\` (`CADIA_LAUNCHER\CADIA_TEST_LAUNCHER.py`, sans fichier `CADIA_LAUNCHER.py` ni `__pycache__`).
- Quatre vulnérabilités internes ont également été corrigées dans le dépôt (`phase3/CADIA_TEST_LAUNCHER.py` et copie prête au bon nom `phase3/CADIA_LAUNCHER/CADIA_LAUNCHER.py`) :
  1. Contrôle automatique de la règle `API.x64\<Nom>\<Nom>.py` avant tout chargement (`validate_cadwork_plugin_path`).
  2. Remplacement de `ttk`/`messagebox`/`StringVar` par des widgets `tkinter` classiques uniquement (`Tk`, `Frame`, `Label`, `Listbox`, `Scrollbar`, `Button`, `Text`) et fermeture propre (`WM_DELETE_WINDOW`, `after_cancel`, `quit`, `finally: destroy`), alignés sur le cycle `P0-08` déjà observé fonctionnel dans Cadwork 2025 build 533.
  3. Correction de `TeeOutput.write` lorsqu'un flux console embarqué retourne `None` (évite `TypeError: int(None)` au premier `print`) ou lorsque `sys.stdout` vaut `None`.
  4. Interception de `SystemExit` lors de `runpy.run_path` (évite qu'un `sys.exit()` dans un script appelé ne termine le processus hôte `3D.EXE`) et journalisation synchrone étape par étape dans `CADIA_LAUNCHER.log`, avec un mode `DIAGNOSTIC_SANS_TK` disponible.
- **Statut d'installation Cadwork** : la copie dans `E:\cadwork\USERPROFIL_2025\3d\API.x64\CADIA_LAUNCHER\` n'a **pas** été modifiée ni réactivée sans accord explicite de l'utilisateur. Le correctif est vérifié par tests automatisés locaux hors Cadwork, mais reste **non vérifié dans Cadwork 2025 réel**.
- L'ouverture du lanceur ne valide aucune opération CwAPI3D ni le transport réel.
