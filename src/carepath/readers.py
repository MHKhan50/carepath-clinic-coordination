"""Two independent readers of the same Synthea patients: the CSV export and FHIR R4 bundles.
In FHIR, systolic pressure is a component of the blood-pressure panel (LOINC 85354-9), not an Observation of its
own; `components=False` reproduces a reader that only looks at Observation.code."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path
from typing import Dict, Optional

from .rules import Record


def d(s: Optional[str]) -> Optional[date]:
    return date.fromisoformat(s[:10]) if s else None


def read_csv(folder: str) -> Dict[str, Record]:
    f = Path(folder)
    recs = {
        r["Id"]: Record(birth=d(r["BIRTHDATE"]), death=d(r["DEATHDATE"]))
        for r in csv.DictReader(open(f / "patients.csv"))
    }
    for r in csv.DictReader(open(f / "conditions.csv")):
        recs[r["PATIENT"]].conditions.append((r["CODE"], d(r["START"]), d(r["STOP"])))
    for r in csv.DictReader(open(f / "observations.csv")):
        recs[r["PATIENT"]].observations.setdefault(r["CODE"], []).append(d(r["DATE"]))
    for r in csv.DictReader(open(f / "immunizations.csv")):
        recs[r["PATIENT"]].vaccines.append((r["CODE"], d(r["DATE"])))
    return recs


def _codes(cc, system):
    return [c["code"] for c in (cc or {}).get("coding", []) if system in c.get("system", "")]


def read_fhir(folder: str, components: bool = True) -> Dict[str, Record]:
    recs = {}
    for fp in sorted(Path(folder).glob("*.json")):
        b = json.load(open(fp))
        res = [e["resource"] for e in b.get("entry", [])]
        pats = [r for r in res if r["resourceType"] == "Patient"]
        if not pats:
            continue
        p = pats[0]
        rec = Record(birth=d(p["birthDate"]), death=d(p.get("deceasedDateTime")))
        for r in res:
            t = r["resourceType"]
            if t == "Condition":
                for c in _codes(r.get("code"), "snomed"):
                    rec.conditions.append((c, d(r.get("onsetDateTime")), d(r.get("abatementDateTime"))))
            elif t == "Observation":
                when = d(r.get("effectiveDateTime"))
                for c in _codes(r.get("code"), "loinc"):
                    rec.observations.setdefault(c, []).append(when)
                if components:
                    for comp in r.get("component", []):
                        for c in _codes(comp.get("code"), "loinc"):
                            rec.observations.setdefault(c, []).append(when)
            elif t == "Immunization":
                for c in _codes(r.get("vaccineCode"), "cvx"):
                    rec.vaccines.append((c, d(r.get("occurrenceDateTime"))))
        recs[p["id"]] = rec
    return recs
