"use client";
import { useState } from "react";
import { Any, useApi } from "@/lib/api";
import { Button, Card, Empty, field, Label, Load, Page, Status, Table, when } from "@/components/ui";

export default function Audit() {
  const q = useApi<Any[]>("/api/audit"); const [f, setF] = useState("all");
  return <Page title="Audit log" sub="Reads, writes, approvals and refusals for people on your matter." actions={<Button variant="outline" onClick={q.reload}>Refresh</Button>}><Load q={q}>{(rows) => { const r = rows.filter((x: Any) => f === "all" || x.decision === f); return <Card><div className="mb-3 w-48"><Label text="Decision"><select className={field} value={f} onChange={(e) => setF(e.target.value)}>{["all", ...new Set(rows.map((x: Any) => x.decision) as string[])].map((x) => <option key={x} value={x}>{x.replaceAll("_", " ")}</option>)}</select></Label></div>{r.length ? <Table head={["When", "Who", "Action", "Target", "Decision", "Reason"]} rows={r.map((x: Any) => [when(x.at), x.actor, x.action.replaceAll("_", " "), <span key="t" className="font-mono text-xs">{x.target}</span>, <Status key="d" s={x.decision} />, x.reason])} /> : <Empty>No matching entries.</Empty>}</Card>; }}</Load></Page>;
}
