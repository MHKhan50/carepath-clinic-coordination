"""Differential testing of FHIR readers against the CSV export of the same patients.

For each injected reader fault, every rule is evaluated on both sources and compared patient by patient:

* false gap: the faulty FHIR reader calls a patient overdue who is not (the patient is called in for nothing)
* missed gap: the faulty reader says done when the patient is overdue (a patient who needs care is not called)
* applicability change: the reader puts a patient in or out of a rule's population

A fault is **detected** by the cross-check when it causes at least one disagreement on this data.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, Iterable

from .readers import FAULTS, Record, read_fhir
from .rules import RULES, gaps


def compare(reference: Dict[str, Record], other: Dict[str, Record], ref: date) -> Dict[str, Dict[str, int]]:
    both = sorted(set(reference) & set(other))
    out = {r: {"applies": 0, "false_gap": 0, "missed_gap": 0, "applicability_changed": 0} for r in RULES}
    for p in both:
        a, b = gaps(reference[p], ref), gaps(other[p], ref)
        for r in RULES:
            if a[r] is not None:
                out[r]["applies"] += 1
            if (a[r] is None) != (b[r] is None):
                out[r]["applicability_changed"] += 1
            elif a[r] is not None:
                out[r]["false_gap"] += int(b[r] and not a[r])
                out[r]["missed_gap"] += int(a[r] and not b[r])
    return out


def total_errors(cmp: Dict[str, Dict[str, int]]) -> int:
    return sum(v["false_gap"] + v["missed_gap"] + v["applicability_changed"] for v in cmp.values())


def fault_study(reference: Dict[str, Record], fhir_folder, ref: date, faults: Iterable[str] = FAULTS) -> Dict:
    res = {"correct_reader": compare(reference, read_fhir(fhir_folder), ref), "faults": {}}
    for f in faults:
        cmp = compare(reference, read_fhir(fhir_folder, [f]), ref)
        res["faults"][f] = {
            "by_rule": cmp,
            "errors": total_errors(cmp),
            "detected": total_errors(cmp) > 0,
            "rules_affected": [
                r for r, v in cmp.items() if v["false_gap"] + v["missed_gap"] + v["applicability_changed"]
            ],
        }
    return res
