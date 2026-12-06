"""Prévision de la charge : transformer la série temporelle en tableau d'apprentissage.

La série est agrégée par tranches de 5 minutes. Pour chaque instant t, on cherche à prévoir le nombre de
requêtes de la tranche t + HORIZON (une heure plus tard), à partir de ce qu'on sait à l'instant t :
les valeurs récentes, la valeur à la même heure la veille, et l'heure de la journée.

La même logique est réécrite en JavaScript dans la démo ; la fonction `make_features` doit donc rester
simple et explicite.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STEP = "5min"
STEPS_PER_HOUR = 12
STEPS_PER_DAY = 288
HORIZON = 12  # 12 tranches de 5 minutes = 1 heure

LAGS = [0, 1, 2, 3, 6, 12]  # valeur actuelle et récentes (0 = la tranche qui vient de se terminer)


def to_5min(traffic_minute: pd.DataFrame) -> pd.Series:
    s = traffic_minute["requests"].resample(STEP).sum()
    s.name = "requests"
    return s


def make_features(s: pd.Series, daily: bool = False) -> pd.DataFrame:
    """Variables disponibles à l'instant t (aucune information du futur).

    `daily=True` ajoute les valeurs de la veille. Elles coûtent un jour entier d'historique (sur moins de
    5 jours de données), et la comparaison du notebook 03 montre qu'elles n'aident pas : le modèle final
    ne les utilise pas.
    """
    X = pd.DataFrame(index=s.index)
    for k in LAGS:
        X[f"lag_{k}"] = s.shift(k)
    X["mean_1h"] = s.rolling(STEPS_PER_HOUR).mean()
    X["trend_1h"] = s - s.shift(STEPS_PER_HOUR)
    if daily:  # même moment la veille, et ce qui s'est passé l'heure suivante la veille
        X["day_ago_target"] = s.shift(STEPS_PER_DAY - HORIZON)
        X["day_ago_now"] = s.shift(STEPS_PER_DAY)
    minute_of_day = s.index.hour * 60 + s.index.minute
    angle = 2 * np.pi * minute_of_day / 1440
    X["tod_sin"], X["tod_cos"] = np.sin(angle), np.cos(angle)
    # l'heure qu'il sera au moment visé
    angle_t = 2 * np.pi * ((minute_of_day + 5 * HORIZON) % 1440) / 1440
    X["target_tod_sin"], X["target_tod_cos"] = np.sin(angle_t), np.cos(angle_t)
    return X


def make_supervised(s: pd.Series, daily: bool = False) -> tuple[pd.DataFrame, pd.Series]:
    X = make_features(s, daily)
    y = s.shift(-HORIZON).rename("target")
    keep = X.notna().all(axis=1) & y.notna()
    return X[keep].astype("float32"), y[keep].astype("float32")


def metrics(y_true, y_pred) -> dict:
    y_true, y_pred = np.asarray(y_true, float), np.asarray(y_pred, float)
    err = y_pred - y_true
    return {
        "mae": float(np.mean(np.abs(err))),
        "mape_pct": float(100 * np.mean(np.abs(err) / np.maximum(y_true, 1))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "r2": float(1 - np.sum(err ** 2) / np.sum((y_true - y_true.mean()) ** 2)),
        "bias": float(np.mean(err)),
    }
