# Analyse intelligente de logs serveur

🇬🇧 [English version](README.en.md)

**▶ Démo en ligne : [alikoudar.nurustudios.com/demos/logs](https://alikoudar.nurustudios.com/demos/logs/)**
— les modèles tournent dans votre navigateur, rien n'est envoyé à un serveur.

Dix millions de lignes de logs d'un vrai serveur web Nginx, transformées en trois outils pour une équipe
d'exploitation :

1. **Régression** : prévoir le nombre de requêtes une heure à l'avance ;
2. **Clustering** : regrouper les clients en profils de comportement compréhensibles ;
3. **Détection d'anomalies** : repérer les clients inhabituels et les incidents du serveur.

J'ai tout construit de bout en bout : lecture des logs bruts, nettoyage, exploration, modèles,
évaluation, export ONNX et démo web. Chaque étape est dans un notebook en français, et les erreurs
faites en chemin sont notées dans [`JOURNAL.md`](JOURNAL.md).

![Démo](reports/figures/demo_screenshot.png)

## Pourquoi ce projet ?
Les logs d'accès sont souvent conservés « au cas où », puis jamais lus. Ils répondent pourtant à des
questions concrètes : combien de serveurs faudra-t-il dans une heure ? Qui visite vraiment le site
(humains, robots, applications) ? Qu'est-ce qui sort de l'ordinaire et mérite qu'on regarde ?

## Les données
[Web Server Access Logs](https://www.kaggle.com/datasets/eliasdabbas/web-server-access-logs) (Kaggle) :
les logs Nginx bruts du site e-commerce iranien zanbil.ir, du 22 au 26 janvier 2019. 3,5 Go,
10 365 152 requêtes, 258 606 adresses IP. Aucune adresse réelle n'est publiée dans ce dépôt ni dans la
démo (masquées ou remplacées par des adresses privées fictives).

## Résultats

### 1. Prévision de la charge à une heure (test : samedi 26, jamais vu)
| | Erreur moyenne (requêtes / 5 min) | Erreur moyenne (%) | R² |
|---|---|---|---|
| « Dans une heure, ce sera comme maintenant » | 2 022 | 32,2 % | 0,76 |
| « Comme hier à la même heure » | 3 388 | 33,2 % | 0,33 |
| **XGBoost (retenu)** | **1 371** | **15,8 %** | **0,87** |

Un tiers d'erreur en moins que la méthode naïve. **Limites honnêtes :** le pic de la mi-journée est
sous-estimé (le samedi est plus chargé que tout ce que le modèle a vu), et la fourchette 10 %–90 % ne
contient la vraie valeur que 52 % du temps au lieu de 80 %. Sur la validation, deux modèles étaient à
égalité : le choix de XGBoost est en partie un jugement, expliqué dans le notebook 03.

### 2. Six profils de clients (K-means, sans étiquettes)
| Profil | Clients | % des requêtes | % de robots déclarés |
|---|---|---|---|
| Visiteurs mobiles de passage | 50 823 | 27,4 % | 0,3 % |
| Visiteurs sur ordinateur | 19 460 | 30,4 % | 0,0 % |
| Habitués (plusieurs jours) | 10 663 | 32,4 % | 0,2 % |
| Appels directs d'images | 1 642 | 0,6 % | 8,1 % |
| Clients en erreur | 1 157 | 0,6 % | 0,1 % |
| **Robots et outils automatiques** | 776 | 8,7 % | **83,2 %** |

Le modèle n'a jamais vu le user-agent, et il a pourtant regroupé les robots déclarés. Les groupes se
chevauchent (silhouette autour de 0,24) : ce sont des tendances utiles, pas des catégories parfaites.

### 3. Anomalies
- **Clients** (Isolation Forest) : parmi le 1 % le plus inhabituel, 62 % de robots déclarés, contre 1 %
  en moyenne. Le cas le plus parlant : une tâche qui, **chaque nuit vers 2 h 30, envoie environ 172 POST**
  sur la même URL de stock, page après page (près de 50 Mo aspirés par nuit) en se faisant passer pour un navigateur.
- **Incidents** (règle simple sur le taux de 5xx) : l'incident du samedi est signalé **dès 18 h 22** et
  dure 94 minutes (11 197 erreurs serveur), précédé de cinq alertes courtes le même après-midi.
- **Rare ne veut pas dire malveillant** : les outils de surveillance et Googlebot sont signalés alors
  qu'ils sont légitimes.

## Les notebooks
| Notebook | Contenu |
|---|---|
| [01 · collecte et lecture](notebooks/01_collecte_et_analyse_des_logs.ipynb) | expression régulière, lecture par blocs vers Parquet, tables de trafic et de clients |
| [02 · exploration](notebooks/02_exploration.ipynb) | cycle quotidien, week-end du vendredi, codes de réponse, incident 5xx, robots |
| [03 · prévision (régression)](notebooks/03_prevision_de_la_charge.ipynb) | découpage chronologique, 4 modèles + méthodes naïves, fourchettes quantiles, MLflow |
| [04 · profils (clustering)](notebooks/04_profils_de_clients.ipynb) | choix de k, stabilité, interprétation, vérification par les robots déclarés |
| [05 · anomalies](notebooks/05_detection_d_anomalies.ipynb) | Isolation Forest, zoom sur un client suspect, alertes sur le taux d'erreurs |
| [06 · export et démo](notebooks/06_export_et_demo.ipynb) | ONNX, parité Python / navigateur, données de la démo |

Outils : pandas, PyArrow, scikit-learn, XGBoost, PyTorch, MLflow, ONNX / ONNX Runtime Web.

```
├── src/slogs/       code réutilisable (lecture, variables, prévision, profils)
├── notebooks/       les six notebooks, exécutés
├── models/          modèles entraînés
├── reports/         métriques (JSON) et figures
├── docs/            la démo web et ses modèles ONNX
├── scripts/         téléchargement des données
└── JOURNAL.md       mes notes de travail, erreurs comprises
```

## Le relancer soi-même
```bash
git clone https://github.com/alikoudar/server-logs-intelligence
cd server-logs-intelligence
pip install -r requirements.txt
./scripts/download_data.sh          # nécessite un jeton API Kaggle (≈ 280 Mo à télécharger)
cd notebooks && jupyter lab         # exécuter 01 → 06 dans l'ordre (≈ 10 min sur 2 CPU, 7 Go de RAM suffisent)
```
Démo en local : `cd docs && python -m http.server`, puis http://localhost:8000.

## Limites
1. Moins de cinq jours de données : trop peu pour apprendre le cycle hebdomadaire et calibrer
   l'incertitude.
2. Une adresse IP n'est pas une personne (réseaux d'entreprise, opérateurs mobiles).
3. Les logs d'accès ne disent pas *pourquoi* le serveur échoue.
4. La détection d'anomalies trouve le rare, pas le dangereux : il faudrait une liste blanche de robots
   connus.

---
Ali Koudar Mahamat · [LinkedIn](https://www.linkedin.com/in/alikoudar) · [GitHub](https://github.com/alikoudar) · licence MIT
