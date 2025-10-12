#!/usr/bin/env bash
set -euo pipefail
python3 -m pip install pytest requests >/dev/null
python3 -m pytest -q tests/test_auth_whoami_and_append.py
