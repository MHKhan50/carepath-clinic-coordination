"""Care-gap rates on the CSV export, agreement of the CSV and FHIR readers, a reader-fault study, and the effect of
two ambiguities in the measure specification (look-back window and reference date)."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import zipfile
from datetime import date, timedelta
from pathlib import Path

from . import __version__
from .faults import fault_study
from .readers import read_csv, read_fhir
from .rules import RULES, gaps

REPO = "https://github.com/synthetichealth/synthea-sample-data.git"
ZIPS = {"csv": "synthea_sample_data_csv_nov2021.zip", "fhir": "synthea_sample_data_fhir_r4_nov2021.zip"}


def fetch(root: str) -> Path:
    base = Path(root) / "synthea"
    if not (base / "csv").exists():
        src = Path(root) / "synthea-sample-data"
        if not src.exists():
            subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, str(src)], check=True)
        for z in ZIPS.values():
            zipfile.ZipFile(src / "downloads" / z).extractall(base)
    return base


def gap_rates(recs, ref: date, window: int = 365) -> dict:
    G = [gaps(r, ref, window) for r in recs.values()]
    out = {}
    for rule in RULES:
        app = [g[rule] for g in G if g[rule] is not None]
        out[rule] = {"applies": len(app), "gap_open": int(sum(app)), "gap_rate": sum(app) / len(app) if app else None}
    return out


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(prog="carepath", description=__doc__)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--figures", default="figures")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)
    base = fetch(a.data)
    with open(base / "csv" / "encounters.csv") as fh:
        ref = max(date.fromisoformat(r["START"][:10]) for r in csv.DictReader(fh))  # "today" for the clinic
    C = read_csv(base / "csv")
    rates = gap_rates(C, ref)
    res = {
        "version": __version__,
        "reference_date": ref.isoformat(),
        "patients_csv": len(C),
        "alive_on_reference": sum(1 for r in C.values() if not (r.death and r.death <= ref)),
        "rules": rates,
        "fault_study": fault_study(C, base / "fhir", ref),
        "patients_fhir": len(read_fhir(base / "fhir")),
        "spec_ambiguity": {
            "calendar_year_window": gap_rates(C, ref, (ref - date(ref.year, 1, 1)).days + 1),
            "reference_date_minus_90_days": gap_rates(C, ref - timedelta(days=90)),
        },
    }
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1))
    from .report import figures, markdown

    (out / "summary.md").write_text(markdown(res))
    figures(res, Path(a.figures))
    print((out / "summary.md").read_text())
    return res


if __name__ == "__main__":
    main()
