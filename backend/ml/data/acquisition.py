from __future__ import annotations

import logging
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

OULAD_ZIP_URL = (
    "https://archive.ics.uci.edu/static/public/349/"
    "open+university+learning+analytics+dataset.zip"
)

EXPECTED_CSV_FILES: tuple[str, ...] = (
    "courses.csv",
    "assessments.csv",
    "vle.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentAssessment.csv",
    "studentVle.csv",
)


def download_oulad_dataset(
    raw_dir: Path,
    url: str = OULAD_ZIP_URL,
    force: bool = False,
) -> list[Path]:
    """Download and extract the official OULAD ZIP archive into raw_dir.

    Original CSV files are extracted unmodified. Existing files are preserved
    unless force=True.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    existing_files = [raw_dir / name for name in EXPECTED_CSV_FILES if (raw_dir / name).exists()]
    if len(existing_files) == len(EXPECTED_CSV_FILES) and not force:
        logger.info("All %d OULAD CSV files already present in %s", len(existing_files), raw_dir)
        return existing_files

    logger.info("Downloading OULAD archive from %s", url)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp_file:
        tmp_zip_path = Path(tmp_file.name)

    try:
        urllib.request.urlretrieve(url, tmp_zip_path)
        extracted_paths: list[Path] = []
        with zipfile.ZipFile(tmp_zip_path, "r") as zf:
            for member in zf.infolist():
                if member.is_dir() or not member.filename.endswith(".csv"):
                    continue
                target_path = raw_dir / Path(member.filename).name
                if target_path.exists() and not force:
                    extracted_paths.append(target_path)
                    continue
                with zf.open(member, "r") as src, target_path.open("wb") as dst:
                    dst.write(src.read())
                extracted_paths.append(target_path)
                logger.info("Extracted %s", target_path.name)
        return sorted(extracted_paths)
    finally:
        if tmp_zip_path.exists():
            tmp_zip_path.unlink()


def load_raw_table(raw_dir: Path, filename: str) -> pd.DataFrame:
    """Load a single raw OULAD CSV file without modifying it on disk."""
    file_path = raw_dir / filename
    if not file_path.exists():
        raise FileNotFoundError(f"OULAD table not found: {file_path}")
    return pd.read_csv(file_path)


def load_all_raw_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all CSV tables present in raw_dir keyed by table stem name."""
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {raw_dir}")
    return {csv_path.stem: pd.read_csv(csv_path) for csv_path in csv_files}
