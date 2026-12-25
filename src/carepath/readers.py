"""Two independent readers of the same Synthea patients: the CSV export and HL7 FHIR R4 bundles.

The FHIR reader follows the standard by default. Each ``Fault`` switches on one plausible shortcut that a developer
might take, so its effect on the care-gap list can be measured (see ``faults.py``):

| Fault             | Shortcut                                                                              |
|-------------------|---------------------------------------------------------------------------------------|
| code_only         | reads Observation.code only, not Observation.component (systolic pressure is a component) |
| ignore_abatement  | ignores Condition.abatementDateTime, so resolved conditions stay active for ever      |
| local_dates       | takes the calendar date from the local timestamp instead of converting to UTC         |
| first_coding_only | reads only the first coding of a CodeableConcept                                      |
| no_period         | reads Procedure.performedDateTime only, not performedPeriod                           |
| no_values         | reads the observation date but not valueQuantity, so control measures cannot run      |
| string_values     | parses values from Observation.valueString only (wrong field for numeric results)     |
"""

from __future__ import annotations

import csv
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, Optional

from .rules import Record

FAULTS = ("code_only", "ignore_abatement", "local_dates", "first_coding_only", "no_period", "no_values",
          "string_values")  # fmt: skip


def utc_date(s: Optional[str]) -> Optional[date]:
    """Calendar date in UTC. Date-only strings are returned as they are."""
    if not s:
        return None
    if len(s) <= 10:
        return date.fromisoformat(s)
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).date()


def local_date(s: Optional[str]) -> Optional[date]:
    return date.fromisoformat(s[:10]) if s else None


def _float(x) -> Optional[float]:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_csv(folder) -> Dict[str, Record]:
    f = Path(folder)
    with open(f / "patients.csv") as fh:
        recs = {
            r["Id"]: Record(birth=utc_date(r["BIRTHDATE"]), death=utc_date(r["DEATHDATE"])) for r in csv.DictReader(fh)
        }
    with open(f / "conditions.csv") as fh:
        for r in csv.DictReader(fh):
            recs[r["PATIENT"]].conditions.append((r["CODE"], utc_date(r["START"]), utc_date(r["STOP"])))
    with open(f / "observations.csv") as fh:
        for r in csv.DictReader(fh):
            v = _float(r["VALUE"]) if r["TYPE"] == "numeric" else None
            recs[r["PATIENT"]].observations.setdefault(r["CODE"], []).append((utc_date(r["DATE"]), v))
    with open(f / "immunizations.csv") as fh:
        for r in csv.DictReader(fh):
            recs[r["PATIENT"]].vaccines.append((r["CODE"], utc_date(r["DATE"])))
    with open(f / "procedures.csv") as fh:
        for r in csv.DictReader(fh):
            recs[r["PATIENT"]].procedures.append((r["CODE"], utc_date(r["START"])))
    return recs


def _codes(cc, system: str, first_only: bool) -> list:
    codings = (cc or {}).get("coding", [])
    if first_only:
        codings = codings[:1]
    return [c["code"] for c in codings if system in c.get("system", "")]


def read_fhir(folder, faults: Iterable[str] = ()) -> Dict[str, Record]:
    fs: FrozenSet[str] = frozenset(faults)
    unknown = fs - set(FAULTS)
    if unknown:
        raise ValueError(f"unknown faults: {sorted(unknown)}")
    when = local_date if "local_dates" in fs else utc_date
    first = "first_coding_only" in fs

    def value(r) -> Optional[float]:
        if "no_values" in fs:
            return None
        if "string_values" in fs:
            return _float(r.get("valueString"))
        return _float((r.get("valueQuantity") or {}).get("value"))

    recs = {}
    for fp in sorted(Path(folder).glob("*.json")):
        with open(fp) as fh:
            b = json.load(fh)
        res = [e["resource"] for e in b.get("entry", [])]
        pats = [r for r in res if r["resourceType"] == "Patient"]
        if not pats:
            continue
        p = pats[0]
        rec = Record(birth=utc_date(p["birthDate"]), death=when(p.get("deceasedDateTime")))
        for r in res:
            t = r["resourceType"]
            if t == "Condition":
                stop = None if "ignore_abatement" in fs else when(r.get("abatementDateTime"))
                for c in _codes(r.get("code"), "snomed", first):
                    rec.conditions.append((c, when(r.get("onsetDateTime")), stop))
            elif t == "Observation":
                d = when(r.get("effectiveDateTime"))
                for c in _codes(r.get("code"), "loinc", first):
                    rec.observations.setdefault(c, []).append((d, value(r)))
                if "code_only" not in fs:
                    for comp in r.get("component", []):
                        for c in _codes(comp.get("code"), "loinc", first):
                            rec.observations.setdefault(c, []).append((d, value(comp)))
            elif t == "Immunization" and r.get("status", "completed") == "completed":
                for c in _codes(r.get("vaccineCode"), "cvx", first):
                    rec.vaccines.append((c, when(r.get("occurrenceDateTime"))))
            elif t == "Procedure" and r.get("status", "completed") == "completed":
                start = r.get("performedDateTime")
                if start is None and "no_period" not in fs:
                    start = (r.get("performedPeriod") or {}).get("start")
                for c in _codes(r.get("code"), "snomed", first):
                    rec.procedures.append((c, when(start)))
        recs[p["id"]] = rec
    return recs
