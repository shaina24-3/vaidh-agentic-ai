import os, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]
os.environ["VAIDH_TEST_STUB"] = str(R / "tests/stub.py"); os.environ["VAIDH_RUNTIME"] = tempfile.mkdtemp(prefix="vaidh-test-")
os.environ["PYTHONPATH"] = str(R / "backend"); sys.path.insert(0, str(R / "backend"))
