#!/usr/bin/env bash
# Télécharge les logs (eliasdabbas/web-server-access-logs, ~280 Mo compressés, 3,5 Go décompressés).
# Nécessite un jeton API Kaggle : https://www.kaggle.com/settings -> API -> Create New Token
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw
kaggle datasets download eliasdabbas/web-server-access-logs -p data/raw --unzip
ls -lh data/raw
