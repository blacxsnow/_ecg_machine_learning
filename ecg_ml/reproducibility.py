"""Environment and file provenance helpers for analysis scripts."""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import subprocess
import sys
from pathlib import Path

PACKAGE_NAMES = (
    "numpy",
    "scipy",
    "polars",
    "wfdb",
    "matplotlib",
    "scikit-learn",
    "pytest",
)


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Return the SHA-256 digest of a file."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_versions() -> dict[str, str]:
    """Return versions of packages relevant to the analysis."""

    versions: dict[str, str] = {}
    for name in PACKAGE_NAMES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "not-installed"
    return versions


def _git(project_root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(project_root), *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def collect_environment(project_root: str | Path) -> dict[str, object]:
    """Collect a JSON-compatible environment snapshot.

    A Git commit identifies the repository, not necessarily the exact project
    tree.  Artifact hashes remain authoritative.
    """

    root = Path(project_root).resolve()
    status = _git(root, "status", "--porcelain", "--", ".")

    return {
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "packages": package_versions(),
        "git": {
            "head": _git(root, "rev-parse", "HEAD"),
            "branch": _git(root, "branch", "--show-current"),
            "toplevel": _git(root, "rev-parse", "--show-toplevel"),
            "dirty": bool(status),
            "status_porcelain": status,
        },
    }
