# Registre des risques (CadIA)

Voir cahier des charges section 9.

| # | Risque | P | I | Mesure | Phase |
|---|---|---|---|---|---|
| R1 | L'API Cadwork ne permet pas de recevoir des commandes en continu | M | E | P0-08 : lectures, création et suppression automatiques observées en fenêtres actives ; création et suppression en deux lancements. Fonctionnement durable, réception après fin du plugin et sécurité de production non démontrés ; essais supplémentaires de durée et de fermeture non demandés | 0 |
| R2 | Fonctions d'assemblage/usinage indisponibles ou inutilisables | E | M | P0-11 : noms observés sans appel ; signatures et effets en 2025 non vérifiés, inventaire non exhaustif | 0, 6 |
| R3 | Python embarqué trop ancien ou sans modules utiles | M | M | P0-01 : Python 3.12.7 et modules standard inspectés signalés présents ; plugin prévu sans dépendance externe | 0 |
| R4 | Conventions d'axes, d'unité ou de référence de section mal interprétées | E | E | P0-03/P0-04 : observations sur pièces de test ; formaliser les conventions et les limites sans généraliser à toutes orientations | 0 |
| R5 | Marqueur écrasé ou élément non retrouvé | E | M | P0-05 : attribut utilisateur 2 persistant sur une pièce. Champ configurable par projet choisi, vérification préalable et traitement des conflits à concevoir ; recherche non exhaustive | 0 |
| R6 | Identifiants Cadwork instables après réouverture ou changement de fichier | M | M | P0-07 : ID et GUID stables sur une pièce ; stabilité générale non démontrée et lecture du GUID potentiellement modificatrice | 0, 3 |
| R7 | Transport externe bloquant l'interface ou appelant l'API depuis un thread non sûr | M | E | P0-08 : attente synchrone de cinq secondes avec gel rapporté ; la vue tournait après les opérations automatiques ; sûreté générale de la boucle et des contrôleurs depuis un autre fil non vérifiée. Une réponse n'est apparue qu'après fermeture de la boîte « Enregistrer sous » dans un essai | 0 |
| R8 | Licence ou modules requis non établis | F | E | P0-12 clos avec réserves ; licences exactes en 2025 inconnues. Conditions commerciales et contact éditeur exclus à la demande de l'utilisateur | 0 |
| R9 | Une opération API ne peut pas être annulée comme attendu | M | E | P0-06 : deux Ctrl+Z sans changement visible au second essai ; leur cible exacte n'est pas établie. Ne pas promettre l'annulation | 0, 3 |
| R10 | Une création invalide renvoie un ID malgré des erreurs | M | E | P0-09 : dimension nulle et ID retourné malgré des erreurs natives ; rejeter les dimensions invalides avant appel et vérifier le résultat | 0, 1 |
| R11 | Le fournisseur Gemini devient indisponible, lent ou plus coûteux que prévu | M | M | Phase 2 : appels synthétiques réussis, réessai limité après 503 et fournisseur déterministe disponible. Disponibilité prolongée et coût réel non établis | 2, 3 |
| R12 | L'approbation locale est confondue avec une sécurité de production | E | E | HMAC local lié au plan, expiration 15 minutes et rejeu vérifiés en simulation. Signature réelle, clés rotatives et appairage réservés à la Phase 3 | 2, 3 |
| R13 | Les conversations contiennent des données sensibles | M | E | Isolation par utilisateur/projet/conversation, messages limités à 20 Ko et base locale. Chiffrement, conservation RGPD et suppression complète restent à durcir | 2, 4 |
| R14 | Le protocole Link/Plugin est confondu avec une intégration Cadwork fonctionnelle | E | E | Phase 3 locale: appairage et hello testés, adapter réel absent. Aucun lancement ou appel CwAPI3D sans accord explicite distinct | 3 |
| R15 | Une réconciliation locale peut être confondue avec une confirmation Cadwork | E | E | Les lots sont persistés en simulation et leurs résultats sont relus uniquement dans FakeCadwork. Aucun résultat réel n'est présumé tant que la relecture CwAPI3D n'est pas testée | 3 |
| R16 | Le transport par fichiers ajoute latence ou doublons | M | E | Préparation locale bornée, idempotence, ACK et réponses synthétiques testés. Durée, fermeture du plugin et déclenchement réel restent non vérifiés | 3 |
| R17 | Le lanceur bloque ou crash Cadwork | M | E | Crash du 14/12/2026 corrigé le 16/12/2026 : installation au nom conforme `CADIA_LAUNCHER\CADIA_LAUNCHER.py`, Tkinter classique style P0-08 sans `ttk`/`messagebox`, `TeeOutput` sûr, interception `SystemExit` et journal `CADIA_LAUNCHER.log`. Fenêtre ouverte et `P0-01.py` exécuté (`code=0`) dans Cadwork 2025 (`pid=13412`). Tenue longue durée, réouvertures répétées et appels CwAPI3D depuis le lanceur restent à surveiller | 3 |

| R18 | Compte multi-utilisateurs : pas de vérification d'e-mail, de réinitialisation de mot de passe ni de limitation des tentatives | M | E | Phase 4 : scrypt, sessions révocables, isolation testée. Durcissement restant avant exposition publique | 4 |
| R19 | Jeton de session dans localStorage du navigateur | M | M | Expiration 24 h et révocation. Passer à un cookie HttpOnly avant le cloud | 4 |
| R20 | File de jobs Link en mémoire côté API | M | M | Perdue au redémarrage ; les résultats Link non acquittés sont conservés en SQLite local. Persistance serveur à faire | 4 |
