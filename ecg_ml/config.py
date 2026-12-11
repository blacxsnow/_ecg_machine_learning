"""Project paths and dataset configuration.

The analysis code must not depend on the current working directory.  All
default paths are derived from the repository root instead.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PTBXL_DIR_NAMES = (
    "ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3",
    "ptb-xl-a-large-publicly-available-electrocardiography-dataset",
)
MITBIH_DIR_NAMES = (
    "mit-bih-arrhythmia-database-1.0.0",
    "mit-bih-arrhythmia-database",
)

RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"
REPORTS_DIR = RESULTS_DIR / "reports"


@dataclass(frozen=True)
class DatasetPaths:
    """Resolved dataset locations."""

    root: Path
    ptbxl: Path | None
    mitbih: Path | None


def datasets_root() -> Path:
    """Return the dataset root, honouring ``ECG_DATASETS_DIR``."""

    override = os.environ.get("ECG_DATASETS_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return PROJECT_ROOT / "datasets"


def find_ptbxl_database(database: str | Path | None = None) -> Path:
    """Resolve the PTB-XL directory.

    Priority: explicit argument, ``PTBXL_DATABASE``, then conventional
    locations below the project dataset root.
    """

    candidates: list[Path] = []

    if database is not None:
        candidates.append(Path(database).expanduser())

    env_path = os.environ.get("PTBXL_DATABASE")
    if env_path:
        candidates.append(Path(env_path).expanduser())

    root = datasets_root()
    candidates.extend(root / name for name in PTBXL_DIR_NAMES)

    for candidate in candidates:
        candidate = candidate.resolve()
        if (candidate / "ptbxl_database.csv").is_file():
            return candidate

    raise FileNotFoundError(
        "Could not locate PTB-XL. Set PTBXL_DATABASE or ECG_DATASETS_DIR, "
        "or provide the dataset directory explicitly."
    )


def find_mitbih_database(database: str | Path | None = None) -> Path:
    """Resolve the MIT-BIH Arrhythmia directory."""

    candidates: list[Path] = []

    if database is not None:
        candidates.append(Path(database).expanduser())

    env_path = os.environ.get("MITBIH_DATABASE")
    if env_path:
        candidates.append(Path(env_path).expanduser())

    root = datasets_root()
    candidates.extend(root / name for name in MITBIH_DIR_NAMES)

    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate.is_dir() and (candidate / "100.hea").is_file():
            return candidate

    raise FileNotFoundError(
        "Could not locate MIT-BIH Arrhythmia Database. Set MITBIH_DATABASE "
        "or ECG_DATASETS_DIR, or provide the dataset directory explicitly."
    )


def dataset_paths() -> DatasetPaths:
    """Return all datasets that can be resolved."""

    root = datasets_root()

    try:
        ptbxl: Path | None = find_ptbxl_database()
    except FileNotFoundError:
        ptbxl = None

    try:
        mitbih: Path | None = find_mitbih_database()
    except FileNotFoundError:
        mitbih = None

    return DatasetPaths(root=root, ptbxl=ptbxl, mitbih=mitbih)
