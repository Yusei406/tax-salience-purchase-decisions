"""Integrity-checked acquisition and explicit, participant-level sample selection."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd

URL = ("https://www.dropbox.com/scl/fi/1wfbjqm5mf6pq8mragyaj/"
       "TRJ-replication-files.zip?rlkey=mke8ynw3ob5ipvb262nevoir4&dl=1")
DTA_SHA = "ab536251d05b4cd5ef11eb54920b159b93025209c166c3f49f4ec167441f1fdf"
ARMS = (0, 1, 3)
SUBJECT_COLUMNS = ["taxsize", "taxc", "gender", "age", "education", "ethnicity",
                   "attention", "taxbelief", "answer", "householdsize", "marital",
                   "income", "pass", "pass2", "soph1", "soph2", "soph3", "zero", "missing"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(root: Path, config: dict) -> Path:
    raw = root / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / "TRJ-replication-files.zip"
    downloaded = not archive.exists()
    if downloaded:
        with urlopen(Request(URL, headers={"User-Agent": "tax-salience-replication/0.1"}), timeout=90) as response:
            content = response.read()
        temp = archive.with_suffix(".part")
        temp.write_bytes(content)
        if sha256(temp) != config["archive_sha256"]:
            temp.unlink()
            raise ValueError("Archive checksum changed. Review the author's new version before proceeding.")
        temp.replace(archive)
    if sha256(archive) != config["archive_sha256"]:
        raise ValueError("Local archive checksum mismatch; do not silently use an unreviewed version.")
    with ZipFile(archive) as z:
        for member in z.infolist():
            if member.is_dir() or Path(member.filename).name.startswith("."):
                continue
            dest = (raw / member.filename).resolve()
            if not dest.is_relative_to(raw.resolve()):
                raise ValueError("Unsafe ZIP path")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(member))
    path = raw / "Data packet/Data with appends.dta"
    if sha256(path) != DTA_SHA:
        raise ValueError("DTA checksum mismatch")
    manifest_path = root / "reports/source_manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    first = previous.get("first_acquired_utc")
    if first is None:
        first = datetime.fromtimestamp(archive.stat().st_mtime, timezone.utc).isoformat()
    manifest = {
        "source_url": URL, "author_page": "https://www.dmitrytaubinsky.com/",
        "first_acquired_utc": first,
        "acquisition_time_note": "First download file modification time in this project; retained on reruns.",
        "archive_sha256": sha256(archive), "archive_bytes": archive.stat().st_size,
        "files": {str(p.relative_to(raw)): {"sha256": sha256(p), "bytes": p.stat().st_size}
                  for p in sorted((raw / "Data packet").iterdir()) if p.is_file() and not p.name.startswith(".")},
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


def load_data(root: Path) -> pd.DataFrame:
    path = root / "data/raw/Data packet/Data with appends.dta"
    if sha256(path) != DTA_SHA:
        raise ValueError("Unexpected data version")
    d = pd.read_stata(path, convert_categoricals=False)
    # Convert stored float32 bids to float64 *before* arithmetic. Never round bids to cents.
    for col in ["taxc", "p1", "p2", "up1", "up2"]:
        d[col] = d[col].astype(np.float64)
    validate_panel(d)
    return d.sort_values(["id", "number"]).reset_index(drop=True)


def validate_panel(d: pd.DataFrame) -> None:
    if d.duplicated(["id", "number"]).any():
        raise ValueError("Duplicate participant-product pair")
    if not d.groupby("id")["number"].apply(lambda x: set(x) == set(range(1, 21))).all():
        raise ValueError("Expected all 20 products for every participant")
    if (d.groupby("id")[SUBJECT_COLUMNS].nunique(dropna=False) > 1).any().any():
        raise ValueError("Inconsistent participant-level fields")
    if not set(d.taxsize.unique()) <= set(ARMS):
        raise ValueError("Unknown treatment arm")
    if d[["p1", "p2"]].isna().any().any():
        raise ValueError("Missing incentivized bid")
    if not d[["p1", "p2"]].apply(lambda s: s.between(0, 15)).all().all():
        raise ValueError("Incentivized bid outside [0,15]")


def select_sample(d: pd.DataFrame, sample: str) -> pd.DataFrame:
    mask = (d.zero == 0) & (d.missing == 0) & (d.taxc > 0)
    if sample in ("primary", "bdm_pass"):
        mask &= d["pass"] == 1
    if sample == "bdm_pass":
        mask &= d.pass2 == 1
    if sample not in ("primary", "expanded", "bdm_pass"):
        raise ValueError(f"Unknown sample: {sample}")
    return d.loc[mask].copy()


def tax_rate(d: pd.DataFrame) -> np.ndarray:
    """taxc is in percentage points; taxsize is a multiplier, not a percent."""
    return d.taxc.to_numpy(dtype=float) * d.taxsize.to_numpy(dtype=float) / 100
