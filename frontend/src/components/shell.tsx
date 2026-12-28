"use client";
import { Activity, BookOpen, Brain, ClipboardCheck, FileText, FlaskConical, Gauge, Menu, ScrollText, Settings, Sparkles, Briefcase, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Actor, ActorCtx, call } from "@/lib/api";
import { cn, Err, Skeleton } from "./ui";

const NAV = [["/", "Overview", Gauge], ["/matters", "Matters", Briefcase], ["/command", "Command center", Sparkles], ["/activity", "Agent activity", Activity], ["/documents", "Documents", FileText], ["/research", "Legal research", BookOpen], ["/memory", "Matter memory", Brain], ["/workflow", "Workflow", ClipboardCheck], ["/experiments", "Experiments", FlaskConical], ["/audit", "Audit log", ScrollText], ["/settings", "Settings", Settings]] as const;

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname(); const [open, setOpen] = useState(false); const [actors, setActors] = useState<Actor[]>([]); const [id, setId] = useState("nisha"); const [err, setErr] = useState("");
  useEffect(() => { call<Actor[]>("/api/actors", "nisha").then(setActors, (e) => setErr(e.message)); }, []);
  const actor = actors.find((a) => a.id === id) ?? null; const ctx = useMemo(() => ({ actor, actors, setActor: setId }), [actor, actors]);
  return <ActorCtx.Provider value={ctx}><div className="min-h-dvh lg:pl-60">
    <aside className={cn("fixed inset-y-0 left-0 z-30 flex w-60 flex-col overflow-y-auto bg-navy text-slate-300 transition-transform lg:translate-x-0", open ? "translate-x-0" : "-translate-x-full")}>
      <div className="flex items-center justify-between px-5 pt-6 pb-5"><div><div className="font-serif text-xl font-semibold tracking-wide text-white">VAIDH</div><div className="text-xs text-slate-400">Mehta &amp; Rao Legal</div></div><button className="lg:hidden" aria-label="Close menu" onClick={() => setOpen(false)}><X className="size-5" /></button></div>
      <nav className="flex-1 space-y-0.5 px-3">{NAV.map(([href, label, Icon]) => <Link key={href} href={href} onClick={() => setOpen(false)} aria-current={path === href ? "page" : undefined} className={cn("flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors hover:bg-navy2 hover:text-white", path === href && "bg-wine text-white hover:bg-wine")}><Icon className="size-4" />{label}</Link>)}</nav>
      <label className="m-3 block rounded-md bg-navy2 p-3 text-xs text-slate-400">Working as<select value={id} onChange={(e) => setId(e.target.value)} className="mt-1 w-full rounded bg-navy px-2 py-1.5 text-sm text-white">{actors.map((a) => <option key={a.id} value={a.id}>{a.name} · Matter {a.matter}</option>)}</select>{actor && <span className="mt-1.5 block">{actor.role}</span>}</label>
    </aside>
    {open && <button aria-label="Close menu" className="fixed inset-0 z-20 bg-navy/40 lg:hidden" onClick={() => setOpen(false)} />}
    <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-paper px-4 py-3 lg:hidden"><button aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="size-5" /></button><span className="font-serif font-semibold">VAIDH</span></div>
    <main className="px-4 py-6 sm:px-8 sm:py-9">{err ? <Err msg={err} /> : actor ? children : <Skeleton />}</main>
  </div></ActorCtx.Provider>;
}
