"""Paths, model configurations and the evaluation-only file guard."""
from __future__ import annotations
import os, sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("VAIDH_DATA", ROOT / "VAIDH_Agentic_AI_Data_230"))
RUNTIME = Path(os.environ.get("VAIDH_RUNTIME", ROOT / "runtime"))
RESULTS = ROOT / "results"
RUNTIME.mkdir(parents=True, exist_ok=True)
load_dotenv(ROOT / ".env")

# One logical name -> provider settings. Prices: console.groq.com/docs/models, read 2026-12-28 (USD per 1M tokens).
MODELS = {
    "gpt-oss-120b": {"id": "openai/gpt-oss-120b", "in": 0.33, "out": 0.71, "extra": {"reasoning_effort": "low"}},
    "gpt-oss-20b": {"id": "openai/gpt-oss-20b", "in": 0.17, "out": 0.36, "extra": {"reasoning_effort": "low"}},
    "gpt-oss-20b-medium": {"id": "openai/gpt-oss-20b", "in": 0.17, "out": 0.36, "extra": {"reasoning_effort": "medium"}},
    "qwen3.8-27b": {"id": "qwen/qwen3.8-27b", "in": 0.80, "out": 4.00, "extra": {}},
}
DEFAULT_MODEL = os.environ.get("VAIDH_MODEL", "gpt-oss-120b")
FREE_LIMITS = {"rpm": 8, "rpd": 100, "tpm": 8000, "tpd": 200_000}

EVALUATION_ONLY = ("common/expected.json", "research/reference_evidence.json")
_evaluator = False


class EvaluationFileAccess(PermissionError):
    pass


def _audit(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)) and not _evaluator:
        p = os.fsdecode(args[0]).replace("\\", "/").lower()
        if p.endswith(EVALUATION_ONLY) or p in ("expected.json", "reference_evidence.json"):
            raise EvaluationFileAccess("evaluation-only file is blocked in agent processes: " + p.rsplit("/", 1)[-1])


sys.addaudithook(_audit)


def enable_evaluator_access():
    """Called ONLY by experiments/score_*.py, which run as separate processes after agent runs end."""
    global _evaluator
    _evaluator = True
