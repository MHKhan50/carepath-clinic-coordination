#!/bin/bash
# Installs the package, runs the tests, downloads the Synthea sample (not committed) and runs the study (< 2 min).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -q -e ".[dev]"
python3 -m pytest -q
carepath --data data --out results --figures figures
