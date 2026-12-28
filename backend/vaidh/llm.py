"""Groq client. Every HTTP attempt is counted; tokens, waits and failures are logged across processes."""
from __future__ import annotations
import json, os, re, sqlite3, threading, time
import httpx
from .config import DEFAULT_MODEL, FREE_LIMITS, MODELS, RUNTIME

URL = "https://api.groq.com/openai/v1/chat/completions"
_lock = threading.Lock()
STUB = None  # tests may set a callable(messages, purpose) -> dict. Never set by the application.


if os.environ.get("VAIDH_TEST_STUB"):  # set only by tests/conftest.py, so worker processes use the scripted model too
    import importlib.util
    _sp = importlib.util.spec_from_file_location("vaidh_test_stub", os.environ["VAIDH_TEST_STUB"]); _m = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_m); STUB = _m.reply


class LLMUnavailable(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def _usage_db():
    db = sqlite3.connect(RUNTIME / "llm_usage.db", timeout=30, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS calls(ts REAL, model TEXT, input INTEGER, output INTEGER, status TEXT, purpose TEXT, run_id TEXT)")
    return db


def quota():
    db = _usage_db(); t = time.time(); out = {}
    for name in {m["id"] for m in MODELS.values()}:
        n, i, o = db.execute("SELECT COUNT(*),COALESCE(SUM(input),0),COALESCE(SUM(output),0) FROM calls WHERE model=? AND ts>? AND status!='429'", (name, t - 86400)).fetchone()
        out[name] = {"requests_24h": n, "request_limit": 100, "tokens_24h": i + o, "token_limit": FREE_LIMITS["tpd"]}
    db.close()
    return out


def _pace(model_id, estimate):
    """Sleep until the shared per-minute window has room. Returns seconds waited."""
    waited = 0.0
    db = _usage_db()
    try:
        while True:
            t = time.time()
            rows = db.execute("SELECT ts,input+output FROM calls WHERE model=? AND ts>? AND status!='429' ORDER BY ts", (model_id, t - 61)).fetchall()
            if len(rows) < FREE_LIMITS["rpm"] and sum(r[1] for r in rows) + estimate <= FREE_LIMITS["tpm"] or not rows:
                return waited
            s = min(max(rows[0][0] + 61.5 - t, 0.5), 20)
            time.sleep(s); waited += s
    finally:
        db.close()


TYPOGRAPHY = {0x2010: "-", 0x2011: "-", 0x202F: " ", 0x00A0: " "}  # gpt-oss writes ids and dates with look-alike hyphens and spaces


def parse_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip().translate(TYPOGRAPHY)
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    a, b = text.find("{"), text.rfind("}")
    if a < 0: raise ValueError("no JSON object in model output")
    try: v = json.loads(text[a:b + 1], strict=False)
    except ValueError: v = json.loads(balance(text[a:]), strict=False)
    if not isinstance(v, dict):
        raise ValueError("model output is not a JSON object")
    return v


def balance(t):
    """Repair only bracket structure (missing or mismatched closers, trailing commas). Never touches the text of a value."""
    out, stack, instr, esc = [], [], False, False; pair = {"{": "}", "[": "]"}
    for n, ch in enumerate(t):
        if instr:
            out.append(ch); instr, esc = (True, False) if esc else (ch != '"', ch == "\\"); continue
        if ch == '"': instr = True
        elif ch in pair: stack.append(ch)
        elif ch in "}]":
            if not any(pair[s] == ch for s in stack): continue
            while pair[stack[-1]] != ch: out.append(pair[stack.pop()])
            stack.pop()
        out.append(ch)
        if ch in "}]" and not stack:
            if re.search(r"[\w\"]", t[n + 1:]): raise ValueError("the object closed early and more content follows; asking again is safer than dropping it")
            break
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out) + "".join(pair[s] for s in reversed(stack)))


def unwrap(out):
    """gpt-oss sometimes sends its finished reply as a call to a made-up tool named JSON. That is the reply, not a tool request."""
    c = out.get("calls") if isinstance(out, dict) else None
    if c and len(c) == 1 and str(c[0].get("tool")).lower() == "json" and isinstance(c[0].get("args"), dict) and {"final", "calls"} & set(c[0]["args"]): return c[0]["args"]
    return out


def tool_specs(tools):
    """{name: {"does": str, "args": [str]}} -> native function schemas."""
    return [{"type": "function", "function": {"name": n, "description": d["does"], "parameters": {"type": "object", "properties": {a: {} if a == "payload" else {"type": "integer"} if a == "k" else {"type": "array", "items": {"type": "string"}} if a == "sources" else {"type": "string"} for a in d["args"]}}}} for n, d in tools.items()]


class LLM:
    """One instance per run: owns that run's call budget and usage totals."""

    def __init__(self, model=None, max_calls=20, run_id="", on_call=None):
        self.name = model or DEFAULT_MODEL
        self.cfg = MODELS[self.name]
        self.max_calls, self.run_id, self.on_call = max_calls, run_id, on_call
        self.usage = {"model_calls": 0, "input_tokens": 0, "output_tokens": 0, "failed_calls": 0, "rate_limited": 0, "rate_limit_wait_seconds": 0.0, "max_context_tokens": 0}

    def remaining(self):
        return self.max_calls - self.usage["model_calls"]

    def cost(self):
        u = self.usage
        return round((u["input_tokens"] * self.cfg["in"] + u["output_tokens"] * self.cfg["out"]) / 1e6, 6)

    def _count(self, i, o, status, purpose, wait):
        with _lock:
            u = self.usage
            limited = status == "429"  # refused before reaching the model, so it must not use up the agent's call budget
            u["rate_limited"] = u.get("rate_limited", 0) + limited; u["model_calls"] += not limited; u["input_tokens"] += i; u["output_tokens"] += o
            u["failed_calls"] += status not in ("ok", "429"); u["max_context_tokens"] = max(u["max_context_tokens"], i)
            u["rate_limit_wait_seconds"] = round(u["rate_limit_wait_seconds"] + wait, 2)
        if STUB is None:
            db = _usage_db(); db.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?)", (time.time(), self.cfg["id"], i, o, status, purpose, self.run_id)); db.close()

    def json(self, system, user, purpose, max_tokens=1400, tools=None, plain=False) -> dict:
        user = user if isinstance(user, str) else json.dumps(user, ensure_ascii=False)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        last, attempt, limited = None, -1, 0
        while attempt < 2:
            attempt += 1
            if self.remaining() <= 0:
                raise BudgetExceeded(f"model-call budget of {self.max_calls} reached before '{purpose}'")
            t0 = time.time()
            if STUB is not None:
                out = STUB(messages, purpose); self._count(len(system + user) // 4, 50, "ok", purpose, 0)
                if self.on_call: self.on_call(purpose=purpose, model="stub", attempt=attempt + 1, status="ok", output=out)
                return out
            key = os.environ.get("GROQ_API_KEY", "").strip()
            if not key:
                raise LLMUnavailable("GROQ_API_KEY is empty. Add it to .env; no answer is generated without a real model.")
            wait = _pace(self.cfg["id"], len(system + user) // 4 + max_tokens // 2)
            status, i, o, content, note = "error", 0, 0, "", None; loose = plain or attempt > 0  # second try drops Groq's strict JSON gate, so it is not the same request again
            fmt = {"tools": tool_specs(tools), "tool_choice": "auto"} if tools else {} if loose else {"response_format": {"type": "json_object"}}
            try:
                r = httpx.post(URL, headers={"Authorization": f"Bearer {key}"}, timeout=90, json={
                    "model": self.cfg["id"], "messages": messages, "temperature": 0, "max_completion_tokens": max_tokens,
                    **fmt, **self.cfg["extra"]})
                if "x-ratelimit-remaining-requests" in r.headers:
                    (RUNTIME / f"quota-{self.cfg['id'].split('/')[-1]}.json").write_text(json.dumps({"remaining_requests": r.headers["x-ratelimit-remaining-requests"], "reset": r.headers.get("x-ratelimit-reset-requests"), "at": time.time()}))
                if r.status_code == 429:
                    pause = float(r.headers.get("retry-after", 15)); status = "429"
                    last = LLMUnavailable("Groq rate limit: " + r.json().get("error", {}).get("message", "")[:300])
                    if pause > 100: self._count(0, 0, status, purpose, wait); raise last
                    time.sleep(pause + 0.5); wait += pause; limited += 1; attempt -= limited < 8
                elif r.status_code in (401, 403):
                    self._count(0, 0, "auth", purpose, wait); raise LLMUnavailable(f"Groq rejected the API key (HTTP {r.status_code}).")
                elif r.status_code == 400 and (r.json().get("error") or {}).get("failed_generation"):
                    content = r.json()["error"]["failed_generation"]; i, o = len(system + user) // 4, len(content) // 4; note = "tokens estimated: Groq reports none for a rejected generation"
                    last = LLMUnavailable("Groq rejected the generation: " + content[:200]); g = parse_json(content)
                    out = {"calls": [{"tool": g["name"], "args": g.get("arguments") or {}}]} if set(g) == {"name", "arguments"} else g; status = "ok"; note += "; bracket structure repaired locally"
                elif r.status_code >= 400:
                    last = LLMUnavailable(f"HTTP {r.status_code}: {r.text[:300]}")
                else:
                    d = r.json(); u = d["usage"]; i, o = u["prompt_tokens"], u["completion_tokens"]
                    msg = d["choices"][0]["message"]; content = msg.get("content")
                    if msg.get("tool_calls"): out = {"calls": [{"tool": c["function"]["name"], "args": json.loads((c["function"]["arguments"] or "{}").translate(TYPOGRAPHY))} for c in msg["tool_calls"]]}
                    else: out = parse_json(content)
                    status = "ok"
            except LLMUnavailable:
                raise
            except (httpx.HTTPError, ValueError, KeyError) as e:
                last = LLMUnavailable(f"{type(e).__name__}: {e}")
            if status == "ok": out = unwrap(out)
            self._count(i, o, status, purpose, wait)
            if self.on_call:
                self.on_call(purpose=purpose, model=self.cfg["id"], attempt=attempt + 1, status=status, note=note, raw=content if note or status == "error" else None, input_tokens=i, output_tokens=o,
                             waited_seconds=round(wait, 2), seconds=round(time.time() - t0, 2), prompt=messages, output=out if status == "ok" else str(last))
            if status == "ok":
                return out
        raise last
