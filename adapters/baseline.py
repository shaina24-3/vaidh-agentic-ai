"""Common-benchmark adapter: case JSON path in, one result JSON object out."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from vaidh.case_engine import adapter
adapter("baseline")
