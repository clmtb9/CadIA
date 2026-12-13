# Architecture technique de CadIA

Voir le cahier des charges (`CadIA_2026_Cahier_des_charges_v2.md`), section 3.
Trois processus en v1 : API (FastAPI + Core + Engine), Link (agent local session utilisateur), Plugin (dans Cadwork).

## Conventions de Phase 0 — choix de projet

Ces conventions de projet reprennent la section 4.1 du cahier des charges et ont été acceptées
par l'utilisateur le 13 décembre 2026 avec les limites ci-dessous. Elles ne constituent pas une
preuve générale du comportement de Cadwork 2025 et ne valident pas la Phase 0.

| Sujet | Convention CadIA | Observations et limites |
|---|---|---|
| Longueurs | Millimètres en interne ; conversions explicites aux frontières. | Les dimensions lues correspondent aux valeurs affichées en mm sur les pièces des essais P0-03/P0-04 ; pas de preuve pour tous les cas. |
| Angles | Degrés dans l'interface, radians dans les calculs, avec conversion explicite. | Unité native et sens positif dans l'API Cadwork non vérifiés. |
| Repère | Repère de main droite, Z vers le haut et origine du projet alignée sur celle de Cadwork. | Directions de longueur X/Y/Z cohérentes avec les pièces de référence ; convention générale et sens des rotations non démontrés. |
| Section | Saisie `largeur × hauteur` ; axe centré par défaut, autre référence paramétrable. | Trois barres de référence sont compatibles avec un axe centré ; une orientation supplémentaire a été mesurée sur Y. L'utilisateur confirme X et Z sans nouvelle mesure détaillée. Pas de généralisation à toutes les orientations. |
| Tolérances | Égalité de coordonnées : `0,01 mm` ; collision : pénétration supérieure à `0,5 mm`, configurable ; contact toléré. | Seuils de projet proposés par le cahier des charges, pas des valeurs mesurées de Cadwork. Le seuil de `0,01 mm` a servi à l'essai P0-10, pas à une validation géométrique générale. |
| Calcul et arrondi | Calcul en `float64`, arrondi à `0,1 mm` aux frontières des contrats. | Règles de projet proposées, pas une propriété mesurée de l'API ; les valeurs lues ne sont pas nécessairement exactement égales aux valeurs nominales. |

Sources : [P0-03](../phase0/rapports/P0-03.md), [P0-04](../phase0/rapports/P0-04.md) et
[P0-10](../phase0/rapports/P0-10.md). Ne pas répéter les mesures X et Z de la variante d'orientation.

## Marqueur — choix de principe

L'utilisateur choisit un **champ configurable par projet**, à sélectionner après vérification qu'il
est libre. L'attribut utilisateur 2 a été testé en P0-05 sur une pièce ; les autres champs n'ont pas
été testés pour cet usage. Aucun champ existant ne doit être écrasé silencieusement : une valeur
occupée doit être signalée et l'opération suspendue. La recherche parmi les éléments identifiables
ne démontre pas l'absence d'un marqueur sur un élément masqué définitivement.

Le format prévu reste `cadia:<plan_id>:<operation_id>`. La configuration, la détection des conflits,
la recherche exhaustive et la réconciliation restent à concevoir et vérifier ultérieurement ;
ce choix ne prouve pas l'absence de doublons et n'autorise aucune modification Cadwork.

## Phase 1 — géométrie en SIMULATION

L'Engine traite uniquement une poutre rectangulaire centrée : `p1` et `p2` définissent
l'axe longitudinal, la projection de `p3 - p1` dans le plan normal définit la direction
de hauteur ; la largeur complète le repère. Ce choix permet un calcul déterministe en
simulation et ne démontre pas la correspondance avec toutes les orientations Cadwork.
Les boîtes orientées sont comparées par axes séparateurs ; un contact ou une pénétration
jusqu'à `0,5 mm` est toléré, sauf doublon. Les coordonnées sont limitées à ±1 milliard
de mm et les dimensions à 1 milliard de mm ; une longueur ou une distance d'orientation
inférieure ou égale à `0,01 mm` est refusée.
Avant le test d'axes séparateurs, un filtre par boîtes englobantes et un filtre pour axes
identiques écartent les pièces manifestement séparées, avec une marge de `0,01 mm` pour
limiter les erreurs numériques. Les doublons sont vérifiés avant ces filtres. La comparaison
reste quadratique dans le pire cas ; les résultats ne généralisent pas à toutes les géométries.
Pour détecter un doublon, les demi-axes correspondants sont comparés en longueur et en
orientation avec un écart maximal de `0,005 mm` à leur extrémité ; leurs centres doivent
être distants d'au plus `0,01 mm`. Ce test reste une approximation géométrique de projet.
Lorsque la largeur ou la hauteur dépasse la longueur, l'Engine émet l'avertissement
`W_SECTION_EXCEEDS_LENGTH` sans bloquer la simulation. Il est renvoyé par les points
de validation et d'exécution de l'API et enregistré dans le journal de `FakeCadwork`.

La validation ne modifie pas l'état mémorisé. `FakeCadwork` refuse les géométries invalides
et les collisions dans son état simulé ; ses identifiants, matériaux, couleurs et résultats
ne constituent pas une confirmation Cadwork. Le contrat utilise `color_id`, entier
facultatif : sans identifiant fourni, la simulation ne demande aucun changement de couleur.
Les identifiants acceptés et les couleurs correspondantes dans Cadwork ne sont pas établis.
Il n'existe aucune conversion automatique depuis le RGB.

Si l'application de la couleur échoue avec `TypeError` ou `ValueError`, ou si la lecture du
GUID simulé échoue avec `ValueError` après création, l'API signale une erreur HTTP 500
`E_SIMULATION_PARTIAL_EXECUTION` et `result_unknown`, avec l'identifiant simulé et la mention
`SIMULATION`. L'élément simulé n'est pas annulé et l'Engine n'enregistre pas l'exécution non
confirmée. Il ne faut pas relancer sans réconciliation ; aucun mécanisme automatique de
réconciliation ou de verrouillage n'est encore fourni. D'autres erreurs inattendues ne sont
pas converties en ce résultat structuré. Cela ne démontre aucun comportement de Cadwork réel.

Le remplacement de `color_rgb` est incompatible avec la version 1 : la poutre, le plan et
l'enveloppe portent désormais la version `2.0.0`. Une requête explicitement versionnée 1 ou
contenant `color_rgb` est rejetée. Pour migrer une requête, retirer le RGB et renseigner
éventuellement un `color_id` choisi en connaissance de cause ; aucune correspondance ni valeur
par défaut réelle n'est supposée. Les clients sans version explicite utilisent la version 2.

Les modèles de `contracts/plan.py` décrivent le protocole prévu ; ils ne réalisent pas
l'authentification, la signature ni la vérification d'approbation, de hash ou d'empreinte.
Ces protections et le raccordement réel restent hors de cette simulation. Les schémas JSON
et types TypeScript se régénèrent avec `python -m contracts.generate` ; les tests vérifient
leur synchronisation avec les modèles Python. Après `npm ci --ignore-scripts`,
`npm run typecheck:contracts` compile sans émission les types générés et des exemples de
contrats valides ou invalides. La compilation ne remplace pas la validation à l'exécution.
Le modèle Python refuse un statut `approved` sans hash, signataire et signature renseignés ;
le plan et son approbation ne peuvent pas être réaffectés directement. Ce contrôle vérifie
uniquement la présence des données, pas leur validité ni leur expiration. Il est également
exprimé dans le schéma JSON généré (JSON Schema 2020-12), mais pas dans les types TypeScript,
qui ne vérifient pas cette condition. Le schéma JSON exprime aussi les règles Python sur les
résultats (identifiant et absence d'erreur pour un succès ; code d'erreur non vide sinon) et
sur la correspondance entre le type d'un message et son contenu. Les types TypeScript ne
garantissent pas ces conditions. D'autres règles Python, notamment certaines validations
géométriques, ne sont pas toutes exprimées par le schéma JSON. Ces contrats ne remplacent pas
les contrôles métier et de sécurité.
