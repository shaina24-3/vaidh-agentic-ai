"""Opens a finished ZIP and fails if anything restricted or private is inside. Prints file names only, never a secret's value.
python experiments/check_zip.py VAIDH_submission.zip"""
import hashlib, json, re, sys, zipfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]; DATA = R / "VAIDH_Agentic_AI_Data_230"
ANSWERS = ("common/expected.json", "research/reference_evidence.json")  # recognised by the hashes in the supplied manifest; the files themselves are never opened
NAMES = re.compile(r"(^|/)(expected\.json|reference_evidence\.json|\.env(\.(?!example$)[^/]+)?|id_rsa[^/]*|credentials[^/]*|REPORT_NOTES\.md|DEMO_SCRIPT\.md|FINAL_CHECKLIST\.md|[^/]+\.(pem|key|pfx|db|db-wal|db-shm|sqlite3?|log))$|(^|/)(node_modules|\.next|\.venv|\.git|runtime|__pycache__)/", re.I)
SECRETS = {"Groq key": rb"gsk_[A-Za-z0-9]{20,}", "OpenAI-style key": rb"\bsk-[A-Za-z0-9_-]{20,}", "GitHub token": rb"\bgh[pousr]_[A-Za-z0-9]{30,}", "Hugging Face token": rb"\bhf_[A-Za-z0-9]{30,}", "AWS key": rb"\bAKIA[0-9A-Z]{16}\b",
           "Groq account ID": rb"\borg_[a-z0-9]{20,}", "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", "bearer token": rb"Bearer [A-Za-z0-9_\-.]{25,}", "Windows user folder": rb"(?i)[a-z]:(\\\\|\\|/)users(\\\\|\\|/)(?!public)[a-z0-9._-]+", "personal email": rb"(?i)\b[a-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail|icloud)\.com\b"}


def env_values():
    f = R / ".env"; out = []
    for l in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        k, _, v = l.partition("="); v = v.strip().strip("\"'")
        if re.search(r"KEY|TOKEN|SECRET|PASS", k) and len(v) > 8: out.append(v.encode())
    return out


def check(path):
    z = zipfile.ZipFile(path); bad = [f"broken file: {z.testzip()}"] if z.testzip() else []; live = env_values(); hashes = {f["sha256"] for f in json.loads((DATA / "file_manifest.json").read_text(encoding="utf-8"))["files"] if f["path"] in ANSWERS}; files = [i for i in z.infolist() if not i.is_dir()]
    if len(hashes) != 2: bad.append("could not find both answer-file hashes in the manifest")
    for i in files:
        n = i.filename.replace("\\", "/"); b = z.read(i)
        if NAMES.search(n): bad.append(f"forbidden file: {n}")
        if hashlib.sha256(b).hexdigest() in hashes: bad.append(f"answer file under another name: {n}")
        if any(v in b for v in live): bad.append(f"a value from .env: {n}")
        bad += [f"{k}: {n}" for k, p in SECRETS.items() if re.search(p, b)]
    return files, bad


if __name__ == "__main__":
    files, bad = check(sys.argv[1]); print(f"{len(files)} files checked inside the ZIP, {len(bad)} problems"); print("\n".join(bad[:60])); sys.exit(bool(bad))
