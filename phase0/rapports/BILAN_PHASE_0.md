# Bilan de la Phase 0 — projet de décision

Date : 13 décembre 2026.

**Statut : préparé pour discussion. La Phase 0 n'est pas encore validée.** Ce bilan ne donne pas
la permission de commencer la Phase 1. Les observations concernent Cadwork 3D 2025 build 533 et
Python embarqué 3.12.7, sur l'installation et les fichiers de test utilisés.

## Résumé simple

Cadwork a exécuté des scripts de test. Nous avons notamment lu des pièces, créé des poutres,
retrouvé un marqueur après réouverture et échangé des demandes par fichiers. Cela démontre la
faisabilité de ces essais précis, pas le fonctionnement complet ou la sécurité d'un produit.
Un parcours création, marquage, relecture, recherche puis suppression a été observé sur une même
pièce à partir de demandes externes, avec deux fenêtres et deux lancements distincts. La fluidité
pendant les appels n'a pas été mesurée ; ces observations ne prouvent pas le critère de fonctionnement
sans gêne dans toutes les situations.

Le principal point de vigilance est la communication : des demandes automatiques ont été traitées
pendant une fenêtre active du plugin, mais ni un fonctionnement durable ni une réception après la
fin du plugin ne sont démontrés. Une attente synchrone de cinq secondes a figé l'interface pendant
l'essai. Le mode automatique par fichiers pendant une fenêtre active a été retenu pour la suite,
avec ces réserves ; ce choix ne valide pas à lui seul un transport de production.

## Résultats des essais

| Essai | Résultat et limites |
|---|---|
| [P0-01 — Environnement](P0-01.md) | Version et Python confirmés ; modules standard inspectés signalés présents. Ajout de paquets et droits associés non confirmés. |
| [P0-02 — Lancement](P0-02.md) | Lancement, console et rechargement d'un script existant observés. Fermeture et dialogue ouverts non testés dans cet essai. |
| [P0-03 — Lecture](P0-03.md) | Sélection, dimensions, attributs et axes lus sur des pièces de test. Les conventions générales et autres cas restent partiels. |
| [P0-04 — Poutres](P0-04.md) | Poutres X/Y/Z créées et dimensions observées ; mesures compatibles avec un axe centré dans les cas de référence. Une autre orientation a été mesurée sur Y ; l'utilisateur confirme X et Z et demande de ne pas répéter leurs mesures. Ce résultat ne généralise pas à toutes les orientations. |
| [P0-05 — Marqueur](P0-05.md) | L'attribut utilisateur 2 a conservé un marqueur sur une pièce après réouverture ; la recherche l'a retrouvé. Son usage en production n'est pas décidé et l'exhaustivité de la recherche n'est pas vérifiée. |
| [P0-06 — Suppression et annulation](P0-06.md) | Disparition visuelle après suppression rapportée. Deux annulations n'ont pas montré de changement visible au second essai ; leur cible exacte et le regroupement des opérations ne sont pas établis. |
| [P0-07 — Identifiants](P0-07.md) | ID et GUID identiques après sauvegarde, réouverture et changement de fichier pour une pièce. Stabilité générale non démontrée ; lire un GUID peut en créer un absent. |
| [P0-08 — Communication](P0-08.md) | Clos avec réserves. Lectures, création et suppression automatiques observées en fenêtres actives ; création et suppression dans deux lancements distincts. Durée, fermeture et sécurité de production restent non vérifiées. |
| [P0-09 — Erreurs](P0-09.md) | Clos avec réserves. Une dimension nulle a renvoyé un ID malgré des erreurs natives ; une sauvegarde ultérieure a échoué, sans cause établie. Les autres erreurs et le cas sans document ne sont pas entièrement caractérisés. |
| [P0-10 — Performances](P0-10.md) | Clos avec réserve. Cent créations et marqueurs confirmés ; cent lectures et une recherche mesurées ensuite. La lecture de 1 000 éléments distincts, à froid et répétée, n'est pas mesurée. |
| [P0-11 — Assemblages et usinages](P0-11.md) | Clos avec réserves. Des noms ont été observés et comparés à la documentation sans appel de fonctions ; signatures et effets en 2025 restent non vérifiés et l'inventaire n'est pas exhaustif. |
| [P0-12 — Licences et modules](P0-12.md) | Clos avec réserves. Les licences exactes nécessaires en 2025 ne sont pas établies. Les conditions commerciales et le contact avec l'éditeur sont exclus à la demande de l'utilisateur. |

Les clôtures avec réserves sont conservées : ce bilan ne demande ni de relancer P0-08 à P0-12,
ni de répéter les mesures X et Z de la variante d'orientation P0-04.

## Points restant à préparer pour une décision

1. **Conventions et marqueur** : les conventions de projet sont acceptées avec leurs limites et
   consignées dans [l'architecture](../../docs/ARCHITECTURE.md). Elles ne prouvent pas le comportement
   général de Cadwork.
   L'utilisateur choisit un champ de marquage configurable par projet, à vérifier libre ; seuls
   les essais avec l'attribut utilisateur 2 sont observés.
2. **Annulation et sécurité** : décider comment traiter l'incertitude sur Ctrl+Z ; ne pas promettre
   qu'une action Cadwork est annulable. Une dimension invalide doit être rejetée avant appel.
3. **Enregistrements de référence** : des extraits sont transcrits depuis les rapports dans
   `tests/fixtures/cadwork_recordings/`, avec provenance et limites. Ce ne sont ni des journaux bruts
   complets ni un système de rejeu testé ; leur utilisation future reste à définir.
4. **Dossiers de suivi** : l'inventaire API, les risques et les conventions proposées sont documentés ;
   examiner les éventuelles lacunes avant décision. Les résultats et réserves doivent rester traçables.
5. **Décision explicite** : présenter les choix ci-dessous et consigner la décision de l'utilisateur.
   Aucun nouvel essai Cadwork ne sera installé, activé ou lancé sans son accord préalable.

## Choix pour la décision finale

- **Poursuivre avec réserves** : accepter explicitement les limites ci-dessus pour une suite de
  développement encadrée. Cela ne démontre ni sécurité de production ni conformité complète au
  cahier des charges initial ; le périmètre et les risques acceptés devront être consignés.
- **Attendre** : compléter d'abord les documents, les décisions ou les vérifications que
  l'utilisateur juge nécessaires.
- **Arrêter ou revoir le projet** si les limites ne sont pas acceptables.

Le passage à la Phase 1 exige la fin de la Phase 0 et l'approbation explicite de l'utilisateur.
