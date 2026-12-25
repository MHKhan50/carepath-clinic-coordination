Reference date 2021-11-19; 1163 patients in the CSV export (1000 alive); 555 also as FHIR R4 bundles.

## Care gaps (CSV export)

| Rule | Applies | Gaps open | Rate |
|---|---|---|---|
| diabetes_hba1c | 60 | 5 | 8.3% |
| diabetes_hba1c_control | 55 | 0 | 0.0% |
| diabetes_kidney | 60 | 6 | 10.0% |
| hypertension_bp | 252 | 3 | 1.2% |
| hypertension_control | 249 | 90 | 36.1% |
| flu_65 | 156 | 16 | 10.3% |
| colorectal_50_75 | 286 | 95 | 33.2% |
| depression_screen_12 | 858 | 354 | 41.3% |
| bmi_adult | 776 | 126 | 16.2% |

## Reader faults: errors against the CSV reference

| Fault | Detected | Errors | False gaps | Missed gaps | Population changes | Rules affected |
|---|---|---|---|---|---|---|
| none (correct reader) | - | 0 | 0 | 0 | 0 | - |
| code_only | yes | 252 | 126 | 0 | 126 | hypertension_bp, hypertension_control |
| ignore_abatement | no | 0 | 0 | 0 | 0 | - |
| local_dates | no | 0 | 0 | 0 | 0 | - |
| first_coding_only | no | 0 | 0 | 0 | 0 | - |
| no_period | yes | 88 | 88 | 0 | 0 | colorectal_50_75 |
| no_values | yes | 149 | 0 | 0 | 149 | diabetes_hba1c_control, hypertension_control |
| string_values | yes | 149 | 0 | 0 | 149 | diabetes_hba1c_control, hypertension_control |

## Specification ambiguity: gap rate by rule

| Rule | 365-day window | calendar year to date | reference date 90 days earlier |
|---|---|---|---|
| diabetes_hba1c | 8.3% (5/60) | 13.3% (8/60) | 6.7% (4/60) |
| diabetes_hba1c_control | 0.0% (0/55) | 0.0% (0/52) | 0.0% (0/56) |
| diabetes_kidney | 10.0% (6/60) | 15.0% (9/60) | 8.3% (5/60) |
| hypertension_bp | 1.2% (3/252) | 7.5% (19/252) | 2.4% (6/249) |
| hypertension_control | 36.1% (90/249) | 36.5% (85/233) | 33.7% (82/243) |
| flu_65 | 10.3% (16/156) | 18.6% (29/156) | 10.6% (16/151) |
| colorectal_50_75 | 33.2% (95/286) | 33.2% (95/286) | 33.0% (95/288) |
| depression_screen_12 | 41.3% (354/858) | 46.2% (396/858) | 39.8% (340/854) |
| bmi_adult | 16.2% (126/776) | 23.7% (184/776) | 16.6% (128/772) |
