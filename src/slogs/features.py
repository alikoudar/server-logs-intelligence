"""Construction des deux tables d'analyse à partir des logs analysés.

1. `traffic_minute` : une ligne par minute (nombre de requêtes, erreurs, octets…). Sert à la prévision.
2. `clients` : une ligne par adresse IP, qui décrit son comportement. Sert au clustering et à la
   détection d'anomalies.

Les 10 millions de lignes ne tiennent pas confortablement en mémoire avec leurs chaînes de caractères
(environ 2,4 Go rien que pour quelques colonnes). Je convertis donc chaque fichier en types compacts
(catégories, entiers, empreinte numérique des URL) avant de tout assembler.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.api.types import union_categoricals

BOT_RE = re.compile(r"bot|crawl|spider|slurp|curl|wget|python|scrapy|headless|httpclient|java/|go-http|okhttp|libwww|facebookexternalhit|bingpreview|ahrefs|semrush|mj12", re.I)
MOBILE_RE = re.compile(r"Mobile|Android|iPhone|iPad", re.I)


def load_compact(parsed_dir: Path) -> pd.DataFrame:
    """Charge toutes les parties en types compacts : ~0,5 Go au lieu de ~2,4 Go."""
    parts = []
    for f in sorted(Path(parsed_dir).glob("part-*.parquet")):
        d = pd.read_parquet(f, columns=["ip", "time", "status", "bytes", "ua", "method", "path",
                                        "has_query", "is_static", "section", "referer"])
        out = pd.DataFrame({
            "ip": d["ip"].astype("category"),
            "time": d["time"].astype("datetime64[s]"),
            "status": d["status"].astype("int16"),
            "bytes": d["bytes"].astype("int32"),
            "ua": d["ua"].astype("category"),
            "method": d["method"].astype(str).astype("category"),
            "path_h": pd.util.hash_array(d["path"].to_numpy(dtype=object)).astype("int64"),
            "section": d["section"].astype("category"),
            "has_query": d["has_query"],
            "is_static": d["is_static"],
            "no_referer": (d["referer"] == "-"),
        })
        parts.append(out)
        del d
    df = pd.DataFrame({c: (union_categoricals([p[c] for p in parts], ignore_order=True)
                           if isinstance(parts[0][c].dtype, pd.CategoricalDtype)
                           else np.concatenate([p[c].to_numpy() for p in parts]))
                       for c in parts[0].columns})
    return df


def ua_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Robot déclaré / mobile, calculés une fois par user-agent distinct puis propagés."""
    cats = pd.Series(df["ua"].cat.categories)
    is_bot = cats.str.contains(BOT_RE).to_numpy()
    is_mobile = cats.str.contains(MOBILE_RE).to_numpy()
    codes = df["ua"].cat.codes.to_numpy()
    df["ua_bot"] = is_bot[codes]
    df["ua_mobile"] = is_mobile[codes]
    return df


def traffic_per_minute(df: pd.DataFrame) -> pd.DataFrame:
    t = df["time"].dt.floor("min")
    g = pd.DataFrame({
        "requests": 1,
        "bytes": df["bytes"].astype("int64"),
        "errors_4xx": (df["status"] // 100 == 4),
        "errors_5xx": (df["status"] // 100 == 5),
        "static": df["is_static"],
        "bot": df["ua_bot"],
    }).groupby(t).sum()
    g["unique_ips"] = df.groupby(t, observed=True)["ip"].nunique()
    full = pd.date_range(g.index.min(), g.index.max(), freq="min")
    g = g.reindex(full, fill_value=0)
    g.index.name = "minute"
    return g


def client_features(df: pd.DataFrame, min_requests: int = 20) -> pd.DataFrame:
    """Une ligne par IP, avec des variables interprétables. Les IP très peu actives sont écartées :
    avec moins de 20 requêtes, les proportions (taux d'erreur…) ne veulent pas dire grand-chose."""
    df = df.sort_values(["ip", "time"], kind="stable")
    ip = df["ip"]
    grp = df.groupby(ip, observed=True)
    secs = df["time"].astype("int64")
    gap = secs.diff()
    gap[ip.ne(ip.shift())] = np.nan  # pas d'écart entre deux IP différentes
    hour = df["time"].dt.hour
    status = df["status"]

    f = pd.DataFrame({
        "n_requests": grp.size(),
        "first_seen": grp["time"].min(),
        "last_seen": grp["time"].max(),
    })
    f["active_minutes"] = df.assign(m=df["time"].dt.floor("min")).groupby(ip, observed=True)["m"].nunique()
    f["requests_per_active_min"] = f["n_requests"] / f["active_minutes"]
    f["span_hours"] = (f["last_seen"] - f["first_seen"]).dt.total_seconds() / 3600
    agg = pd.DataFrame({
        "share_static": df["is_static"], "share_query": df["has_query"], "share_no_referer": df["no_referer"],
        "share_3xx": status // 100 == 3, "share_4xx": status // 100 == 4, "share_404": status == 404,
        "share_5xx": status // 100 == 5, "share_post": df["method"] == "POST",
        "share_head": df["method"] == "HEAD", "share_night": hour < 6,
        "ua_bot": df["ua_bot"], "ua_mobile": df["ua_mobile"],
    }).groupby(ip, observed=True).mean()
    f = f.join(agg)
    f["path_diversity"] = df.groupby(ip, observed=True)["path_h"].nunique() / f["n_requests"]
    f["n_sections"] = df.groupby(ip, observed=True)["section"].nunique()
    f["n_user_agents"] = df.groupby(ip, observed=True)["ua"].nunique()
    f["mean_bytes"] = grp["bytes"].mean()
    gg = gap.groupby(ip, observed=True)
    f["gap_median_s"] = gg.median()
    f["gap_cv"] = gg.std() / gg.mean()  # régularité : proche de 0 = rythme de métronome
    f = f[f["n_requests"] >= min_requests].copy()
    f["gap_median_s"] = f["gap_median_s"].fillna(0)
    f["gap_cv"] = f["gap_cv"].fillna(0)
    f.index.name = "ip"
    return f
