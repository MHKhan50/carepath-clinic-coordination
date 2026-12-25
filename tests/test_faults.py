"""Hand-written FHIR fixtures that expose every reader fault, including the three that the CSV cross-check on the
Synthea sample cannot detect (ignore_abatement, local_dates, first_coding_only)."""

import json
from datetime import date

import pytest

from carepath.faults import compare, total_errors
from carepath.readers import FAULTS, read_fhir
from carepath.rules import Record, gaps

REF = date(2021, 11, 19)
L, S, CVX = "http://loinc.org", "http://snomed.info/sct", "http://hl7.org/fhir/sid/cvx"


def cc(system, code, extra=None):
    coding = [{"system": system, "code": code}]
    if extra:
        coding.insert(0, extra)
    return {"coding": coding}


def bundle(tmp_path, *resources, pid="p", birth="1960-01-01"):
    b = {
        "entry": [{"resource": {"resourceType": "Patient", "id": pid, "birthDate": birth}}]
        + [{"resource": r} for r in resources]
    }
    (tmp_path / f"{pid}.json").write_text(json.dumps(b))
    return tmp_path


HTN = {"resourceType": "Condition", "onsetDateTime": "2000-01-01", "code": cc(S, "59621000")}


def test_components_hold_systolic(tmp_path):
    bp = {
        "resourceType": "Observation",
        "effectiveDateTime": "2021-05-01T10:00:00Z",
        "code": cc(L, "85354-9"),
        "component": [{"code": cc(L, "8480-6"), "valueQuantity": {"value": 150}}],
    }
    f = bundle(tmp_path, HTN, bp)
    assert gaps(read_fhir(f)["p"], REF)["hypertension_control"] is True
    assert gaps(read_fhir(f, ["code_only"])["p"], REF)["hypertension_bp"] is True  # false gap


def test_ignore_abatement(tmp_path):
    resolved = {
        "resourceType": "Condition",
        "onsetDateTime": "2000-01-01",
        "abatementDateTime": "2010-01-01",
        "code": cc(S, "59621000"),
    }
    f = bundle(tmp_path, resolved)
    assert gaps(read_fhir(f)["p"], REF)["hypertension_bp"] is None
    assert gaps(read_fhir(f, ["ignore_abatement"])["p"], REF)["hypertension_bp"] is True


def test_local_dates_shift_the_window_edge(tmp_path):
    # 18 Nov 2020 at 23:30 in New York is 19 Nov 2020 04:30 UTC: inside a 365-day window ending 19 Nov 2021 (UTC),
    # outside it if the local calendar date is used.
    flu = {
        "resourceType": "Immunization",
        "status": "completed",
        "occurrenceDateTime": "2020-11-19T23:30:00-05:00",
        "vaccineCode": cc(CVX, "140"),
    }
    f = bundle(tmp_path, flu, birth="1940-01-01")
    assert gaps(read_fhir(f)["p"], REF)["flu_65"] is False
    assert gaps(read_fhir(f, ["local_dates"])["p"], REF)["flu_65"] is True


def test_first_coding_only(tmp_path):
    bmi = {
        "resourceType": "Observation",
        "effectiveDateTime": "2021-06-01T10:00:00Z",
        "code": cc(L, "39156-5", extra={"system": "http://example.org/local", "code": "BMI"}),
        "valueQuantity": {"value": 24},
    }
    f = bundle(tmp_path, bmi)
    assert gaps(read_fhir(f)["p"], REF)["bmi_adult"] is False
    assert gaps(read_fhir(f, ["first_coding_only"])["p"], REF)["bmi_adult"] is True


def test_procedure_period(tmp_path):
    colo = {
        "resourceType": "Procedure",
        "status": "completed",
        "code": cc(S, "73761001"),
        "performedPeriod": {"start": "2016-02-01T09:00:00Z", "end": "2016-02-01T10:00:00Z"},
    }
    f = bundle(tmp_path, colo)
    assert gaps(read_fhir(f)["p"], REF)["colorectal_50_75"] is False
    assert gaps(read_fhir(f, ["no_period"])["p"], REF)["colorectal_50_75"] is True


@pytest.mark.parametrize("fault", ["no_values", "string_values"])
def test_value_faults_drop_control_measures(tmp_path, fault):
    dm = {"resourceType": "Condition", "onsetDateTime": "2000-01-01", "code": cc(S, "44054006")}
    a1c = {
        "resourceType": "Observation",
        "effectiveDateTime": "2021-06-01T10:00:00Z",
        "code": cc(L, "4548-4"),
        "valueQuantity": {"value": 10.2},
    }
    f = bundle(tmp_path, dm, a1c)
    assert gaps(read_fhir(f)["p"], REF)["diabetes_hba1c_control"] is True
    assert gaps(read_fhir(f, [fault])["p"], REF)["diabetes_hba1c_control"] is None


def test_every_fault_has_a_fixture():
    covered = {
        "code_only",
        "ignore_abatement",
        "local_dates",
        "first_coding_only",
        "no_period",
        "no_values",
        "string_values",
    }
    assert covered == set(FAULTS)


def test_unknown_fault_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        read_fhir(bundle(tmp_path), ["typo"])


def test_compare_counts_error_kinds():
    ref = {"a": Record(birth=date(1950, 1, 1), vaccines=[("140", date(2021, 10, 1))])}
    bad = {"a": Record(birth=date(1950, 1, 1))}
    cmp = compare(ref, bad, REF)
    assert cmp["flu_65"]["false_gap"] == 1 and total_errors(cmp) == 1
    assert total_errors(compare(ref, ref, REF)) == 0
