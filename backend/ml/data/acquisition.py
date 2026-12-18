from __future__ import annotations

import logging
import subprocess
import zipfile
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

KAGGLE_DATASET_SLUG = "abdullah0a/student-dropout-analysis-and-prediction-dataset"
KAGGLE_DOWNLOAD_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "abdullah0a/student-dropout-analysis-and-prediction-dataset"
)
RAW_DATASET_FILENAME = "student dropout.csv"


def download_kaggle_dataset(
    raw_dir: Path,
    url: str = KAGGLE_DOWNLOAD_URL,
    force: bool = False,
) -> Path:
    """Download and extract the Kaggle Student Dropout dataset into raw_dir."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    target_csv = raw_dir / RAW_DATASET_FILENAME
    if target_csv.exists() and not force:
        logger.info("Dataset already present at %s", target_csv)
        return target_csv

    zip_path = raw_dir / "kaggle_dropout.zip"
    logger.info("Downloading Kaggle dataset from %s", url)
    subprocess.run(
        ["curl.exe", "-sSL", "--max-time", "30", "-o", str(zip_path), url],
        check=True,
    )
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(raw_dir)
    finally:
        if zip_path.exists():
            zip_path.unlink()

    if not target_csv.exists():
        raise FileNotFoundError(f"Expected CSV '{RAW_DATASET_FILENAME}' not found after extraction.")
    return target_csv


def load_raw_dataset(raw_dir: Path, filename: str = RAW_DATASET_FILENAME) -> pd.DataFrame:
    """Load the raw Kaggle student dropout CSV unmodified."""
    file_path = raw_dir / filename
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")
    return pd.read_csv(file_path)
