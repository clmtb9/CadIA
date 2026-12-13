# Bilan de la Phase 0 — clôture avec réserves

Date : 13 décembre 2026.

**Statut : Phase 0 close avec réserves, avec l'accord explicite de l'utilisateur le 13 décembre
2026.** La Phase 1 n'a pas été commencée et son démarrage n'a pas été demandé. Les observations
concernent Cadwork 3D 2025 build 533 et Python embarqué 3.12.7, sur l'installation et les fichiers
de test utilisés. La clôture ne démontre ni la sécurité de production ni la conformité complète au
cahier des charges initial.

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
| [P0-05 — Marqueur](P0-05.md) | L'attribut utilisateur 2 a conservé un marqueur sur une pièce après réouverture ; la recherche l'a retrouvé. Un champ configurable par projet est retenu, sans réserver l'attribut 2 par défaut ; l'exhaustivité de la recherche n'est pas vérifiée. |
| [P0-06 — Suppression et annulation](P0-06.md) | Disparition visuelle après suppression rapportée. Deux annulations n'ont pas montré de changement visible au second essai ; leur cible exacte et le regroupement des opérations ne sont pas établis. |
| [P0-07 — Identifiants](P0-07.md) | ID et GUID identiques après sauvegarde, réouverture et changement de fichier pour une pièce. Stabilité générale non démontrée ; lire un GUID peut en créer un absent. |
| [P0-08 — Communication](P0-08.md) | Clos avec réserves. Lectures, création et suppression automatiques observées en fenêtres actives ; création et suppression dans deux lancements distincts. Durée, fermeture et sécurité de production restent non vérifiées. |
| [P0-09 — Erreurs](P0-09.md) | Clos avec réserves. Une dimension nulle a renvoyé un ID malgré des erreurs natives ; une sauvegarde ultérieure a échoué, sans cause établie. Les autres erreurs et le cas sans document ne sont pas entièrement caractérisés. |
| [P0-10 — Performances](P0-10.md) | Clos avec réserve. Cent créations et marqueurs confirmés ; cent lectures et une recherche mesurées ensuite. La lecture de 1 000 éléments distincts, à froid et répétée, n'est pas mesurée. |
| [P0-11 — Assemblages et usinages](P0-11.md) | Clos avec réserves. Des noms ont été observés et comparés à la documentation sans appel de fonctions ; signatures et effets en 2025 restent non vérifiés et l'inventaire n'est pas exhaustif. |
| [P0-12 — Licences et modules](P0-12.md) | Clos avec réserves. Les licences exactes nécessaires en 2025 ne sont pas établies. Les conditions commerciales et le contact avec l'éditeur sont exclus à la demande de l'utilisateur. |

Les clôtures avec réserves sont conservées : ce bilan ne demande ni de relancer P0-08 à P0-12,
ni de répéter les mesures X et Z de la variante d'orientation P0-04.

## Points restant à suivre après la clôture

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
4. **Dossiers de suivi** : l'inventaire API, les risques et les conventions sont documentés ; les
   éventuelles lacunes et les réserves restent à suivre.
5. **Essais futurs** : aucun nouvel essai Cadwork ne sera installé, activé ou lancé sans accord préalable.

## Décision de clôture

L'utilisateur a approuvé la clôture de la Phase 0 après présentation du bilan et des réserves.
La décision et ses limites sont consignées dans [le registre des décisions](../../docs/DECISIONS.md).
La clôture n'efface pas les essais non réalisés ; le démarrage de la Phase 1 n'a pas été demandé.
