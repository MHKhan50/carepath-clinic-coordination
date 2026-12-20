import json
from datetime import date

from carepath.readers import read_fhir
from carepath.rules import Record, gaps

REF = date(2021, 11, 19)


def test_rules():
    r = Record(
        birth=date(1950, 1, 1),
        conditions=[("44054006", date(2010, 1, 1), None)],
        observations={"4548-4": [date(2021, 6, 1)]},
        vaccines=[("140", date(2020, 10, 1))],
    )
    g = gaps(r, REF)
    assert g == {"diabetes_hba1c": False, "hypertension_bp": None, "flu_65": True}


def test_dead_or_resolved_do_not_count():
    assert all(v is None for v in gaps(Record(birth=date(1940, 1, 1), death=date(2020, 1, 1)), REF).values())
    r = Record(birth=date(1990, 1, 1), conditions=[("59621000", date(2010, 1, 1), date(2015, 1, 1))])
    assert gaps(r, REF)["hypertension_bp"] is None


def test_fhir_components_hold_systolic(tmp_path):
    b = {
        "entry": [
            {"resource": {"resourceType": "Patient", "id": "p", "birthDate": "1960-01-01"}},
            {
                "resource": {
                    "resourceType": "Condition",
                    "onsetDateTime": "2000-01-01",
                    "code": {"coding": [{"system": "http://snomed.info/sct", "code": "59621000"}]},
                }
            },
            {
                "resource": {
                    "resourceType": "Observation",
                    "effectiveDateTime": "2021-05-01",
                    "code": {"coding": [{"system": "http://loinc.org", "code": "85354-9"}]},
                    "component": [{"code": {"coding": [{"system": "http://loinc.org", "code": "8480-6"}]}}],
                }
            },
        ]
    }
    (tmp_path / "p.json").write_text(json.dumps(b))
    assert gaps(read_fhir(str(tmp_path))["p"], REF)["hypertension_bp"] is False
    assert gaps(read_fhir(str(tmp_path), components=False)["p"], REF)["hypertension_bp"] is True
