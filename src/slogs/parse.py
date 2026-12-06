"""Lecture des logs Nginx au format « combined » vers des fichiers Parquet.

Une ligne ressemble à :

    54.36.149.41 - - [22/Jan/2019:03:56:14 +0330] "GET /filter/... HTTP/1.1" 200 30577 "-" "Mozilla/5.0 ..." "-"

Le fichier fait 3,5 Go : il est lu par blocs et chaque bloc est écrit dans son propre fichier
Parquet, pour ne jamais tout charger en mémoire.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

import pandas as pd

LINE_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<request>[^"]*)" (?P<status>\d{3}) (?P<bytes>\S+)'
    r' "(?P<referer>[^"]*)" "(?P<ua>[^"]*)"'
)
REQUEST_RE = re.compile(r"^(?P<method>[A-Z]+) (?P<url>\S+)(?: (?P<proto>HTTP/[\d.]+))?$")
STATIC_RE = re.compile(r"\.(?:css|js|png|jpe?g|gif|svg|ico|woff2?|ttf|webp|map)$|^/image/|^/static/", re.I)


def parse_line(line: str) -> dict | None:
    m = LINE_RE.match(line)
    if not m:
        return None
    d = m.groupdict()
    r = REQUEST_RE.match(d["request"])
    if r:
        d["method"], url = r["method"], r["url"]
    else:  # requête mal formée (sondes, octets binaires…) : on la garde, marquée comme telle
        d["method"], url = "INVALID", d["request"][:200]
    path, _, query = url.partition("?")
    d["path"] = path[:300]
    d["has_query"] = bool(query)
    d["bytes"] = 0 if d["bytes"] == "-" else int(d["bytes"])
    del d["request"]
    return d


def path_section(path: str) -> str:
    """Premier segment de l'URL, utile pour regrouper les pages (/product, /filter, /image…)."""
    seg = path.split("/", 2)[1] if path.startswith("/") and len(path) > 1 else path
    seg = unquote(seg)[:40]
    return "/" + seg if seg else "/"


def parse_file(src: Path, out_dir: Path, chunk_lines: int = 1_000_000) -> dict:
    """Analyse tout le fichier et écrit data/parsed/part-XXX.parquet. Renvoie un petit bilan."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = {"lines": 0, "parsed": 0, "unparsable": 0, "invalid_request": 0}
    buf, part = [], 0
    unparsable_examples = []

    def flush():
        nonlocal buf, part
        if not buf:
            return
        df = pd.DataFrame(buf)
        df["time"] = pd.to_datetime(df["time"], format="%d/%b/%Y:%H:%M:%S %z").dt.tz_localize(None)
        df["status"] = df["status"].astype("int16")
        df["bytes"] = df["bytes"].astype("int64")
        df["is_static"] = df["path"].str.contains(STATIC_RE)
        df["section"] = df["path"].map(path_section)
        for c in ["ip", "method", "referer", "ua", "section"]:
            df[c] = df[c].astype("category")
        df.to_parquet(out_dir / f"part-{part:03d}.parquet", index=False)
        part += 1
        buf = []

    with open(src, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            stats["lines"] += 1
            d = parse_line(line.rstrip("\n"))
            if d is None:
                stats["unparsable"] += 1
                if len(unparsable_examples) < 5:
                    unparsable_examples.append(line[:160])
                continue
            stats["parsed"] += 1
            stats["invalid_request"] += d["method"] == "INVALID"
            buf.append(d)
            if len(buf) >= chunk_lines:
                flush()
    flush()
    stats["unparsable_examples"] = unparsable_examples
    return stats


def load(parsed_dir: Path, columns: list[str] | None = None) -> pd.DataFrame:
    files = sorted(Path(parsed_dir).glob("part-*.parquet"))
    return pd.concat([pd.read_parquet(f, columns=columns) for f in files], ignore_index=True)
