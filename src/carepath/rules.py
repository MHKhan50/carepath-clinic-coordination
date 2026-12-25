"""Care-gap rules, simplified from common primary-care quality measures.

A gap is open when the patient is alive on the reference date, the rule applies, and the required item is missing
(process measures) or the latest result is out of range (control measures) in the look-back window.

| Rule                   | Applies to                              | Gap when                                         |
|------------------------|-----------------------------------------|--------------------------------------------------|
| diabetes_hba1c         | active diabetes (SNOMED 44054006)       | no HbA1c (LOINC 4548-4) in 12 months             |
| diabetes_hba1c_control | active diabetes with an HbA1c in 12 m.  | latest HbA1c above 9.0%                          |
| diabetes_kidney        | active diabetes                         | no creatinine (LOINC 38483-4) in 12 months       |
| hypertension_bp        | active hypertension (SNOMED 59621000)   | no systolic pressure (LOINC 8480-6) in 12 months |
| hypertension_control   | active hypertension with a reading      | latest systolic pressure 140 mmHg or above       |
| flu_65                 | age 65 or over                          | no influenza vaccine (CVX codes) in 12 months    |
| colorectal_50_75       | age 50 to 75                            | no colonoscopy in 10 years and no FOBT in 1 year |
| depression_screen_12   | age 12 or over                          | no PHQ-2 score (LOINC 55758-7) in 12 months      |
| bmi_adult              | age 18 or over                          | no BMI (LOINC 39156-5) in 12 months              |

Both readers produce the same ``Record`` per patient, so the rules run once on either source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

DIABETES, HYPERTENSION = "44054006", "59621000"
HBA1C, SYSTOLIC, CREATININE, PHQ2, BMI = "4548-4", "8480-6", "38483-4", "55758-7", "39156-5"
COLONOSCOPY, FOBT = "73761001", "104435004"
FLU_CVX = {"88", "111", "135", "140", "141", "144", "149", "150", "153", "155", "158", "161", "166", "168", "171",
           "185", "186", "197", "205"}  # fmt: skip
RULES = (
    "diabetes_hba1c",
    "diabetes_hba1c_control",
    "diabetes_kidney",
    "hypertension_bp",
    "hypertension_control",
    "flu_65",
    "colorectal_50_75",
    "depression_screen_12",
    "bmi_adult",
)


@dataclass
class Record:
    birth: date
    death: Optional[date] = None
    conditions: List[tuple] = field(default_factory=list)  # (code, start, stop or None)
    observations: Dict[str, List[Tuple[date, Optional[float]]]] = field(default_factory=dict)  # code -> (date, value)
    vaccines: List[tuple] = field(default_factory=list)  # (cvx, date)
    procedures: List[tuple] = field(default_factory=list)  # (snomed, date)


def active(rec: Record, code: str, ref: date) -> bool:
    return any(c == code and s is not None and s <= ref and (e is None or e > ref) for c, s, e in rec.conditions)


def within(d: Optional[date], ref: date, days: int) -> bool:
    return d is not None and ref - timedelta(days=days) < d <= ref


def recent(dates, ref: date, days: int = 365) -> bool:
    return any(within(d, ref, days) for d in dates)


def obs_dates(rec: Record, code: str) -> List[date]:
    return [d for d, _ in rec.observations.get(code, [])]


def latest_value(rec: Record, code: str, ref: date, days: int = 365) -> Optional[float]:
    """Value of the most recent observation in the window (ties: the larger value, so results are order-free)."""
    vals = [(d, v) for d, v in rec.observations.get(code, []) if within(d, ref, days) and v is not None]
    return max(vals)[1] if vals else None


def age(rec: Record, ref: date) -> int:
    return ref.year - rec.birth.year - ((ref.month, ref.day) < (rec.birth.month, rec.birth.day))


def gaps(rec: Record, ref: date, window: int = 365) -> Dict[str, Optional[bool]]:
    """None: the rule does not apply. True: gap open. False: done.

    ``window`` is the look-back for the 12-month items (365 days by default; the 10-year colonoscopy look-back is
    fixed).
    """
    if (rec.death is not None and rec.death <= ref) or rec.birth > ref:
        return {r: None for r in RULES}
    a = age(rec, ref)
    dm, htn = active(rec, DIABETES, ref), active(rec, HYPERTENSION, ref)
    hba1c, sbp = latest_value(rec, HBA1C, ref, window), latest_value(rec, SYSTOLIC, ref, window)
    procs = lambda code, days: recent([d for c, d in rec.procedures if c == code], ref, days)  # noqa: E731
    return {
        "diabetes_hba1c": (not recent(obs_dates(rec, HBA1C), ref, window)) if dm else None,
        "diabetes_hba1c_control": (hba1c > 9.0) if dm and hba1c is not None else None,
        "diabetes_kidney": (not recent(obs_dates(rec, CREATININE), ref, window)) if dm else None,
        "hypertension_bp": (not recent(obs_dates(rec, SYSTOLIC), ref, window)) if htn else None,
        "hypertension_control": (sbp >= 140) if htn and sbp is not None else None,
        "flu_65": (not recent([d for c, d in rec.vaccines if c in FLU_CVX], ref, window)) if a >= 65 else None,
        "colorectal_50_75": (not (procs(COLONOSCOPY, 3650) or procs(FOBT, window))) if 50 <= a <= 75 else None,
        "depression_screen_12": (not recent(obs_dates(rec, PHQ2), ref, window)) if a >= 12 else None,
        "bmi_adult": (not recent(obs_dates(rec, BMI), ref, window)) if a >= 18 else None,
    }
