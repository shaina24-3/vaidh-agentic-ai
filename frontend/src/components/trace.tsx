"use client";
import { ChevronRight } from "lucide-react";
import type { Any } from "@/lib/api";
import { Badge, show, Status, toneOf } from "./ui";

const line = (t: Any): string => ({
  plan: `Plan with ${t.tasks?.length ?? t.queries?.length ?? 0} steps`, wave: `${t.mode === "parallel" ? "Parallel" : "Sequential"} wave ${t.n}: ${t.tasks?.join(", ")}`, task_start: `${t.agent ?? t.capability} started ${t.id}${t.depends_on?.length ? ` after ${t.depends_on.join(", ")}` : ""}`, task_end: `${t.agent ?? "Task"} finished ${t.id}${t.seconds ? ` in ${t.seconds}s` : ""}`,
  model_call: `Model call: ${t.purpose} · ${t.input_tokens ?? 0} in, ${t.output_tokens ?? 0} out`, tool_start: `Tool ${t.tool}`, tool_end: `Tool ${t.tool} returned`, verification: t.checks ? `Checked ${t.checks.length} claims against their quotes` : `Verification ${t.status}`, replan: `Replanned: ${t.reason}`, stop: `Stopped: ${t.reason}`, defer: `Deferred ${t.id}: ${t.reason}`, change_review: "Reviewed incoming change", window: `Observation window: ${t.decision}`, proposal: `Proposal ${t.intent ?? t.proposal_id ?? ""}`, action: `Action ${t.action_id ?? ""}`, reconcile: `Reconciled ${t.action_id ?? ""}`, memory: `Memory ${t.op?.replaceAll("_", " ")}`, event: `Event: ${t.event?.replaceAll("_", " ")}`, worker_start: `Worker process ${t.pid ?? ""} started`, worker_error: `Error: ${t.error}`,
} as Record<string, string>)[t.type] ?? t.type.replaceAll("_", " ");

export function Trace({ items }: { items: Any[] }) {
  return <ol className="divide-y divide-line/70">{items.filter((t) => t.type !== "tool_start").map((t) => { const { seq, ts, type, ...rest } = t; return <li key={seq}><details className="group py-2 text-sm"><summary className="flex cursor-pointer list-none items-center gap-3"><ChevronRight className="size-3.5 shrink-0 text-soft transition-transform group-open:rotate-90" /><time className="w-16 shrink-0 font-mono text-xs text-soft">{new Date(ts).toLocaleTimeString("en-GB")}</time><span className="min-w-0 flex-1 truncate">{line(t)}</span>{t.status && toneOf(t.status) !== "good" ? <Status s={t.status} /> : type === "model_call" ? <Badge tone="wine">LLM</Badge> : null}</summary><pre className="mt-2 ml-7 max-h-80 overflow-auto rounded-md bg-paper p-3 text-xs whitespace-pre-wrap">{show(rest)}</pre></details></li>; })}</ol>;
}

export function Brief({ d }: { d: Any }) {
  if (!d) return null;
  return <article className="max-w-[72ch] space-y-4"><h3 className="text-xl font-semibold">{d.title}</h3>{d.sections?.map((s: Any, i: number) => <section key={i}><h4 className="mb-1 font-semibold">{s.heading}</h4><ul className="list-disc space-y-1.5 pl-5 text-[0.95rem]">{s.points?.map((p: Any, j: number) => <li key={j}>{typeof p === "string" ? p : p.text}{p.sources?.length > 0 && <span className="ml-1.5 text-xs text-soft">[{p.sources.map(show).join(", ")}]</span>}</li>)}</ul></section>)}
    {d.next_steps?.length > 0 && <section><h4 className="mb-1 font-semibold">Next steps</h4><ul className="space-y-1.5 text-[0.95rem]">{d.next_steps.map((n: Any, i: number) => <li key={i}>{show(n.task ?? n)} <span className="text-soft">{n.owner ?? "no owner"}{n.due ? `, due ${n.due}` : ""}</span> {n.status && <Badge>{n.status}</Badge>}</li>)}</ul></section>}
    {d.open_questions?.length > 0 && <section><h4 className="mb-1 font-semibold">Open questions</h4><ul className="list-disc pl-5 text-[0.95rem]">{d.open_questions.map((q: Any, i: number) => <li key={i}>{show(q)}</li>)}</ul></section>}</article>;
}
