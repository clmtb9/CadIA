# Préparation de la Phase 0 — Cadwork 2025

Ces scripts sont des outils de collecte, pas un plugin CadIA ni une validation de Cadwork.
Ils n'utilisent aucun paquet tiers et n'accèdent pas à Internet. P0-03 et P0-05 tentent
d'importer les modules contrôleurs décrits dans la [documentation Cadwork](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/)
pour inspecter leurs noms ou réaliser les essais. P0-03 appelle des fonctions documentées en lecture seule sur
une unique pièce sélectionnée. Pour les points et axes, il importe également le module
`cadwork`; la conversion des points a fonctionné sur une pièce avec Cadwork 2025 build 533.
Les fonctions appelées sont répertoriées dans [`docs/CADWORK_API.md`](../docs/CADWORK_API.md).

## Avant chaque essai réel

1. Utiliser uniquement le fichier de test vide `TestPython.3d`, jamais un projet client.
2. Faire une copie de sauvegarde, ouvrir cette copie dans Cadwork 2025 et confirmer qu'elle est
   vide, sauf la pièce de test pour P0-03 et P0-05. Les essais P0-04, P0-06, P0-09 et P0-10 sont bloqués tant que leur constante de
   confirmation n'a pas été modifiée dans le script.
3. Les scripts de création appliquent la couleur Cadwork 5 comme repère temporaire et consignent
   les IDs créés. Ce n'est **pas** un marqueur persistant `CADIA_TEST`; aucun mécanisme de
   marquage texte n'est actuellement vérifié. N'exécuter ces scripts qu'après avoir confirmé
   l'absence de données à préserver. Ils ne suppriment que les IDs créés par leur propre exécution.
4. Exécuter un seul script à la fois depuis le lanceur Python de Cadwork. Le nom exact du menu et
   le chemin de rechargement sont à relever dans P0-02; ils ne sont pas supposés ici.
5. Copier la sortie brute dans le rapport correspondant sous `phase0/rapports/`, compléter les
   observations manuelles et envoyer les rapports avant toute décision de Phase 1.

Pour les scripts purement locaux, la commande depuis la racine du dépôt est, par exemple :

```powershell
python phase0\P0-08\P0-08.py
```

Cette commande locale ne teste pas l'intégration à Cadwork. Pour les essais Cadwork, sélectionner
le fichier `.py` depuis le mécanisme de lancement identifié en P0-02.

## Essais et scripts

| Essai | Script | Action |
|---|---|---|
| P0-01 | `P0-01\P0-01.py` | Python embarqué, chemin, version, modules standard présents |
| P0-02 | `P0-02\P0-02.py` | Horodatage, chemin, sortie console; relever lancement/rechargement manuellement |
| P0-03 | `P0-03\P0-03.py` | Inspecte les contrôleurs, lit l'ID, les attributs, les dimensions et les axes d'une pièce |
| P0-04 | `P0-04\P0-04.py` | Trois poutres de test X/Y/Z, section 200 × 400; activation explicite |
| P0-05 | `P0-05\P0-05.py` | Écrit après confirmation ou recherche un marqueur dans l'attribut utilisateur 2 |
| P0-06 | `P0-06\P0-06.py` | Crée puis supprime uniquement sa poutre; Ctrl+Z est observé manuellement |
| P0-07 | `P0-07\P0-07.py` | Relit le GUID d'un ID saisi manuellement; peut créer un GUID absent selon la documentation |
| P0-08 | `P0-08\P0-08.py` | Mesure socket loopback et file temporaire locale; aucun accès externe |
| P0-09 | `P0-09\P0-09.py` | Dimensions nulles (activation explicite) et ID inexistant |
| P0-10 | `P0-10\P0-10.py` | Crée/lit/supprime 100 poutres; identifie les limites du test à 1000 éléments |
| P0-11 | `P0-11\P0-11.py` | Inventorie les noms exposés déjà chargés, sans appeler de fonction |
| P0-12 | `P0-12\P0-12.py` | Affiche la liste de vérification licence/modules/distribution |

Tous les rapports sont des modèles dans `rapports/P0-XX.md`. « Non vérifié » reste le statut de
toute fonction non prouvée par la documentation ou un essai Cadwork réel.
Chaque fichier racine `P0-XX.py` a une copie identique dans `phase0\P0-XX\P0-XX.py`; lancer de
préférence cette copie classée par dossier.

## Format des journaux

Chaque script encadre sa sortie par des lignes `====`, avec `>>> CADIA PHASE 0 / P0-XX - ...`
au début et `<<< FIN ...` à la fin, même si le script échoue. La console Cadwork affiche les codes
ANSI comme du texte; ils sont donc volontairement absents. Aucune fonction CwAPI3D de couleur
console n'est utilisée sans documentation et vérification.

## Séquence manuelle dans Cadwork 2025

1. **P0-01** — Dans le fichier de test, lancer `P0-01\P0-01.py` depuis le lanceur Python.
   Reporter la version Cadwork relevée dans l'interface et toute la sortie du script.
2. **P0-02** — Lancer `P0-02\P0-02.py` deux fois. Noter le menu/chemin exact, la sortie,
   les erreurs, le rechargement, puis répéter après fermeture et avec une boîte de dialogue ouverte.
3. **P0-03** — Sélectionner une seule pièce de test et lancer `P0-03\P0-03.py`. Comparer
   les attributs, dimensions et axes avec l'interface. Relever unités et repère dans
   l'interface. Ne pas appeler de fonction listée seulement comme candidate.
4. **P0-04** — Vérifier sauvegarde et fichier vide; modifier la constante `CONFIRMATION` au début
   du script; lancer `P0-04\P0-04.py`. Noter chaque ID, mesurer les trois axes et les
   arêtes de section. Les éléments ne sont pas automatiquement supprimés pour permettre la lecture.
5. **P0-05** — Sur une copie sauvegardée du fichier de test, sélectionner une seule pièce et
   vérifier que son attribut utilisateur 2 est vide. Dans `P0-05\P0-05.py`, définir
   `ACTION = "ECRIRE"` et `CONFIRMATION = "COPIE_TEST_SAUVEGARDEE"`, puis lancer le script.
   Il refuse d'écraser une valeur non vide et vérifie immédiatement la valeur écrite.
   Après l'essai, remettre `ACTION = "RECHERCHER"` et `CONFIRMATION = ""`, sauvegarder et
   fermer le fichier de test, le rouvrir, puis relancer le script pour rechercher le marqueur.
   La recherche peut omettre les éléments masqués définitivement; aucune suppression automatique
   n'est effectuée. Cet essai ne valide pas encore le marquage de production.
6. **P0-06** — Après sauvegarde/copie, modifier la constante de confirmation puis lancer
   `P0-06\P0-06.py`. Dans Cadwork, tester Ctrl+Z et noter exactement l'état après chaque
   annulation. Ce script crée puis supprime uniquement sa propre pièce.
7. **P0-07** — Copier un ID du rapport P0-04 dans `ELEMENT_ID` de `P0-07\P0-07.py`; lancer avant sauvegarde,
   après sauvegarde, après fermeture/réouverture, puis après ouverture d'un autre fichier et retour.
8. **P0-08** — Lancer `P0-08\P0-08.py` depuis le Python embarqué pour mesurer le loopback.
   Ensuite tester séparément socket/file/déclenchement manuel dans Cadwork; ne pas interpréter le
   test local comme une preuve de sûreté des threads ou de fluidité.
9. **P0-09** — Dans une copie vide, modifier `CONFIRMATION` puis lancer le cas dimension 0 et ID
   inexistant. Noter type et texte exacts; tester « aucun document » manuellement, sans inventer
   de fonction de connexion.
10. **P0-10** — Seulement dans une copie vide sauvegardée, activer la constante de confirmation et
    lancer `P0-10\P0-10.py`. Le script supprime dans son `finally` les IDs qu'il a reçus.
    Les mesures de 1000 éléments et de recherche par marqueur restent manuelles/non vérifiées.
11. **P0-11** — Lancer `P0-11\P0-11.py`; comparer les noms affichés à la
    documentation officielle. Ne cliquer/appeler aucune fonction d'assemblage ou d'usinage.
12. **P0-12** — Lancer `P0-12\P0-12.py`, puis obtenir les réponses officielles de
    l'éditeur sur les licences, modules, conditions et distribution. Le script ne fournit aucun
    avis juridique.

Pour tous les essais, remplir le rapport portant le même numéro et inclure la sortie brute.
Les chemins/menus précis propres à l'installation et les fonctions CwAPI3D non répertoriées restent
à identifier; ne les devinez pas.
