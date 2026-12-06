"""Chemins, constantes et configuration MLflow du projet."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
RAW_LOG = RAW_DIR / "access.log"
PARSED_DIR = ROOT / "data" / "parsed"
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
DOCS_ASSETS = ROOT / "docs" / "assets"

KAGGLE_DATASET = "eliasdabbas/web-server-access-logs"
SEED = 42
# Les horodatages du serveur sont à l'heure de Téhéran (UTC+03:30).
SERVER_TZ = "Asia/Tehran"

MLFLOW_URI = f"sqlite:///{ROOT / 'mlflow.db'}"
MLFLOW_ARTIFACTS = ROOT / "mlartifacts"


def setup_mlflow(experiment: str):
    """Pointe MLflow vers la base SQLite locale et crée l'expérience si besoin."""
    import mlflow

    mlflow.set_tracking_uri(MLFLOW_URI)
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=MLFLOW_ARTIFACTS.as_uri())
    mlflow.set_experiment(experiment)
