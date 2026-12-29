import { useCallback, useEffect, useRef, useState } from "react";

export type Side = "long" | "short";
export type StatusCode = "running" | "paused" | "halted" | "waiting" | "done" | "off";
export type Source = "bot" | "replay" | "demo";

export interface Position { id: string; symbol: string; side: Side; shares: number; entry: number; stop: number; price: number | null; value: number; pnl: number | null; pnl_pct: number | null; risk: number; why: string; day: string; time: string }
export interface Order { id: string; symbol: string; kind: "Stop" | "Market"; side: "buy" | "sell"; shares: number; price: number; state: "working" | "filled"; day: string; time: string; note: string }
export interface Closed { id: string; day: string; symbol: string; side: Side; shares: number; entry: number; exit: number; stop: number; entry_time: string; exit_time: string; why_in: string; why_out: string; pnl: number; pnl_pct: number; costs: number; mode: string }
export interface LogLine { day: string; time: string; what: string; msg: string; mode: string }
export interface Waiting { symbol: string; low: number; high: number; price: number; vwap: number; sides: "long" | "both"; every: number; next: string | null; day: string; time: string; holding: Side | null }

export interface BotState {
  kind?: "small"; source: Source; now: number; book: string; books: { name: string; symbol: string; label?: string }[]; symbols: string[];
  rule: { symbol: string; sides: "long" | "short" | "both"; every: number; text?: string };
  started: string | null; day: string | null; data_time: string | null; data_day: string | null; beat: number | null;
  status: { code: StatusCode; label: string; reason: string; stale: string | null; paused: boolean; killed: boolean; alive: boolean };
  account: { value: number; start: number; day_open: number; change: number; change_pct: number; cash: number; buying_power: number; exposure: number; exposure_pct: number };
  pnl: { open: number | null; realized_today: number; realized_all: number; fees_today: number; fees_all: number };
  stats: { trades: number; sessions: number; win: number | null; pf: number | null; no_losses: boolean; maxdd: number | null; avg_win: number | null; avg_loss: number | null };
  limit: { lost: number; limit: number; used: number; pct: number };
  positions: Position[]; orders: Order[]; closed: Closed[]; history: LogLine[]; waiting: Waiting | null;
  controls: { allowed: boolean; port: number };
}
export interface Point { time: number; value: number }
export type Range = "1D" | "1W" | "1M" | "All";
export interface Equity { range: Range; base: number; points: Point[]; change: number; change_pct: number; sessions: number }
export type Tf = "1m" | "5m" | "15m" | "1D";
export interface Bar { time: number; open: number; high: number; low: number; close: number; volume: number }
export interface Mark { id: string; time: number; side: "buy" | "sell"; opens: boolean; price: number; shares: number; day: string; clock: string; why: string; pnl: number | null }
export interface Chart { symbol: string; tf: Tf; day?: string; bars: Bar[]; vwap: Point[]; averages: { label: string; points: Point[] }[]; marks: Mark[]; feed: string }
export interface Quote { symbol: string; price: number; prev_close: number | null; change: number | null; change_pct: number | null; bid: number | null; ask: number | null; quote_age: number | null; high: number; low: number; volume: number; day: string; time: string; live: boolean; stale: string | null; partial: boolean }

export interface Failure { offline: boolean; message: string }
export interface Polled<T> { data: T | null; error: Failure | null; at: number | null; reload: () => void }

/** Fetches again every `every` ms. After a failure the last good answer stays, so a screen never goes blank on one bad request. */
export function usePoll<T>(url: string | null, every: number): Polled<T> {
  const [res, setRes] = useState<{ url: string | null; data: T | null; error: Failure | null; at: number | null }>({ url: null, data: null, error: null, at: null });
  const [turn, setTurn] = useState(0);
  const wait = useRef(every);
  wait.current = every;
  useEffect(() => {
    if (!url) return;
    let live = true;
    let timer = 0;
    let ctl = new AbortController();
    const go = async () => {
      window.clearTimeout(timer);
      ctl = new AbortController();
      const limit = window.setTimeout(() => ctl.abort(), 20000);
      let next: (old: typeof res) => typeof res;
      try {
        const r = await fetch(url, { signal: ctl.signal });
        const body = await r.json();
        const at = Date.now();
        next = r.ok ? () => ({ url, data: body as T, error: null, at }) : (o) => ({ url, data: o.url === url ? o.data : null, error: { offline: false, message: String(body.error ?? r.status) }, at: o.at });
      } catch {
        next = (o) => ({ url, data: o.url === url ? o.data : null, error: { offline: true, message: "The dashboard server isn't answering." }, at: o.at });
      }
      window.clearTimeout(limit);
      if (!live) return;
      setRes(next);
      if (!document.hidden) timer = window.setTimeout(go, wait.current);
    };
    const wake = () => { if (!document.hidden) void go(); };
    void go();
    document.addEventListener("visibilitychange", wake);
    return () => { live = false; ctl.abort(); window.clearTimeout(timer); document.removeEventListener("visibilitychange", wake); };
  }, [url, turn]);
  const reload = useCallback(() => setTurn((n) => n + 1), []);
  const mine = res.url === url;
  return { data: mine ? res.data : null, error: mine ? res.error : null, at: mine ? res.at : null, reload };
}

export type Action = "pause" | "resume" | "kill" | "unkill";

/** The only calls that change anything. They go to a separate server that listens on this computer only. */
export async function control(state: BotState, action: Action): Promise<string | null> {
  try {
    const r = await fetch(`http://127.0.0.1:${state.controls.port}/${action}`, {
      method: "POST", headers: { "Content-Type": "application/json", "X-Breakwater": "1" }, body: JSON.stringify({ source: state.source === "demo" ? "demo" : "bot" }),
    });
    return r.ok ? null : String((await r.json()).error);
  } catch {
    return "The control server didn't answer, so nothing changed. In a terminal, use: python3 " + (state.kind === "small" ? "paper_small.py " : "paper.py ") + (action === "unkill" ? "resume" : action);
  }
}
