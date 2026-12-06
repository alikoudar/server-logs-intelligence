# Journal de travail

Les notes prises en construisant ce projet : ce que j'ai essayé, ce qui a cassé, et pourquoi j'ai changé
de direction. Certaines idées du début étaient fausses ; je les ai laissées.

---

## Décembre 2026

### Le choix des données
- J'ai cherché des logs de serveur web sur Kaggle. La plupart des jeux « logs » sont soit synthétiques,
  soit des logs système (HDFS, BGL) déjà découpés pour la recherche. J'ai pris **Web Server Access Logs**
  (`eliasdabbas`) : de vrais logs Nginx bruts d'un site e-commerce, 3,5 Go, 10 365 152 lignes sur
  cinq jours. Brut veut dire qu'il faut tout faire soi-même, comme sur un vrai serveur.
- Ces logs contiennent de vraies adresses IP. Décision dès le départ : les utiliser pour l'analyse,
  mais n'en publier aucune. Les notebooks masquent les deux derniers octets, la démo utilise des
  adresses privées fictives (10.0.x.x).

### La lecture des logs
- Une expression régulière pour le format « combined », testée sur des cas normaux et sur une requête
  mal formée. Lecture par blocs d'un million de lignes vers Parquet : 54 secondes pour tout le fichier.
- Résultat meilleur que prévu : **aucune ligne illisible**, 265 requêtes mal formées (gardées et
  marquées `INVALID`, parce que c'est un signal intéressant).

### La mémoire : premier plantage
- ❌ J'ai voulu charger toutes les lignes avec leurs colonnes texte pour explorer. 2,4 Go pour une
  partie des colonnes, et le processus a été tué par le système (7 Go de mémoire, et un autre calcul
  tournait en parallèle).
- ✅ Chargement réécrit : chaque bloc est converti en types compacts avant l'assemblage (catégories pour
  les IP et les navigateurs, empreinte numérique à la place des URL). 0,4 Go.
- ❌ Lire les fichiers Parquet comme un seul « dataset » pyarrow a planté (`Integer value 33036 not in
  range`) : chaque bloc a son propre dictionnaire de catégories, codé sur des entiers de tailles
  différentes. ✅ Je lis les blocs un par un.

### L'exploration : trois phrases écrites trop vite
J'avais rédigé mes commentaires en même temps que le code, avant de voir les résultats. Trois étaient
fausses :
- « Plus de 80 % de fichiers statiques » : c'est **76 %**.
- « Deux tiers des requêtes viennent du mobile » : c'est **42 % des requêtes**. Ce sont les *clients*
  qui sont à 67 % sur mobile (chacun fait moins de requêtes).
- « Les rafales 5xx touchent une part importante des requêtes » : c'est **1 à 5 %**, sauf un vrai
  incident de **94 minutes le samedi soir** (11 197 erreurs).

Corrigé après avoir lu les chiffres et les graphiques. Depuis, j'écris l'interprétation *après*
l'exécution.

- Une découverte que je n'avais pas anticipée : **le vendredi ne ressemble pas aux autres jours**, parce
  que c'est le week-end en Iran. Et le samedi, premier jour ouvré, est le plus chargé.

### La prévision de charge
- Question posée : le nombre de requêtes de la tranche de 5 minutes qui commence dans une heure.
  Découpage chronologique : entraînement jusqu'au jeudi, validation le vendredi, test le samedi.
- J'ai testé deux variantes : avec ou sans les valeurs de la veille. Avec la veille, on perd un jour
  entier d'historique sur moins de cinq (528 exemples au lieu de 804).
- ❌ Sur la validation, **deux modèles sont à égalité** (Ridge avec la veille : MAE 957 ; XGBoost sans la
  veille : MAE 963). J'avais d'abord écrit « XGBoost est le meilleur », ce qui n'était pas vrai.
  ✅ J'ai choisi XGBoost pour des raisons que j'explique (moins d'historique nécessaire, biais nul), en
  disant clairement que c'est un jugement.
- Vérification après coup, sans changer le choix : Ridge avec la veille aurait fait 1 997 d'erreur
  moyenne sur le samedi, à peine mieux que la méthode naïve. XGBoost fait 1 371 (−32 %).
- Les fourchettes 10 %–90 % (régression quantile) ne contiennent la vraie valeur que **52 %** du temps.
  Trop étroites : le samedi est plus chargé que tout ce que le modèle a vu. Signalé, pas caché.

### Les profils de clients
- 84 521 clients (au moins 20 requêtes), 18 variables de comportement. Le user-agent « robot déclaré »
  est volontairement exclu des variables, pour servir de vérification.
- Silhouette basse quel que soit k (0,20 à 0,26) : le comportement est un continuum. k = 6 retenu
  pour Davies-Bouldin et parce que les 6 groupes s'interprètent.
- ❌ Le mélange de gaussiennes (pour comparer) a planté : variance nulle sur des variables presque
  constantes dans un groupe. ✅ Petite régularisation (`reg_covar=1e-3`).
- K-means est parfaitement stable d'une graine à l'autre (accord 1,0), mais le mélange de gaussiennes
  découpe autrement (accord 0,40) : les groupes sont des tendances, pas des vérités.
- La vérification qui compte : le groupe « robots » contient **83 % de robots déclarés**, contre moins de
  0,3 % dans les groupes de visiteurs.

### Les anomalies
- Isolation Forest sur les mêmes variables. Le 1 % le plus inhabituel contient 62 % de robots déclarés
  (contre 1 % en moyenne).
- La liste du haut est surtout faite d'outils de surveillance (UptimeRobot) et de Googlebot :
  inhabituels, mais légitimes. Il faudrait une liste blanche.
- Le cas le plus intéressant : un client qui, **chaque nuit vers 2 h 30, envoie environ 172 POST en
  quelques minutes** sur la même URL de stock, page après page, avec des réponses de 280 Ko, en se présentant comme un
  navigateur. Une tâche planifiée qui aspire le catalogue. Impossible de savoir avec les logs seuls si
  c'est un partenaire ou un concurrent.
- Pour les incidents serveur, une règle simple (plus de 2 % de 5xx et au moins 20 erreurs par minute)
  plutôt qu'un modèle : elle signale l'incident du samedi dès 18 h 22.

### L'export et la démo
- ❌ `convert_xgboost` refusait les modèles : il attend des colonnes nommées `f0`, `f1`… ✅ Noms retirés
  avant conversion.
- ❌ J'avais mélangé le type `FloatTensorType` d'onnxmltools et celui de skl2onnx pour l'Isolation Forest.
  ✅ Chacun son type.
- La démo recalcule les 18 variables en JavaScript à partir des lignes de log brutes. Vérifié sur les 8
  exemples : écart maximal avec Python de 4·10⁻¹⁵, même profil et même score d'anomalie.

- ❌ En prenant la capture d'écran du README, la carte des clients était étirée en hauteur. Cause : sur
  les écrans haute résolution, ma fonction de dessin relisait la hauteur du canevas qu'elle venait
  elle-même de multiplier, et le graphique grandissait à chaque redessin. ✅ La hauteur d'origine est
  mémorisée une fois pour toutes.

### Git : une erreur de manipulation
- ❌ J'ai lancé `git add -A` avant d'avoir écrit le `.gitignore` : le premier commit contenait 206 Mo de
  fichiers Parquet intermédiaires et des caches Python.
- ✅ Comme c'était le premier commit d'un dépôt tout neuf, je l'ai réécrit sans ces fichiers. Leçon : le
  `.gitignore` en premier.

### Ce que je ferais avec plus de temps
- Plusieurs semaines de logs, pour apprendre le cycle hebdomadaire et recalibrer les fourchettes.
- Croiser avec les logs d'erreur de l'application pour expliquer l'incident du samedi.
- Une liste blanche de robots connus (vérifiés par DNS inverse) pour que la détection d'anomalies se
  concentre sur le reste.
- Des sessions (découpage par période d'inactivité) plutôt que des adresses IP sur cinq jours.
