"use client";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Any, useApi } from "@/lib/api";
import { Trace } from "@/components/trace";
import { Button, Card, cn, Empty, Load, Page, Status, when } from "@/components/ui";

export default function ActivityPage() {
  const q = useApi<Any[]>("/api/runs"); const first = useSearchParams().get("run"); const [picked, setPicked] = useState<string | null>(first); const id = q.data?.find((r) => r.id === picked)?.id ?? q.data?.[0]?.id ?? null; const one = useApi(id ? `/api/runs/${id}` : null);
  return <Page title="Agent activity" sub="Every plan, tool call, check and state change, in the order it happened." actions={<Button variant="outline" onClick={() => { q.reload(); one.reload(); }}>Refresh</Button>}><Load q={q}>{(runs) => runs.length ? <div className="grid items-start gap-6 lg:grid-cols-3"><Card className="p-2"><ul className="max-h-[70vh] overflow-y-auto">{runs.map((r: Any) => <li key={r.id}><button onClick={() => setPicked(r.id)} className={cn("w-full cursor-pointer rounded-md p-3 text-left text-sm hover:bg-paper", r.id === id && "bg-winesoft")}><div className="line-clamp-2">{r.request}</div><div className="mt-1.5 flex items-center gap-2 text-xs text-soft"><Status s={r.status} />{r.actor}, {when(r.created_at)}</div></button></li>)}</ul></Card>
    <Card className="lg:col-span-2"><Load q={one}>{(r) => <><p className="mb-1 font-medium">{r.request}</p>{r.usage && <p className="mb-3 text-sm text-soft">{r.usage.model_calls} model calls, {r.usage.input_tokens} input and {r.usage.output_tokens} output tokens, about ${r.usage.cost_usd_estimate} at list price, {r.usage.rate_limit_wait_seconds}s waiting on rate limits</p>}<Trace items={r.trace} /></>}</Load></Card></div> : <Card><Empty>No runs yet. Start one in the Command center or advance the story in Workflow.</Empty></Card>}</Load></Page>;
}
