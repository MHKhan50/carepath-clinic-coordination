#!/bin/bash
# Downloads the Synthea sample data (synthetic patients; ~150 MB, not committed), runs tests and the cross-check.
set -e
cd "$(dirname "$0")/.."
python3 -m pip install --user -q pytest
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m carepath.run
