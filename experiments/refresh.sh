#!/bin/sh
# Rescore, re-verify, rebuild the report tables and evidence, and repackage from whatever has finished.
cd "$(dirname "$0")/.."; PY=.venv/Scripts/python.exe; export PYTHONIOENCODING=utf-8
$PY experiments/score.py && $PY experiments/score_strict.py && { $PY experiments/rescore_t2_dates.py; $PY experiments/rescore_t1_dates.py; $PY experiments/check_citations.py; $PY experiments/verify_rollback.py; $PY experiments/evidence.py; $PY experiments/build_report.py; } && { [ "$1" = zip ] && powershell -NoProfile -ExecutionPolicy Bypass -File package.ps1; true; }
