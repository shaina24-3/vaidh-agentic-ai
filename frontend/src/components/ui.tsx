"use client";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx, type ClassValue } from "clsx";
import { motion } from "framer-motion";
import { AlertCircle, Inbox, Loader2 } from "lucide-react";
import { twMerge } from "tailwind-merge";
import type { Any } from "@/lib/api";

export const cn = (...c: ClassValue[]) => twMerge(clsx(c));
const button = cva("inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none h-9 px-3.5 cursor-pointer whitespace-nowrap", {
  variants: { variant: { primary: "bg-wine text-white hover:bg-[#641831]", outline: "border border-line bg-card hover:bg-paper", ghost: "hover:bg-paper text-soft hover:text-ink", danger: "border border-line text-bad hover:bg-badbg" } }, defaultVariants: { variant: "primary" },
});
export function Button({ variant, className, busy, children, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof button> & { busy?: boolean }) {
  return <button className={cn(button({ variant }), className)} disabled={busy || p.disabled} {...p}>{busy && <Loader2 className="size-4 animate-spin" />}{children}</button>;
}
export const Card = ({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) => <div className={cn("rounded-lg border border-line bg-card p-5", className)} {...p} />;
export const field = "h-9 rounded-md border border-line bg-card px-3 text-sm w-full";
export const Label = ({ text, children }: { text: string; children: React.ReactNode }) => <label className="block text-sm"><span className="mb-1 block text-soft">{text}</span>{children}</label>;
const tones: Record<string, string> = { good: "bg-goodbg text-good", warn: "bg-warnbg text-warn", bad: "bg-badbg text-bad", wine: "bg-winesoft text-wine", plain: "bg-paper text-soft border border-line" };
export const Badge = ({ tone = "plain", children }: { tone?: keyof typeof tones | string; children: React.ReactNode }) => <span className={cn("inline-flex items-center rounded px-1.5 py-0.5 text-xs font-medium", tones[tone] ?? tones.plain)}>{children}</span>;
export const toneOf = (s?: string | null) => ({ completed: "good", ok: "good", passed: "good", allowed: "good", committed: "good", executed: "good", active: "good", current: "good", supported: "good", approved: "good", already_committed: "good", pending: "warn", running: "warn", uncertain: "warn", stale: "warn", incomplete: "warn", needs_review: "warn", interrupted: "warn", killed: "warn", failed: "bad", denied: "bad", blocked: "bad", rejected: "bad", unsupported: "bad" } as Record<string, string>)[s ?? ""] ?? "plain";
export const Status = ({ s }: { s?: string | null }) => <Badge tone={toneOf(s)}>{(s ?? "unknown").replaceAll("_", " ")}</Badge>;

export function Page({ title, sub, actions, children }: { title: string; sub?: string; actions?: React.ReactNode; children: React.ReactNode }) {
  return <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }} className="mx-auto max-w-6xl space-y-6">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-[1.9rem] leading-tight font-semibold">{title}</h1>{sub && <p className="mt-1 max-w-2xl text-soft">{sub}</p>}</div><div className="flex flex-wrap gap-2">{actions}</div></header>{children}</motion.div>;
}
export const Err = ({ msg }: { msg: string }) => <div role="alert" className="flex gap-2 rounded-lg border border-line bg-badbg p-4 text-sm text-bad"><AlertCircle className="size-4 shrink-0 mt-0.5" />{msg}</div>;
export const Empty = ({ children }: { children: React.ReactNode }) => <div className="flex flex-col items-center gap-2 py-8 text-center text-sm text-soft"><Inbox className="size-5" />{children}</div>;
export const Skeleton = ({ rows = 3 }: { rows?: number }) => <div className="space-y-3" aria-label="Loading">{Array.from({ length: rows }, (_, i) => <div key={i} className="h-14 animate-pulse rounded-lg bg-line/60" />)}</div>;
export function Load({ q, children }: { q: { data?: Any; error?: string; loading: boolean }; children: (d: Any) => React.ReactNode }) {
  if (q.error) return <Err msg={q.error} />; if (q.loading || q.data === undefined) return <Skeleton />; return <>{children(q.data)}</>;
}
export const when = (t?: string | null) => (t ? new Date(t).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }) : "—");
export const show = (v: Any): string => (v == null ? "—" : typeof v === "string" ? v : JSON.stringify(v, null, 1));
export function Table({ head, rows }: { head: string[]; rows: React.ReactNode[][] }) {
  return <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b border-line text-left text-soft">{head.map((h) => <th key={h} className="py-2 pr-4 font-medium whitespace-nowrap">{h}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i} className="border-b border-line/70 last:border-0 align-top">{r.map((c, j) => <td key={j} className="py-2.5 pr-4 tabular-nums">{c}</td>)}</tr>)}</tbody></table></div>;
}
