# Registre des risques (CadIA)

Voir cahier des charges section 9.

| # | Risque | P | I | Mesure | Phase |
|---|---|---|---|---|---|
| R1 | L'API Cadwork ne permet pas de recevoir des commandes en continu | M | E | Phase 0, `PluginTransport`, plan B « mode fichier / déclenchement manuel », go/no-go | 0 |
| R2 | Fonctions d'assemblage/usinage absentes de l'API | E | M | Inventaire en phase 0, repli (coupes élémentaires) | 0, 6 |
| R3 | Python embarqué trop ancien ou sans modules utiles | M | M | Plugin sans dépendance, test de version en phase 0 | 0 |
| R4 | Conventions d'axes, d'unité ou de référence de section mal interprétées | E | E | Tests de lecture/écriture sur pièces réelles | 0 |
