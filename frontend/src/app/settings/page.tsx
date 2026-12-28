"use client";
import { Any, useActor, useApi } from "@/lib/api";
import { Badge, Card, Load, Page, Table } from "@/components/ui";

export default function SettingsPage() {
  const q = useApi("/api/settings"); const { actors } = useActor();
  return <Page title="Settings" sub="What this installation can use. Keys stay in the .env file and are never shown here."><Load q={q}>{(d) => <><Card><div className="flex items-center gap-2"><h2 className="text-lg font-semibold">Language model</h2><Badge tone={d.llm_configured ? "good" : "bad"}>{d.llm_configured ? "Key configured" : "No key"}</Badge></div><div className="mt-3"><Table head={["Name", "Model", "USD per 1M in / out", "Requests, last 24h", "Tokens, last 24h"]} rows={Object.entries(d.models).map(([k, m]: Any) => { const u = d.quota[m.id]; return [k, m.id, `${m.usd_in_per_m} / ${m.usd_out_per_m}`, `${u.requests_24h} of ${u.request_limit}`, `${u.tokens_24h.toLocaleString()} of ${u.token_limit.toLocaleString()}`]; })} /></div></Card>
    <Card><h2 className="mb-2 text-lg font-semibold">People and access</h2><Table head={["Person", "Role", "Matter", "Can read", "Approve", "Execute"]} rows={actors.map((a) => [a.name, a.role, a.matter, a.visibility.map((v) => v.replaceAll("_", " ")).join(", "), a.can_approve ? "Yes" : "No", a.can_execute ? "Yes" : "No"])} /></Card>
    <Card><h2 className="mb-2 text-lg font-semibold">Specialists</h2><Table head={["Agent", "What it does"]} rows={Object.entries(d.specialists).map(([k, v]: Any) => [k.replaceAll("_", " "), v])} /></Card>
    <Card><h2 className="mb-2 text-lg font-semibold">Prompt versions</h2><Table head={["Prompt", "Version", "Added rule", "Author", ""]} rows={Object.entries(d.prompts.versions).flatMap(([p, vs]: Any) => Object.entries(vs).map(([v, x]: Any) => [p, v, <span key="a" className="block max-w-xl">{x.append}</span>, x.author, d.prompts.active[p] === v ? <Badge key="b" tone="good">active</Badge> : ""]))} /></Card></>}</Load></Page>;
}
