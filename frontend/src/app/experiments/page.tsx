"use client";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Any, useApi } from "@/lib/api";
import { Card, Empty, field, Label, Load, Page, Status, Table } from "@/components/ui";
const NAMES: Record<string, string> = { common: "Common benchmark, 12 cases", common_first_pass: "First baseline run (unfair setup, not comparable)", repeats: "C10 and C12, three trials", t1: "Orchestration", t2: "Memory and context", t3: "Investigation", t4: "Workflow", t5: "Prompt versions", evaluators: "Evaluators", ablation: "Ablation", budget: "Reduced budget", lesson: "Lesson transfer" };
const HUES = ["#257de0", "#f47230", "#00b894"];

function Progress({ status }: { status: Any[] }) {
  const open = status.filter((s) => s.state !== "complete").length;
  return <Card><h2 className="mb-1 text-lg font-semibold">What has been measured</h2><p className="mb-3 text-sm text-soft">{open ? `${open} of ${status.length} parts are incomplete. Missing runs are left blank, never estimated.` : "Every planned run is finished."}</p><Table head={["Part", "State", "Runs", "Note"]} rows={status.map((s) => [s.name, <Status key="s" s={s.state} />, `${s.done}/${s.planned}`, s.note])} /></Card>;
}

function Body({ rows, status }: { rows: Any[]; status: Any[] }) {
  const exps = [...new Set(rows.map((r) => r.experiment))] as string[]; const [e0, setE] = useState(""); const [m0, setM] = useState(""); const e = exps.includes(e0) ? e0 : exps.find((x) => x !== "common_first_pass") ?? exps[0]; const inE = rows.filter((r) => r.experiment === e);
  const mets = [...new Set(inE.filter((r) => r.value !== "" && !isNaN(+r.value)).map((r) => r.metric))] as string[]; const m = mets.includes(m0) ? m0 : mets[0]; const sel = inE.filter((r) => r.metric === m && !isNaN(+r.value)); const aps = [...new Set(sel.map((r) => r.approach))] as string[]; const cases = [...new Set(sel.map((r) => r.case))] as string[]; const split = cases.length <= 3;
  const data = aps.map((a) => { const o: Any = { approach: a }; const mine = sel.filter((r) => r.approach === a); if (split) cases.forEach((c) => { const v = mine.filter((r) => r.case === c); if (v.length) o[c] = +(v.reduce((s, r) => s + +r.value, 0) / v.length).toFixed(3); }); else o.mean = +(mine.reduce((s, r) => s + +r.value, 0) / mine.length).toFixed(3); return o; });
  const keys = split ? cases : ["mean"]; const gaps = status.filter((s) => s.key === e && s.state !== "complete");
  return <><div className="grid gap-3 sm:grid-cols-2"><Label text="Experiment"><select className={field} value={e} onChange={(x) => setE(x.target.value)}>{exps.map((x) => <option key={x} value={x}>{NAMES[x] ?? x}</option>)}</select></Label><Label text="Metric"><select className={field} value={m} onChange={(x) => setM(x.target.value)}>{mets.map((x) => <option key={x} value={x}>{x.replaceAll("_", " ")}</option>)}</select></Label></div>
    <Card><h2 className="mb-1 text-lg font-semibold">{m?.replaceAll("_", " ")}</h2><p className="mb-3 text-sm text-soft">{split ? "By approach and case" : `Mean over ${cases.length} cases`}</p>{gaps.length > 0 && <p className="mb-3 text-sm font-medium">Incomplete: {gaps.map((s) => `${s.name} ${s.done}/${s.planned}`).join(", ")}.</p>}<div style={{ height: 90 + aps.length * (keys.length * 22 + 18) }}><ResponsiveContainer><BarChart data={data} layout="vertical" barGap={2} margin={{ right: 48 }}><CartesianGrid horizontal={false} stroke="#e2e5ea" /><XAxis type="number" tick={{ fontSize: 12, fill: "#5a6577" }} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="approach" width={170} tick={{ fontSize: 12, fill: "#16202e" }} axisLine={{ stroke: "#c9ced6" }} tickLine={false} /><Tooltip cursor={{ fill: "#f0f1f3" }} />{keys.length > 1 && <Legend wrapperStyle={{ fontSize: 13 }} formatter={(v) => <span className="text-ink">{v}</span>} />}{keys.map((k, i) => <Bar key={k} dataKey={k} fill={HUES[i]} radius={[0, 4, 4, 0]} barSize={18}><LabelList dataKey={k} position="right" fontSize={12} fill="#16202e" /></Bar>)}</BarChart></ResponsiveContainer></div></Card>
    <Card><h2 className="mb-2 text-lg font-semibold">Every measured row</h2><Table head={["Approach", "Case", "Version", "Trial", "Metric", "Value", "Count", "Calls", "Tokens", "Seconds", "Model", "Evidence"]} rows={inE.map((r) => [r.approach, r.case, r.version, r.trial, r.metric.replaceAll("_", " "), r.value, r.denominator ? `${r.numerator}/${r.denominator}` : "", r.model_calls, r.input_tokens ? +r.input_tokens + +r.output_tokens : "", r.seconds, r.model, <span key="t" className="font-mono text-xs">{r.trace}</span>])} /></Card></>;
}
export default function Experiments() {
  const q = useApi("/api/experiments");
  return <Page title="Experiments" sub="Measured results read from results.csv. Each row names the raw file it came from."><Load q={q}>{(d) => d.rows.length ? <><Progress status={d.status ?? []} /><Body rows={d.rows} status={d.status ?? []} /></> : <Card><Empty>No experiment has been scored yet. Run the commands in the README, then reload.</Empty></Card>}</Load></Page>;
}
