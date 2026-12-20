"""Gap rates on the CSV export, and agreement of the CSV and FHIR readers on the patients present in both."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import zipfile
from datetime import date
from pathlib import Path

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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    a = ap.parse_args(argv)
    base = fetch(a.data)
    # Reference date: the last encounter in the export ("today" for the clinic).
    ref = max(date.fromisoformat(r["START"][:10]) for r in csv.DictReader(open(base / "csv" / "encounters.csv")))
    C = read_csv(base / "csv")
    F = read_fhir(base / "fhir")
    Fn = read_fhir(base / "fhir", components=False)
    G = {p: gaps(r, ref) for p, r in C.items()}
    res = {
        "reference_date": ref.isoformat(),
        "patients_csv": len(C),
        "patients_fhir": len(F),
        "alive_on_reference": sum(1 for r in C.values() if not (r.death and r.death <= ref)),
        "rules": {},
    }
    for rule in RULES:
        app = [g[rule] for g in G.values() if g[rule] is not None]
        res["rules"][rule] = {
            "applies": len(app),
            "gap_open": int(sum(app)),
            "gap_rate": sum(app) / len(app) if app else None,
        }
    both = sorted(set(C) & set(F))
    for name, FF in (("fhir_with_components", F), ("fhir_code_only", Fn)):
        dis = {r: [] for r in RULES}
        for p in both:
            gc, gf = gaps(C[p], ref), gaps(FF[p], ref)
            for r in RULES:
                if gc[r] != gf[r]:
                    dis[r].append(p)
        res[name] = {
            "patients_compared": len(both),
            "applies_in_both": {r: sum(1 for p in both if gaps(C[p], ref)[r] is not None) for r in RULES},
            "disagreements": {r: len(v) for r, v in dis.items()},
            "false_gaps_vs_csv": {
                r: sum(1 for p in v if gaps(FF[p], ref)[r] and not gaps(C[p], ref)[r]) for r, v in dis.items()
            },
        }
    Path(a.out).mkdir(exist_ok=True)
    Path(a.out, "summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
