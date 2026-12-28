#!/bin/sh
# Official checker: 36 common-case runs. gpt-oss-20b for the 12-case comparison, qwen for the repeats (free-tier request limits are per model).
cd "$(dirname "$0")/../VAIDH_Agentic_AI_Data_230/common"; PY="$(cd ../..; pwd -W 2>/dev/null || pwd)/.venv/Scripts/python.exe"; O=../../results; export PYTHONDONTWRITEBYTECODE=1
if [ "$1" = repeats ]; then export VAIDH_BENCH_MODEL=qwen3.8-27b
  $PY check.py --only C10 C12 --repeat 3 --output $O/base3.json --agent $PY ../../adapters/baseline.py
  $PY check.py --only C10 C12 --repeat 3 --output $O/proposed3.json --agent $PY ../../adapters/agent.py
else export VAIDH_BENCH_MODEL=gpt-oss-20b
  $PY check.py --output $O/$1.json --agent $PY ../../adapters/$([ "$1" = proposed ] && echo agent || echo baseline).py; fi
