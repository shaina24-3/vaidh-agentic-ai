"use client";
import { useEffect, useRef, useState } from "react";
import { Any, API, call, useActor, useApi } from "@/lib/api";
import { Brief, Trace } from "@/components/trace";
import { Button, Card, Empty, Err, field, Label, Page, Status } from "@/components/ui";
const TRY = ["What does each side say about payment, and what is still unproved?", "Does a no-dues certificate always end a further payment claim? Test the other side too.", "What should we ask the client for before the next review?"];

export default function Command() {
  const { actor } = useActor(); const cfg = useApi("/api/settings");
  const [text, setText] = useState(TRY[0]); const [o, setO] = useState({ approach: "adaptive", profile: "plain", model: "gpt-oss-120b", max_calls: 6 });
  const [run, setRun] = useState<Any>(null); const [trace, setTrace] = useState<Any[]>([]); const [err, setErr] = useState(""); const es = useRef<EventSource | null>(null);
  useEffect(() => () => es.current?.close(), []);
  async function go() {
    setErr(""); setTrace([]); setRun({ status: "running" }); const who = actor!.id;
    try {
      const { run_id } = await call("/api/runs", who, { method: "POST", body: JSON.stringify({ text, ...o }) }); es.current?.close(); const s = (es.current = new EventSource(`${API}/api/runs/${run_id}/stream?actor_id=${who}`));
      s.onmessage = (e) => setTrace((t) => { const n = JSON.parse(e.data); return t.some((x) => x.seq === n.seq) ? t : [...t, n]; });
      s.addEventListener("done", async () => { s.close(); try { setRun(await call(`/api/runs/${run_id}`, who)); } catch (x) { setErr((x as Error).message); } });
    } catch (e) { setErr((e as Error).message); setRun(null); }
  }
  const sel = (k: keyof typeof o, label: string, opts: string[]) => <Label text={label}><select className={field} value={o[k]} onChange={(e) => setO({ ...o, [k]: e.target.value })}>{opts.map((x) => <option key={x}>{x}</option>)}</select></Label>; const busy = run?.status === "running"; const u = run?.usage;
  return <Page title="Command center" sub="Ask in plain language. VAIDH plans the work, picks its specialists and shows each step as it happens.">
    <Card className="space-y-4"><textarea aria-label="Request" value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={2000} className="w-full rounded-md border border-line p-3" />
      <div className="flex flex-wrap gap-2">{TRY.map((t) => <button key={t} onClick={() => setText(t)} className="cursor-pointer rounded-full border border-line px-3 py-1 text-left text-xs text-soft hover:text-ink">{t}</button>)}</div>
      <div className="grid items-end gap-3 sm:grid-cols-5">{sel("approach", "Orchestration", cfg.data?.approaches ?? ["adaptive"])}{sel("profile", "Retrieval profile", ["plain", "metadata"])}{sel("model", "Model", Object.keys(cfg.data?.models ?? { "gpt-oss-120b": 1 }))}<Label text="Model-call limit"><input type="number" min={2} max={20} className={field} value={o.max_calls} onChange={(e) => setO({ ...o, max_calls: +e.target.value })} /></Label><Button busy={busy} disabled={text.trim().length < 3} onClick={go}>{busy ? "Working" : "Run"}</Button></div>
      {cfg.data && !cfg.data.llm_configured && <Err msg="No Groq key is configured, so runs can't start. Add GROQ_API_KEY to .env and restart the API." />}</Card>
    {err && <Err msg={err} />}
    {run && <div className="grid items-start gap-6 lg:grid-cols-5"><Card className="lg:col-span-3" aria-live="polite"><div className="mb-4 flex items-center gap-3"><h2 className="text-lg font-semibold">Result</h2><Status s={run.status} />{u && <span className="text-sm text-soft">{u.model_calls} model calls, {u.tool_calls} tool calls, {u.input_tokens + u.output_tokens} tokens</span>}</div>{run.result?.error ? <Err msg={run.result.error} /> : run.result?.final ? <Brief d={run.result.final} /> : busy ? <p className="text-sm text-soft">The answer appears here when the draft is finished. Free-tier limits can add a short wait between calls.</p> : <Empty>The run ended without a final draft. The trace shows why.</Empty>}</Card><Card className="lg:col-span-2"><h2 className="mb-2 text-lg font-semibold">Live trace</h2>{trace.length ? <Trace items={trace} /> : <p className="text-sm text-soft">Waiting for the first step.</p>}</Card></div>}</Page>;
}
