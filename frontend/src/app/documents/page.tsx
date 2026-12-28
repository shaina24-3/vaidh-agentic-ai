"use client";
import { useState } from "react";
import { Any, useApi } from "@/lib/api";
import { Badge, Card, cn, Empty, Load, Page, when } from "@/components/ui";

export default function Documents() {
  const q = useApi<Any[]>("/api/documents"); const [p, setP] = useState<string | null>(null); const d = q.data?.find((x) => `${x.doc_id}:${x.version}` === p) ?? q.data?.[0]; const one = useApi(d ? `/api/documents/${d.doc_id}?version=${d.version}` : null);
  const names = [...new Set((q.data ?? []).map((x) => x.doc_id))];
  return <Page title="Documents" sub="Client records with every version kept, so older citations still open."><Load q={q}>{(ds) => ds.length ? <div className="grid items-start gap-6 lg:grid-cols-3"><Card className="p-2">{names.map((n) => <div key={n as string} className="p-2"><div className="px-1 text-sm font-medium">{(n as string).replace(/^matter-/, "Matter ").replaceAll("-", " ")}</div>{ds.filter((x: Any) => x.doc_id === n).map((x: Any) => <button key={x.version} onClick={() => setP(`${x.doc_id}:${x.version}`)} className={cn("mt-1 flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-paper", d === x && "bg-winesoft")}><Badge>{x.version}</Badge><span className="text-soft">{x.kind.replaceAll("_", " ")}</span>{ds.some((y: Any) => y.doc_id === n && y.supersedes === x.version) && <Badge tone="warn">superseded</Badge>}</button>)}</div>)}</Card>
    <Card className="lg:col-span-2"><Load q={one}>{(x) => <><div className="mb-3 flex flex-wrap gap-2 text-sm text-soft"><Badge tone="wine">{x.id} {x.version}</Badge>delivered {when(d?.delivered_at)}<span className="font-mono text-xs">sha256 {x.sha256.slice(0, 12)}</span></div><div className="max-w-[72ch] leading-relaxed whitespace-pre-wrap">{x.text}</div></>}</Load></Card></div> : <Card><Empty>No records in your scope.</Empty></Card>}</Load></Page>;
}
