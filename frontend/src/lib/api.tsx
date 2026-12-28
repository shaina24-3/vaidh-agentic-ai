"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

export const API = process.env.NEXT_PUBLIC_API ?? "http://127.0.0.1:8000";
/* eslint-disable @typescript-eslint/no-explicit-any */
export type Any = any;
export type Actor = { id: string; name: string; role: string; matter: string; visibility: string[]; can_approve: boolean; can_execute: boolean; external: boolean };
export const ActorCtx = createContext<{ actor: Actor | null; actors: Actor[]; setActor: (id: string) => void }>({ actor: null, actors: [], setActor: () => {} });
export const useActor = () => useContext(ActorCtx);

export async function call<T = Any>(path: string, actor: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(API + path, { ...init, headers: { "X-Actor": actor, "Content-Type": "application/json", ...init?.headers } }); }
  catch { throw new Error("The VAIDH API isn't reachable. Start it with run.ps1, then try again."); }
  if (!r.ok) { const d = await r.json().catch(() => ({})); throw new Error(typeof d.detail === "string" ? d.detail : `Request failed (${r.status})`); }
  return r.json();
}

export function useApi<T = Any>(path: string | null) {
  const { actor } = useActor(); const id = actor?.id;
  const [s, set] = useState<{ key: string; data?: T; error?: string }>({ key: "" });
  const [n, setN] = useState(0); const key = `${id}|${path}`;
  useEffect(() => {
    if (!id || !path) return; let live = true;
    call<T>(path, id).then((data) => live && set({ key, data }), (e) => live && set({ key, error: e.message }));
    return () => { live = false; };
  }, [id, path, key, n]);
  const mine = s.key === key; // never show one person's data to the next actor
  return { data: mine ? s.data : undefined, error: mine ? s.error : undefined, loading: !!path && !mine, reload: useCallback(() => setN((x) => x + 1), []) };
}
