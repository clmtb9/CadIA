# Préparation de la Phase 0 — Cadwork 2025

Ces scripts sont des outils de collecte, pas un plugin CadIA ni une validation de Cadwork.
Ils n'utilisent aucun paquet tiers et n'accèdent pas à Internet. P0-03 et P0-05 tentent
d'importer les modules contrôleurs décrits dans la [documentation Cadwork](https://docs.cadwork.com/projects/cwapi3dpython/en/latest/)
pour inspecter leurs noms ou réaliser les essais. P0-03 appelle des fonctions documentées en lecture seule sur
une unique pièce sélectionnée. Pour les points et axes, il importe également le module
`cadwork`; la conversion des points a fonctionné sur une pièce avec Cadwork 2025 build 533.
Les fonctions appelées sont répertoriées dans [`docs/CADWORK_API.md`](../docs/CADWORK_API.md).

## Avant chaque essai réel

1. Utiliser uniquement un fichier de test, jamais un projet client. Le fichier utilisé pour
   P0-05 contient déjà une pièce : il n'est pas vide et ne convient pas à P0-04.
2. Faire une copie de sauvegarde, ouvrir cette copie dans Cadwork 2025 et confirmer qu'elle est
   vide, sauf la pièce de test pour P0-03 et P0-05. Les essais P0-04, P0-06, P0-09 et P0-10 sont bloqués tant que leur constante de
   confirmation n'a pas été modifiée dans le script.
3. P0-04 tente de marquer chaque pièce créée `CADIA_TEST` dans son attribut utilisateur 2 et
   relit cet attribut. Une panne entre la création et le marquage peut laisser une pièce non
   marquée : ce n'est pas une opération atomique. P0-04 ne supprime rien automatiquement.
   P0-06 supprime volontairement la pièce qu'il vient de créer, après contrôle de son ID, sans
   nettoyage ni nouvelle tentative en cas d'erreur. P0-10 marque aussi chaque pièce et ne supprime
   rien automatiquement ; une pièce peut subsister non marquée si une erreur interrompt l'essai.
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

### Diagnostic d'export 2D

`export_2d_diagnostic.py` est suspendu : l'utilisateur a rapporté un blocage de Cadwork après
un appel d'export natif vers le presse-papiers 2D n° 5, sans message de fin. Échap ne l'a pas
débloqué; la cause est inconnue. Le presse-papiers a été rapporté vide, mais son état final n'est
pas confirmé. Le script ne lance plus d'export. Le résultat souhaité et la conservation des
couleurs, remplissages, opacité, noms et longueurs restent non vérifiés.

## Essais et scripts

| Essai | Script | Action |
|---|---|---|
| P0-01 | `P0-01\P0-01.py` | Python embarqué, chemin, version, modules standard présents |
| P0-02 | `P0-02\P0-02.py` | Horodatage, chemin, sortie console; relever lancement/rechargement manuellement |
| P0-03 | `P0-03\P0-03.py` | Inspecte les contrôleurs, lit l'ID, les attributs, les dimensions et les axes d'une pièce |
| P0-04 | `P0-04\P0-04.py` | Trois poutres de test X/Y/Z, section 200 × 400; variante d'orientation et activation explicite |
| P0-05 | `P0-05\P0-05.py` | Écrit après confirmation ou recherche un marqueur dans l'attribut utilisateur 2 |
| P0-06 | `P0-06\P0-06.py` | Crée puis supprime uniquement sa poutre; Ctrl+Z est observé manuellement |
| P0-07 | `P0-07\P0-07.py` | Relit le GUID d'un ID saisi et sélectionné; peut créer un GUID absent selon la documentation |
| P0-08 | `P0-08\P0-08.py` | Mesure socket loopback et file temporaire locale; aucun accès externe |
| P0-09 | `P0-09\P0-09.py` | Dimensions nulles (activation explicite) et ID inexistant |
| P0-10 | `P0-10\P0-10.py` | Crée et marque 100 poutres sans suppression automatique ; mesure 100 lectures et une recherche |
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
4. **P0-04** — Ne pas lancer l'ancienne copie installée. Créer un nouveau fichier de test
   distinct et vide, jamais une copie du fichier P0-05 contenant la pièce. L'enregistrer sous
   un nom propre à P0-04, puis en sauvegarder une deuxième copie distincte avant l'essai.
   Ouvrir le fichier de travail P0-04 et vérifier son nom et son contenu; une vue vide ne
   démontre pas à elle seule l'absence d'éléments masqués. En cas de doute, arrêter.
   Après vérification et accord explicite, remplacer la copie installée par le script du dépôt.
   Le script est bloqué par défaut : son activation nécessite de modifier `CONFIRMATION` en
   `COPIE_P0_04_VIDE_ET_SAUVEGARDEE` dans la copie installée. Vérifier de nouveau le fichier
   ouvert avant de le lancer une seule fois, puis remettre `CONFIRMATION` à `""`.
   Noter les IDs et mesurer axes et arêtes. En cas d'erreur, ne pas relancer ni supprimer :
   conserver et transmettre toute la sortie, car une pièce peut exister sans ID ni marqueur.
   Le contrôle des éléments identifiables exclut les éléments masqués définitivement; il ne
   prouve pas que le fichier est vide. Le nom du document n'est pas vérifié par le script.
   Pour l'essai complémentaire, préparer un **nouveau fichier vide** et sa sauvegarde distincte,
   sans modifier ni remplacer les fichiers des essais précédents. Après accord explicite, installer
   la version révisée et choisir `ESSAI = "ORIENTATION"` dans la copie installée. Les trois cas
   reprennent les dimensions et les points de départ et d'arrivée de l'essai `REFERENCE` mais
   changent chacun le troisième point. Comparer les axes et arêtes par les mesures Cadwork, sans
   anticiper le résultat. Les observations sont consignées dans le rapport. Remettre ensuite
   `CONFIRMATION = ""` et `ESSAI = "REFERENCE"` dans la copie installée.
5. **P0-05** — Sur une copie sauvegardée du fichier de test, sélectionner une seule pièce et
   vérifier que son attribut utilisateur 2 est vide. Dans `P0-05\P0-05.py`, définir
   `ACTION = "ECRIRE"` et `CONFIRMATION = "COPIE_TEST_SAUVEGARDEE"`, puis lancer le script.
   Il refuse d'écraser une valeur non vide et vérifie immédiatement la valeur écrite.
   Après l'essai, remettre `ACTION = "RECHERCHER"` et `CONFIRMATION = ""`, sauvegarder et
   fermer le fichier de test, le rouvrir, puis relancer le script pour rechercher le marqueur.
   La recherche peut omettre les éléments masqués définitivement; aucune suppression automatique
   n'est effectuée. Cet essai ne valide pas encore le marquage de production.
6. **P0-06** — Ne pas lancer l'ancienne copie installée. Préparer un nouveau fichier de test
   distinct et vide et une sauvegarde séparée. Après vérification et accord explicite, remplacer
   la copie installée par la version révisée et activer `CONFIRMATION` avec la valeur
   `COPIE_P0_06_VIDE_ET_SAUVEGARDEE`. Le script refuse tout élément identifiable présent, crée
   une pièce puis demande une seule fois sa suppression après contrôle de l'ID. Les éléments
   masqués définitivement ne sont pas forcément identifiables et le nom du fichier ouvert n'est
   pas contrôlé. En cas d'erreur, ne rien supprimer ni relancer et transmettre toute la sortie :
   la création ou la suppression peut avoir eu lieu malgré l'erreur. Si l'appel se termine,
   vérifier visuellement l'état, remettre la confirmation à `""`, puis faire Ctrl+Z une fois et
   noter l'état avant un éventuel deuxième Ctrl+Z. La couleur et le GUID ne sont pas demandés,
   pour limiter les opérations sur l'historique; leur comportement n'est pas testé ici.
7. **P0-07** — Préparer une copie de travail distincte d'un fichier contenant une pièce de test,
   ainsi qu'une sauvegarde séparée. Relever son ID dans cette copie avec P0-03 : ne pas supposer
   que l'ID d'un autre fichier y est conservé. Après accord explicite, installer la version révisée
   et inscrire cet ID dans `ELEMENT_ID` de la copie installée. Sélectionner uniquement la pièce et
   lancer dans la copie de travail avant sauvegarde, après sauvegarde, après fermeture/réouverture,
   puis après ouverture d'un autre fichier et retour. Ne jamais lancer dans l'autre fichier. La
   lecture peut créer et enregistrer un GUID absent : ce n'est pas nécessairement une lecture seule.
   Si la sélection ne correspond plus à l'ID, le script s'arrête; cela ne prouve pas à lui seul un
   changement d'ID. Ne pas modifier l'ID automatiquement; relever le contexte et toute la sortie.
8. **P0-08** — Après accord explicite, installer puis lancer `P0-08\P0-08.py` dans Cadwork pour
   mesurer un échange socket `127.0.0.1` au sein du même processus et une écriture/lecture de
   fichier temporaire. Le test vérifie les messages reçus mais ne communique pas avec un autre
   processus et ne teste aucune fonction Cadwork. Tester ensuite séparément les options
   socket/file/déclenchement manuel; ne pas interpréter ce premier test comme une preuve de
   transport entre processus, de sûreté des threads ou de fluidité. Une variante
   `ESSAI = "PROCESSUS"` a été testée une fois dans Cadwork : après accord explicite et
   installation de la version révisée, elle lance le Python externe indiqué dans
   `PYTHON_EXTERNE`, échange un message sur `127.0.0.1` avec ce processus enfant et l'arrête.
   La durée affichée inclut le démarrage du Python externe; elle ne mesure pas uniquement la
   latence du transport. Aucun contrôleur Cadwork n'est appelé et l'interface peut être bloquée
   pendant l'essai. Ce test n'établit ni la fluidité ni un transport Link autonome ou sécurisé.
   Une variante à `ATTENTE_SECONDES = 5` a été testée dans Cadwork : l'utilisateur a rapporté
   un gel pendant l'attente puis le retour de la réactivité. Elle maintient l'attente pendant que
   l'utilisateur essaie de faire pivoter la vue sans déplacer de pièce; ne pas généraliser à
   d'autres mécanismes.
   Une variante expérimentale `ESSAI = "THREAD"` démarre un fil Python séparé qui attend cinq
   secondes avant d'écrire un résultat dans un fichier temporaire dont le chemin est affiché.
   Elle ne teste ni les contrôleurs Cadwork ni un transport. Dans un essai, le script a affiché sa
   fin et l'utilisateur a rapporté une rotation sans gel, mais le fichier était encore `EN ATTENTE`
   après cinq secondes : la fin du fil n'est pas confirmée et la cause n'est pas connue.
   Une variante diagnostique écrit `DÉMARRÉ` dans le fil séparé, puis `TERMINÉ` après cinq
   secondes; le script attend au maximum deux secondes la confirmation du démarrage. Lors d'un
   essai dans Cadwork, le démarrage a été confirmé et l'utilisateur a pu tourner la vue; le
   fichier indiquait toujours `DÉMARRÉ` après cinq secondes. La fin et la cause restent inconnues.
   Enregistrer le document avant l'essai et ne pas fermer Cadwork pendant les cinq secondes.
   Après l'essai, remettre `ESSAI = "LOCAL"`, `PYTHON_EXTERNE = ""` et `ATTENTE_SECONDES = 0`
   dans la copie installée.
   Diagnostic testé une fois dans Cadwork : `python -u phase0\P0-08\P0-08.py
   --p0-08-observer-thread` crée une demande et attend le lancement pendant 15 minutes au plus.
   Après accord explicite pour l'installation et l'activation, configurer uniquement la copie
   installée avec `ESSAI = "THREAD_DIAGNOSTIC"` et le dossier affiché dans `DOSSIER_FICHIER`.
   L'utilisateur lance une fois le plugin sur un fichier de test sauvegardé, essaie de tourner la
   vue et laisse Cadwork ouvert. Sans attendre le fil, le plugin rend la main; le fil tente d'écrire
   des marqueurs distincts au départ, puis après environ 1, 3 et 6 secondes. Le processus externe
   affiche les étapes observées pendant 10 secondes à partir de la détection du départ. Relever les
   deux sorties et l'ordre entre la fin du plugin et les étapes; ne pas relancer en cas d'erreur.
   Une étape absente ne permet pas de déterminer la cause. Aucun contrôleur Cadwork n'est utilisé :
   l'essai ne démontre ni transport automatique ni sûreté des contrôleurs dans un autre fil.
   Lors de l'essai réel, seul le démarrage a été observé pendant 10 secondes; l'utilisateur a
   confirmé pouvoir tourner la vue. Les sorties ne permettent pas d'établir l'ordre précis entre
   la fin du plugin et la détection du démarrage.
   Remettre ensuite la copie installée en mode `LOCAL`, avec `DOSSIER_FICHIER = ""`.
   Variante témoin `ESSAI = "THREAD_TEMOIN"` testée une fois dans Cadwork : même
   observateur externe et même demande, mais le plugin attend au maximum 2 secondes la confirmation
   que le fil a écrit l'étape après 1 seconde. La vue peut être figée pendant cette attente.
   Une confirmation prouve seulement que cette étape a été atteinte pendant que le plugin était
   actif, pas la cause du résultat précédent ni la sûreté des contrôleurs. L'observateur continue
   à surveiller les étapes après 3 et 6 secondes. Demander un accord explicite avant installation
   et activation; après l'essai, remettre la copie installée en mode `LOCAL` et vider
   `DOSSIER_FICHIER`. Lors de l'essai réel, la console a confirmé l'étape après une seconde pendant
   que le plugin attendait; les étapes après 3 et 6 secondes n'ont pas été observées dans le délai.
   La fluidité de la vue pendant l'attente n'a pas été confirmée.
   Variante `ESSAI = "INSPECTION_EVENTS"` testée une fois dans Cadwork : elle liste les
   noms liés aux événements dans `cadwork` et les contrôleurs déjà chargés, sans importer ni
   appeler de fonction Cadwork. Aucun nom trouvé ne confirme qu'il fonctionne, et une absence de
   résultat ne prouve pas qu'un mécanisme n'existe pas. L'essai réel n'a trouvé aucun nom candidat
   dans les modules déjà chargés; il n'établit pas quels modules étaient absents. Accord explicite
   requis avant installation et activation; après l'essai, remettre la copie installée en mode `LOCAL`.
   Variante `ESSAI = "FENETRE_TK"` testée une fois dans Cadwork : ouvre une fenêtre Tk
   et prévoit sa fermeture par minuteur après 3 secondes. L'utilisateur essaie de tourner la vue;
   la fenêtre peut être fermée manuellement, ce qui est indiqué dans la sortie. L'attente peut
   figer Cadwork et une erreur peut durer plus longtemps que prévu : sauvegarder son travail et
   arrêter l'essai en cas d'anomalie. Aucun contrôleur Cadwork, autre fil ni transport automatique
   n'est testé. Une fermeture par minuteur a été observée après 4,281 secondes pour une durée
   prévue de 3 secondes; l'utilisateur a pu tourner la vue. Une durée maximale n'est pas garantie.
   Accord explicite requis avant installation et activation; remettre ensuite la copie installée
   en mode `LOCAL`.
   Variante `ESSAI = "FENETRE_AUTO"` testée une fois dans Cadwork : l'observateur
   `python -u phase0\P0-08\P0-08.py --p0-08-attendre-auto` prépare un dossier unique et attend
   le plugin pendant 15 minutes. Après accord explicite, configurer uniquement la copie installée
   avec ce dossier dans `DOSSIER_FICHIER` et lancer une fois dans Cadwork. Après le signal de
   disponibilité du plugin, le processus externe dépose une demande prédéfinie; le plugin la
   surveille périodiquement dans la boucle Tk et écrit une réponse sans second clic. La fenêtre
   prévoit sa fermeture après 8 secondes; le délai peut être plus long et la vue peut se figer.
   L'utilisateur observe la vue, puis le processus externe vérifie la réponse et mesure le temps
   depuis le dépôt de la demande. L'essai n'appelle aucun contrôleur, n'exécute aucun code reçu et
   n'établit ni sécurité de production ni fluidité générale. Lors de l'essai réel, la réponse a
   été vérifiée en `219,0 ms` depuis le dépôt de la demande, la vue pouvait tourner et la fenêtre
   s'est fermée après `8,375 s`; aucun contrôleur n'était utilisé. En cas d'erreur, ne pas relancer;
   remettre ensuite la copie installée en mode `LOCAL` et vider `DOSSIER_FICHIER`.
   Variante `ESSAI = "FENETRE_AUTO_LECTURE"` testée une fois dans Cadwork : l'observateur
   `python -u phase0\P0-08\P0-08.py --p0-08-attendre-auto-lecture` prépare la demande. Après accord
   explicite, configurer uniquement la copie installée avec le dossier affiché et lancer une fois
   sur une pièce de test sélectionnée. L'utilisateur ne manipule pas Cadwork pendant la lecture;
   le plugin vérifie que le rappel utilise le même fil Python que son lancement, puis lit l'ID et
   les dimensions avec les contrôleurs documentés. Après la fin de la lecture, l'utilisateur peut
   essayer de tourner la vue. La fenêtre prévoit sa fermeture après 8 secondes sans délai maximal
   garanti. L'observateur vérifie la réponse et l'utilisateur compare les dimensions. L'essai peut
   figer ou fermer Cadwork : sauvegarder son travail. Il ne démontre ni sécurité générale des
   contrôleurs dans cette boucle, ni transport de production, ni exécution après fin du plugin.
   L'essai réel a lu l'ID `414771525` et `100 × 200 × 2150 mm` en `312,0 ms` depuis le dépôt
   de la demande, réponse vérifiée extérieurement; l'utilisateur a confirmé les dimensions et
   tourné la vue après lecture. La fenêtre s'est fermée après `8,031 s`. En cas d'erreur, ne pas
   relancer; remettre ensuite la copie installée en mode `LOCAL`.
   Variante `ESSAI = "FENETRE_AUTO_LECTURES"` testée une fois dans Cadwork : l'observateur
   `python -u phase0\P0-08\P0-08.py --p0-08-attendre-auto-lectures` prépare un dossier unique,
   puis envoie trois demandes de lecture successives pendant une seule fenêtre. Les demandes et
   réponses portent chacune un fichier distinct et la pièce ainsi que ses dimensions doivent rester
   identiques. Après accord explicite, lancer une fois sur une pièce sélectionnée; ne pas manipuler
   Cadwork avant le message indiquant la fin des trois lectures, puis essayer de tourner la vue.
   La fenêtre prévoit sa fermeture après 15 secondes, sans limite garantie. Un gel ou une fermeture
   inattendue reste possible; sauvegarder le travail avant l'essai. Les réponses et leurs temps
   sont vérifiés séparément par le processus externe. En cas d'erreur, ne pas relancer. Cet essai
   ne démontre ni sécurité de production ni fonctionnement après la fermeture du plugin. L'essai
   réel a vérifié trois lectures identiques avec des temps externes de `203,0`, `203,0` et
   `219,0 ms`; la vue tournait après les lectures et la fenêtre s'est fermée après `15,0 s`.
   Remettre ensuite la copie installée en mode `LOCAL`.
   Variante `ESSAI = "FENETRE_AUTO_CREATION"` testée une fois dans Cadwork : après accord
   explicite pour l'installation, l'activation et la création, l'observateur
   `python -u phase0\P0-08\P0-08.py --p0-08-attendre-auto-creation` prépare un dossier unique et
   attend le plugin. Configurer uniquement la copie installée avec ce dossier et
   `CONFIRMATION_CREATION = "COPIE_VIDE_ET_SAUVEGARDEE"`. Utiliser un fichier de test distinct,
   vide y compris les éléments masqués et sauvegardé séparément : le contrôle des IDs identifiables
   ne détecte pas nécessairement les éléments masqués définitivement. Après un lancement du plugin,
   la fenêtre Tk attend une demande puis crée une poutre de `100 × 200 × 1500 mm`, la marque, relit
   ses dimensions et recherche son marqueur. L'observateur vérifie la réponse et l'utilisateur
   contrôle la pièce. Ne pas manipuler la vue avant l'annonce de fin de création. La fermeture est
   prévue après 15 secondes, sans limite garantie. Un gel ou une fermeture inattendue reste possible.
   En cas d'erreur ou de délai dépassé, ne pas relancer ni supprimer : une pièce non marquée peut
   exister. Aucune suppression n'est incluse; elle exige une autorisation distincte. Remettre ensuite
   la copie installée en mode `LOCAL` et vider le dossier et la confirmation de création, après accord.
   Lors de l'essai réel, la réponse a été vérifiée en `313,0 ms`, l'utilisateur a confirmé les
   dimensions et tourné la vue après la création; la fenêtre s'est fermée après `15,282 s`.
   La copie installée a été remise en mode `LOCAL` et vérifiée identique au dépôt. Cet essai ne
   prouve ni transport de production ni fonctionnement après la fin du plugin.
   Variante `ESSAI = "FENETRE_AUTO_SUPPRESSION"` testée une fois dans Cadwork : après
   autorisations distinctes, l'observateur `python -u phase0\P0-08\P0-08.py
   --p0-08-attendre-auto-suppression "DOSSIER_CREATION" ID_AUTORISE` vérifie la réponse de
   création, prépare un dossier unique et attend le plugin. Configurer uniquement la copie
   installée avec ce dossier, `CONFIRMATION_SUPPRESSION = "SUPPRIMER_PIECE_TEST_CONFIRME"` et
   `ID_SUPPRESSION_AUTORISE` égal à l'ID explicitement approuvé. Dans le même fichier de test,
   sauvegardé séparément, sélectionner uniquement la pièce. Après un seul lancement du plugin,
   la fenêtre reçoit la demande et vérifie l'ID autorisé, la sélection, les IDs identifiables, le
   marqueur et les dimensions avant suppression. Elle vérifie ensuite l'absence de l'ID identifiable;
   le processus externe contrôle la réponse et l'utilisateur vérifie la disparition visuelle.
   Ne pas manipuler la vue avant l'annonce de fin de suppression. La fermeture est prévue après
   15 secondes sans limite garantie. Un gel ou une fermeture inattendue reste possible. En cas
   d'erreur, ne pas relancer : la pièce peut avoir été supprimée. Le nom du fichier ouvert n'est
   pas vérifié et les éléments masqués définitivement ne sont pas inclus dans la liste des IDs
   identifiables. Remettre ensuite la copie installée en mode `LOCAL`, avec dossier, confirmation
   et ID de suppression remis aux valeurs du dépôt, après accord. Lors de l'essai réel, l'ID
   `414789472` était absent des identifiables après l'appel et l'utilisateur a confirmé la
   disparition et la rotation de la vue après l'opération. La réponse externe a été vérifiée
   en `203,0 ms` et la fenêtre s'est fermée après `15,0 s`; la copie installée a été remise en
   mode `LOCAL` et vérifiée identique au dépôt. L'essai ne valide pas la sécurité de production.
   Variante `ESSAI = "FENETRE_AUTO_DIALOGUE"` testée une fois dans Cadwork : après accord,
   l'observateur `python -u phase0\P0-08\P0-08.py --p0-08-attendre-auto-dialogue` prépare un
   dossier unique. L'utilisateur ouvre un fichier de test sauvegardé, lance le plugin et tente
   d'ouvrir « Enregistrer sous ». Après confirmation par l'utilisateur que la boîte est ouverte,
   un fichier `dialogue.confirme` déclenche une demande élémentaire sans contrôleur Cadwork.
   L'observateur signale si une réponse était prête dans les cinq secondes et continue d'attendre
   en cas d'absence. L'utilisateur garde la boîte ouverte durant l'observation, puis la ferme avec
   « Annuler »; sa confirmation est nécessaire pour interpréter le résultat. La réponse est
   vérifiée séparément. La fenêtre Tk prévoit sa fermeture après 120 secondes sans durée maximale
   garantie, et peut être fermée manuellement après l'échange. Un gel reste possible; en cas
   d'anomalie ne pas relancer, conserver les sorties. Lors de l'essai réel, aucune réponse n'a
   été observée durant cinq secondes; la réponse a ensuite été vérifiée à `10,828 s` depuis la
   demande. L'utilisateur précise qu'elle est apparue après « Annuler », que la boîte a été
   ouverte deux fois et que Cadwork était utilisable ensuite. La fenêtre a été fermée manuellement
   après `82,547 s`. La copie installée a été remise en mode `LOCAL` et vérifiée identique au dépôt.
   Variante `FICHIER` : un processus externe prépare un dossier temporaire unique et une demande
   identifiée avec `python phase0\P0-08\P0-08.py --p0-08-preparer`. Après accord explicite,
   installer la variante en indiquant ce dossier dans `DOSSIER_FICHIER` et `ESSAI = "FICHIER"`.
   L'utilisateur lance P0-08 une seule fois dans Cadwork sur un fichier de test sauvegardé.
   Le script lit la demande et écrit une réponse sans appeler de contrôleur Cadwork ni attendre
   un processus ou un fil. Une réponse existante n'est jamais écrasée. Un processus externe
   vérifie ensuite l'identifiant avec
   `python phase0\P0-08\P0-08.py --p0-08-verifier "CHEMIN_DU_DOSSIER"`.
   En cas d'erreur, ne pas relancer : conserver la sortie et les fichiers pour diagnostic.
   Remettre ensuite la copie installée aux valeurs du dépôt, après l'essai. Ce test n'établit
   ni un transport automatique, ni la sûreté des contrôleurs dans un autre fil; la durée affichée
   ne comprend pas le délai entre la préparation et le lancement manuel.
   Variante `FICHIER_LECTURE` : après accord explicite, préparer une demande avec
   `python phase0\P0-08\P0-08.py --p0-08-preparer-lecture`, installer et activer la variante
   pour son dossier temporaire, puis sélectionner exactement une pièce dans un fichier de test
   sauvegardé. L'utilisateur lance P0-08 une fois. Le script lit l'identifiant et les dimensions
   par les contrôleurs documentés, sans modifier la pièce, et écrit une réponse; il refuse toute
   sélection incorrecte et n'écrase pas une réponse existante. Vérifier la réponse avec
   `python phase0\P0-08\P0-08.py --p0-08-verifier-lecture "CHEMIN_DU_DOSSIER"` et comparer les
   dimensions aux propriétés affichées dans Cadwork. En cas d'erreur, ne pas relancer et conserver
   la sortie. Remettre ensuite la copie installée aux valeurs du dépôt. Le transport automatique
   et les contrôleurs depuis un autre fil ne sont pas testés.
   Essai avec processus externe maintenu actif : `python -u phase0\P0-08\P0-08.py
   --p0-08-attendre-lecture` prépare la demande puis attend au maximum 15 minutes un marqueur
   écrit après fermeture du fichier de réponse. Le même processus vérifie la réponse. Le lancement
   dans Cadwork reste manuel et l'attente a lieu uniquement dans le processus externe. En cas de
   délai dépassé ou d'erreur, conserver la sortie et ne pas relancer sans diagnostic.
   Création de bout en bout testée une fois dans Cadwork : après accord explicite pour la
   création, l'installation et l'activation, l'observateur `python -u phase0\P0-08\P0-08.py
   --p0-08-attendre-creation` crée une demande unique et attend 15 minutes au plus. Configurer
   uniquement la copie installée avec `ESSAI = "FICHIER_CREATION"`, son `DOSSIER_FICHIER` et
   `CONFIRMATION_CREATION = "COPIE_VIDE_ET_SAUVEGARDEE"`. L'utilisateur lance une fois dans un
   fichier de test distinct, vide y compris éléments masqués et sauvegardé séparément. Le contrôle
   des éléments identifiables ne prouve pas l'absence des éléments masqués définitivement.
   Le script reprend les dimensions et points de P0-06, crée une poutre, écrit un marqueur
   `cadia:CADIA_TEST:<identifiant>`, relit ses dimensions et recherche le marqueur. Un fichier
   exclusif interdit une seconde création pour la même demande, même après échec. En cas d'erreur
   ou de délai dépassé : ne pas relancer ni supprimer; une pièce non marquée peut exister.
   Le processus externe vérifie la réponse et l'utilisateur inspecte la pièce. Aucun effacement
   n'est exécuté; une autorisation distincte sera demandée avant toute suppression. Après l'essai,
   remettre la copie installée aux valeurs du dépôt, dont la confirmation vide.
   Lors de l'essai réel, la création, la relecture et la recherche du marqueur ont réussi pour une
   poutre; l'utilisateur a confirmé sa présence et ses dimensions.
   Suppression testée une fois dans Cadwork : après accord distinct, l'observateur
   `python -u phase0\P0-08\P0-08.py --p0-08-attendre-suppression "DOSSIER_CREATION"` vérifie
   la réponse complète de création, prépare une demande liée à cette pièce et attend 15 minutes.
   Configurer uniquement la copie installée avec `ESSAI = "FICHIER_SUPPRESSION"`,
   `DOSSIER_FICHIER` et `CONFIRMATION_SUPPRESSION = "SUPPRIMER_PIECE_TEST_CONFIRME"`. Dans le
   même fichier de test, l'utilisateur sélectionne uniquement la poutre créée et lance une fois.
   Le script contrôle l'ID unique identifiable, la sélection, le marqueur exact et les dimensions
   avant suppression. Il relit ensuite la liste identifiable et le processus externe vérifie
   la réponse; l'utilisateur vérifie la disparition visuelle. Les éléments masqués définitivement
   ne sont pas inclus dans cette liste et le nom du fichier n'est pas contrôlé par le script.
   Un fichier exclusif empêche une seconde tentative pour la même demande. En cas d'erreur, ne
   pas relancer : l'état de la pièce peut être incertain. Remettre ensuite la copie installée aux
   valeurs du dépôt, dont la confirmation vide. Ce prototype ne démontre pas une sécurité de
   suppression de production. Lors de l'essai réel, l'ID n'était plus identifiable après l'appel,
   l'utilisateur a confirmé la disparition visuelle et n'a rapporté aucun blocage pendant les deux
   opérations de création et de suppression.
9. **P0-09** — Préparé, non testé dans Cadwork. Après accord explicite pour chaque installation et
   activation, choisir séparément `CAS = "ID_INEXISTANT"` ou `CAS = "DIMENSION_ZERO"` et indiquer
   `CONFIRMATION = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"` dans la copie installée. Utiliser un fichier
   de test distinct, vide y compris les éléments masqués, avec une sauvegarde séparée. Le contrôle
   des IDs identifiables ne détecte pas nécessairement les éléments masqués définitivement. Le
   nom du fichier ouvert n'est pas contrôlé.
   Le cas `ID_INEXISTANT` interroge la largeur pour l'ID positif `2147483647`, supposé inexistant ;
   il ne crée ni ne supprime de pièce. Une précédente tentative avec l'ID `-1` et une autre fonction
   a été rejetée par une erreur de type ; elle ne répond pas au cas positif.
   Les exceptions ne sont pas interceptées : relever le type, le texte et toute la console Cadwork.
   Un appel invalide peut figer ou fermer Cadwork ; en cas d'erreur, ne pas relancer.
   Le cas dimension 0 tente une création et exige une autorisation distincte. Une pièce pourrait
   exister même après une erreur ; elle peut être non marquée si l'appel ou le marquage échoue.
   Si un ID valide est seul identifiable après un retour normal, le script marque la pièce et
   vérifie le marqueur. Aucune suppression automatique n'est effectuée ; ne rien supprimer sans
   autorisation distincte. Ne pas relancer l'autre cas avant vérification de l'état du fichier.
   L'utilisateur indique que CI Start peut être ouvert sans document pour choisir l'initialisation
   et le chemin du fichier à créer. L'accès aux contrôleurs de l'API depuis CI Start n'est pas
   établi ; aucun plugin n'a été exécuté sans document, et aucune fonction ne doit être supposée.
10. **P0-10** — Clos avec réserve à la demande de l'utilisateur : 100 IDs et marqueurs confirmés,
    mais erreur lors de la première validation
    des largeurs. Une relecture des 100 mêmes IDs montre 44 écarts infimes par rapport à `100.0` ;
    les valeurs de la première lecture restent inconnues. Une seconde lecture et une recherche par
    marqueur ont été mesurées sur ces 100 IDs ; résultats et réserves dans le rapport. La copie
    installée reste activée : ne pas la relancer ni supprimer les pièces sans diagnostic et accord
    distinct. Voir le rapport P0-10. La mesure de 1000 éléments distincts reste non réalisée.
    Pour un nouvel essai éventuel, après autorisation explicite
    pour l'installation, l'activation et la création, utiliser un nouveau fichier de test vide,
    y compris les éléments masqués, avec sauvegarde séparée. Configurer uniquement la copie installée
    avec `CONFIRMATION = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"`. Le nom du fichier n'est pas contrôlé et
    la liste identifiable peut exclure les éléments masqués définitivement. Le script crée
    100 poutres `100 × 200 × 1000 mm`, vérifie chaque ID, marque et relit chaque pièce, puis mesure
    100 lectures de largeur distinctes et la recherche d'un marqueur parmi les IDs identifiables.
    Le temps cumulé des appels de création exclut les contrôles et les marquages ; un second temps
    indique la durée totale, journalisation comprise. Aucun effacement n'est effectué. Une erreur
    peut laisser des pièces, éventuellement non marquées ; ne pas relancer ni supprimer sans
    diagnostic et autorisation distincte. Un gel ou une fermeture inattendue reste possible.
    Le journal `P0-10.log` est ajouté à côté de la copie installée, en UTF-8 et sans écraser ses
    précédentes entrées ; il contient les messages Python du script et ses erreurs avec trace, mais
    pas nécessairement les messages natifs Cadwork. Si le journal ne peut pas être écrit, l'essai
    s'arrête avec une erreur. Conserver également la sortie de la console. Après l'essai, remettre
    la copie installée en mode inactif après accord ; ne pas supprimer le journal.
    Un diagnostic séparé `P0-10-DIAG\P0-10-DIAG.py` a été installé, activé et exécuté avec l'accord
    de l'utilisateur ; ses résultats sont dans le rapport P0-10. Il lit dans le fichier de
    l'essai les attributs des éléments identifiables, puis la largeur brute de ceux dont le marqueur
    commence par `cadia:CADIA_TEST:P0-10:`. Il enregistre ID, marqueur, valeur et type dans
    `P0-10-DIAG.log`, sans créer, modifier ni supprimer de pièce. La liste identifiable peut
    exclure des éléments masqués définitivement ; comparer les IDs et marqueurs au premier journal
    avant de conclure. Une lecture peut aussi bloquer ou fermer Cadwork ; mettre son travail à l'abri.
    La copie installée est configurée avec `CONFIRMATION = "LECTURE_SEULE_P0_10"`.
    Une variante `MODE = "MESURE"` a été installée, activée et exécutée avec l'accord de
    l'utilisateur. Elle exige un seul groupe
    complet de 100 marqueurs et exactement ces 100 IDs identifiables, puis mesure séparément les
    100 lectures de largeur et une recherche exacte parmi ces IDs. Les boucles Python sont incluses
    dans les temps ; les sorties du journal ne le sont pas. Elle rejette une largeur non finie ou
    distante de plus de `0,01 mm` de `100 mm` : seuil propre à cet essai, pas une validation
    générale des dimensions. Il faut comparer les IDs et marqueurs au journal initial.
11. **P0-11** — Clos avec réserves à la demande de l'utilisateur : aucun candidat affiché lors du
    premier essai parmi les contrôleurs déjà chargés filtrés
    par mots-clés. Ce résultat ne prouve pas l'absence de fonction. La documentation officielle
    courante décrit des fonctions candidates ; voir le rapport et l'inventaire API. Une variante
    `MODE = "ENDTYPE"` installée et activée avec accord a chargé le module
    `endtype_controller` et liste tous ses noms publics sans appeler ses fonctions. L'import d'un
    module natif peut échouer ou bloquer Cadwork ; 23 noms ont été observés mais leur signature et
    leur comportement restent non vérifiés. Une variante `MODE = "MACHINE"` installée et activée
    avec accord a chargé `machine_controller` et affiché 19 noms publics sans appeler ses fonctions,
    ni lancer de calcul machine, d'export ou d'usinage. Leurs signatures et effets restent non vérifiés.
    Une variante `MODE = "CONNECTEUR"` installée et activée avec accord a chargé le module des axes
    de connecteurs et affiché 51 noms publics sans appeler ses fonctions ; signatures et effets non vérifiés.
    Une variante `MODE = "ELEMENTS"` installée et activée avec accord a affiché les 27 noms candidats
    comme présents, sans appeler de fonction ; signatures et effets en 2025 restent non vérifiés.
    Ne cliquer/appeler aucune fonction d'assemblage ou d'usinage.
12. **P0-12** — Clos avec réserves à la demande de l'utilisateur ; informations publiques sur les licences et modules consignées dans
    `rapports/P0-12.md`. Conditions commerciales et contact avec l'éditeur exclus à la demande de
    l'utilisateur. Le script n'est pas lancé : il contient des points hors de ce périmètre.

Pour tous les essais, remplir le rapport portant le même numéro et inclure la sortie brute.
Les chemins/menus précis propres à l'installation et les fonctions CwAPI3D non répertoriées restent
à identifier; ne les devinez pas.
