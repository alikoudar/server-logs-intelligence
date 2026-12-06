"""Variables de comportement des clients, transformées pour le clustering et la détection d'anomalies.

Les comptages (nombre de requêtes, durée de présence…) s'étalent sur plusieurs ordres de grandeur :
un visiteur fait 30 requêtes, un robot 300 000. On les passe au logarithme pour qu'un seul client
géant n'écrase pas tous les autres. Les proportions (part d'erreurs, de pages statiques…) restent
entre 0 et 1.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LOG_FEATURES = ["n_requests", "requests_per_active_min", "span_hours", "n_sections", "n_user_agents",
                "mean_bytes", "gap_median_s"]
SHARE_FEATURES = ["share_static", "share_query", "share_no_referer", "share_3xx", "share_4xx",
                  "share_post", "share_head", "share_night", "ua_mobile", "path_diversity"]
OTHER_FEATURES = ["gap_cv"]
FEATURES = LOG_FEATURES + SHARE_FEATURES + OTHER_FEATURES

# Libellés en clair, utilisés dans les graphiques et dans la démo
LABELS_FR = {
    "n_requests": "nombre de requêtes", "requests_per_active_min": "requêtes par minute active",
    "span_hours": "durée de présence (h)", "n_sections": "rubriques visitées",
    "n_user_agents": "navigateurs différents", "mean_bytes": "taille moyenne des réponses",
    "gap_median_s": "pause médiane entre requêtes (s)", "share_static": "part d'images / fichiers statiques",
    "share_query": "part d'URL avec paramètres", "share_no_referer": "part sans page d'origine",
    "share_3xx": "part de redirections", "share_4xx": "part d'erreurs 4xx", "share_post": "part de POST",
    "share_head": "part de HEAD", "share_night": "part la nuit (0 h–6 h)", "ua_mobile": "navigateur mobile",
    "path_diversity": "diversité des URL", "gap_cv": "irrégularité du rythme",
}


def transform(clients: pd.DataFrame) -> np.ndarray:
    X = clients[FEATURES].astype("float64").copy()
    for c in LOG_FEATURES:
        X[c] = np.log1p(X[c])
    X["gap_cv"] = np.log1p(X["gap_cv"])
    return X.to_numpy(dtype=np.float32)
