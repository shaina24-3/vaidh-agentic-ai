#!/bin/sh
# Runs independent test groups at the same time; each has its own temporary runtime folder.
cd "$(dirname "$0")"; PY=.venv/Scripts/python.exe; [ -x $PY ] || PY=python; T=$(mktemp -d); rc=0; pids=""
r() { n=$1; shift; $PY -m pytest -q --tb=short -p no:cacheprovider "$@" > "$T/$n" 2>&1 & pids="$pids $!"; }
r core tests/test_core.py; r api tests/test_api.py; r cases tests/test_process.py -k "case or status"
for s in reactive proactive adaptive; do r story_$s "tests/test_process.py::test_full_story[$s]"; done
for p in $pids; do wait $p || rc=1; done
for f in "$T"/*; do echo "== $(basename $f): $(tail -1 $f)"; grep -E "^(E  |FAILED)" $f | cut -c1-300 | head -8; done; echo "TOTAL: $(cat "$T"/* | grep -oE '[0-9]+ passed' | awk '{n+=$1} END {print n+0}') passed, $(cat "$T"/* | grep -oE '[0-9]+ (failed|error)' | awk '{n+=$1} END {print n+0}') failed"; exit $rc
