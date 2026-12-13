# Registre des risques (CadIA)

Voir cahier des charges section 9.

| # | Risque | P | I | Mesure | Phase |
|---|---|---|---|---|---|
| R1 | L'API Cadwork ne permet pas de recevoir des commandes en continu | M | E | P0-08 : parcours manuel complet et trois lectures automatiques dans une fenêtre active pendant 15 s; fonctionnement durable, modification automatique et sécurité de production non démontrés | 0 |
| R2 | Fonctions d'assemblage/usinage absentes de l'API | E | M | Inventaire en phase 0, repli (coupes élémentaires) | 0, 6 |
| R3 | Python embarqué trop ancien ou sans modules utiles | M | M | Plugin sans dépendance, test de version en phase 0 | 0 |
| R4 | Conventions d'axes, d'unité ou de référence de section mal interprétées | E | E | Tests de lecture/écriture sur pièces réelles | 0 |
| R5 | Attribut de marqueur et recherche d'éléments CadIA non documentés | E | M | Inspection sans appel en P0-05; aucune API inconnue utilisée avant preuve | 0 |
| R6 | Identifiants Cadwork instables après réouverture ou changement de fichier | M | M | Mesurer en P0-07; conserver les rapports avant de choisir une clé de rapprochement | 0, 3 |
| R7 | Transport externe bloquant l'interface ou appelant l'API depuis un thread non sûr | M | E | P0-08 : attente synchrone de cinq secondes avec gel rapporté; aucun blocage rapporté sur le parcours manuel; contrôleurs depuis un autre fil non vérifiés | 0 |
| R8 | Licence ou modules requis incompatibles avec une distribution | F | E | Vérification documentaire et contact éditeur en P0-12; aucune conclusion juridique automatique | 0 |
