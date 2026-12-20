"""Three care-gap rules, simplified from common primary-care quality measures. A gap is open when the patient is alive
on the reference date, the rule applies, and the required item is missing in the 365 days before that date.
  diabetes_hba1c      active diabetes (SNOMED 44054006)        -> HbA1c (LOINC 4548-4)
  hypertension_bp     active hypertension (SNOMED 59621000)    -> systolic blood pressure (LOINC 8480-6)
  flu_65              age 65 or over                           -> influenza vaccine (CVX codes below)
Both readers produce the same small record per patient, so the rules run once on either source."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional

DIABETES, HYPERTENSION = "44054006", "59621000"
HBA1C, SYSTOLIC = "4548-4", "8480-6"
FLU_CVX = {
    "88",
    "111",
    "135",
    "140",
    "141",
    "144",
    "149",
    "150",
    "153",
    "155",
    "158",
    "161",
    "166",
    "168",
    "171",
    "185",
    "186",
    "197",
    "205",
}
RULES = ("diabetes_hba1c", "hypertension_bp", "flu_65")


@dataclass
class Record:
    birth: date
    death: Optional[date] = None
    conditions: List[tuple] = field(default_factory=list)  # (code, start, stop or None)
    observations: Dict[str, List[date]] = field(default_factory=dict)
    vaccines: List[tuple] = field(default_factory=list)  # (cvx, date)


def active(rec: Record, code: str, ref: date) -> bool:
    return any(c == code and s <= ref and (e is None or e > ref) for c, s, e in rec.conditions)


def recent(dates, ref: date) -> bool:
    lo = ref - timedelta(days=365)
    return any(lo < d <= ref for d in dates)


def age(rec: Record, ref: date) -> int:
    return ref.year - rec.birth.year - ((ref.month, ref.day) < (rec.birth.month, rec.birth.day))


def gaps(rec: Record, ref: date) -> Dict[str, Optional[bool]]:
    """None: rule does not apply. True: gap open. False: done."""
    if rec.death is not None and rec.death <= ref or rec.birth > ref:
        return {r: None for r in RULES}
    out = {}
    out["diabetes_hba1c"] = (not recent(rec.observations.get(HBA1C, []), ref)) if active(rec, DIABETES, ref) else None
    out["hypertension_bp"] = (
        (not recent(rec.observations.get(SYSTOLIC, []), ref)) if active(rec, HYPERTENSION, ref) else None
    )
    out["flu_65"] = (not recent([d for c, d in rec.vaccines if c in FLU_CVX], ref)) if age(rec, ref) >= 65 else None
    return out
