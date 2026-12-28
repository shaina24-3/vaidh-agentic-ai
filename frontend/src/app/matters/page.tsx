"use client";
import { Any, useApi } from "@/lib/api";
import { Brief } from "@/components/trace";
import { Badge, Card, Empty, Load, Page, Status, Table } from "@/components/ui";
const parse = (c: string) => { try { return JSON.parse(c); } catch { return c; } };

export default function Matters() {
  const q = useApi("/api/matters");
  return <Page title="Matters" sub="Only matters in your scope appear here. The other client's file is never listed."><Load q={q}>{(ms) => ms.map((m: Any) => <div key={m.id} className="space-y-6">
    <Card><Badge tone="wine">Matter {m.id}</Badge><h2 className="mt-2 text-2xl font-semibold">{m.title}</h2><p className="text-soft">{m.type}</p><ul className="mt-4 grid gap-3 text-sm sm:grid-cols-3">{m.people.map((p: Any) => <li key={p.name}><div className="font-medium">{p.name}</div><div className="text-soft">{p.role}</div></li>)}</ul></Card>
    <Card><h2 className="mb-2 text-lg font-semibold">Current facts, with sources</h2>{m.facts.length ? <Table head={["Fact", "Value", "Source"]} rows={m.facts.map((f: Any) => [f.key.replaceAll("_", " "), <span key="v" className="block max-w-xl">{f.value}</span>, f.source_id ? `${f.source_id} ${f.source_version}` : "seeded record"])} /> : <Empty>No facts saved yet. Advance the story in Workflow to build memory.</Empty>}</Card>
    {m.artifacts.map((a: Any) => { const c = parse(a.content); return <Card key={a.id}><div className="mb-3 flex flex-wrap items-center gap-2"><h2 className="text-lg font-semibold">{a.id}</h2><Badge>version {a.version}</Badge><Status s={a.status} /><Badge>{a.visibility.replaceAll("_", " ")}</Badge></div>{typeof c === "string" ? <p>{c}</p> : c.sections ? <Brief d={c} /> : <div className="max-w-[72ch] space-y-3 text-sm"><p>{c.position}</p><p className="text-soft">{c.competing}</p><ul className="space-y-1.5">{c.claims?.map((x: Any, i: number) => <li key={i}><Status s={x.status} /> {x.text}</li>)}</ul></div>}</Card>; })}</div>)}</Load></Page>;
}
