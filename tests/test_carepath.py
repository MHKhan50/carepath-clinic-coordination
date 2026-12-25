from datetime import date

import pytest

from carepath.readers import utc_date
from carepath.rules import RULES, Record, gaps, latest_value

REF = date(2021, 11, 19)


def test_process_rules():
    r = Record(
        birth=date(1950, 1, 1),
        conditions=[("44054006", date(2010, 1, 1), None)],
        observations={"4548-4": [(date(2021, 6, 1), 7.1)], "39156-5": [(date(2021, 6, 1), 27.0)]},
        vaccines=[("140", date(2020, 10, 1))],
        procedures=[("73761001", date(2015, 3, 1))],
    )
    g = gaps(r, REF)
    assert set(g) == set(RULES)
    assert g["diabetes_hba1c"] is False and g["diabetes_hba1c_control"] is False
    assert g["diabetes_kidney"] is True  # no creatinine
    assert g["hypertension_bp"] is None and g["flu_65"] is True
    assert g["colorectal_50_75"] is False  # colonoscopy within 10 years
    assert g["bmi_adult"] is False and g["depression_screen_12"] is True


def test_control_rules_use_the_latest_value_in_the_window():
    r = Record(
        birth=date(1960, 1, 1),
        conditions=[("59621000", date(2000, 1, 1), None)],
        observations={"8480-6": [(date(2021, 1, 1), 150.0), (date(2021, 9, 1), 128.0), (date(2019, 1, 1), 170.0)]},
    )
    assert latest_value(r, "8480-6", REF) == 128.0
    assert gaps(r, REF)["hypertension_control"] is False
    r.observations["8480-6"].append((date(2021, 10, 1), 142.0))
    assert gaps(r, REF)["hypertension_control"] is True


def test_dead_or_resolved_do_not_count():
    assert all(v is None for v in gaps(Record(birth=date(1940, 1, 1), death=date(2020, 1, 1)), REF).values())
    r = Record(birth=date(1990, 1, 1), conditions=[("59621000", date(2010, 1, 1), date(2015, 1, 1))])
    assert gaps(r, REF)["hypertension_bp"] is None


def test_window_parameter():
    r = Record(birth=date(1950, 1, 1), vaccines=[("140", date(2020, 12, 1))])
    assert gaps(r, REF)["flu_65"] is False
    assert gaps(r, REF, window=(REF - date(2021, 1, 1)).days + 1)["flu_65"] is True


@pytest.mark.parametrize(
    "s,expected",
    [
        ("2021-11-19", date(2021, 11, 19)),
        ("2021-11-19T23:30:00-05:00", date(2021, 11, 20)),
        ("2021-11-19T01:00:00Z", date(2021, 11, 19)),
        (None, None),
    ],
)
def test_utc_date(s, expected):
    assert utc_date(s) == expected
