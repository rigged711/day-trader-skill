import { type ReactNode, useEffect, useRef, useState } from "react";
import type { BotState, Failure, StatusCode } from "../api";
import { Alert } from "./icons";

export const PaperBadge = () => <span className="rounded-md border border-warn/60 px-2 py-0.5 text-xs font-bold tracking-wide text-warn">PAPER</span>;

const DOT: Record<StatusCode, string> = { running: "bg-gain", waiting: "bg-foam", paused: "bg-warn", halted: "bg-loss", done: "bg-faint", off: "bg-faint" };
export const StatusDot = ({ code, live }: { code: StatusCode; live?: boolean }) => (
  <span className={`inline-block size-2.5 shrink-0 rounded-full ${DOT[code]} ${live && code === "running" ? "animate-[breathe_2.4s_ease-in-out_infinite]" : ""}`} />
);

export function Notice({ kind, children, action }: { kind: "warn" | "bad" | "info"; children: ReactNode; action?: ReactNode }) {
  const look = { warn: "border-warn/45 bg-warn/10 text-warn", bad: "border-loss/50 bg-loss/10 text-loss", info: "border-line bg-raise/70 text-soft" }[kind];
  return (
    <div role={kind === "info" ? undefined : "status"} className={`flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-sm leading-snug ${look}`}>
      <span className="shrink-0"><Alert /></span><span className="min-w-0 flex-1 text-ink">{children}</span>{action}
    </div>
  );
}

export const TextButton = ({ children, onClick }: { children: ReactNode; onClick: () => void }) => (
  <button onClick={onClick} className="-my-1 min-h-11 shrink-0 rounded-lg px-3 text-sm font-semibold text-foam transition-colors hover:bg-lift">{children}</button>
);

export const Bone = ({ className }: { className: string }) => <span className={`block animate-[breathe_1.600s_ease-in-out_infinite] rounded-lg bg-lift/70 ${className}`} />;

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="px-2 py-10 text-center"><p className="font-display text-base font-semibold">{title}</p><p className="mx-auto mt-1 max-w-[34ch] text-sm leading-relaxed text-soft">{children}</p></div>;
}

export function Failed({ error, retry }: { error: Failure; retry: () => void }) {
  return (
    <div className="grid h-full place-items-center px-6 text-center">
      <div><p className="font-display text-base font-semibold">{error.offline ? "No connection" : "Couldn't load this"}</p><p className="mx-auto mt-1 max-w-[36ch] text-sm leading-relaxed text-soft">{error.message}</p><div className="mt-2"><TextButton onClick={retry}>Try again</TextButton></div></div>
    </div>
  );
}

export function Segments<T extends string>({ items, value, onChange, label }: { items: readonly T[]; value: T; onChange: (v: T) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="grid auto-cols-fr grid-flow-col rounded-xl bg-raise/80 p-1">
      {items.map((x) => (
        <button key={x} aria-pressed={x === value} onClick={() => onChange(x)} className={`num min-h-11 rounded-lg text-sm font-semibold transition-colors ${x === value ? "bg-lift text-ink" : "text-soft hover:text-ink"}`}>{x}</button>
      ))}
    </div>
  );
}

/** A label and its value on one line, with the numbers lined up on the right. */
export const Row = ({ label, children, className = "" }: { label: ReactNode; children: ReactNode; className?: string }) => (
  <div className="flex items-baseline justify-between gap-4 py-2"><dt className="text-sm text-soft">{label}</dt><dd className={`num text-right text-[15px] font-medium ${className}`}>{children}</dd></div>
);

const HOLD_MS = 1500;
/** Fires only after being held down for a second and a half, by finger, mouse, space or enter. Letting go early does nothing. */
export function HoldButton({ label, holding, tone, disabled, onDone }: { label: string; holding: string; tone: "loss" | "foam"; disabled?: boolean; onDone: () => void }) {
  const [on, setOn] = useState(false);
  const [hint, setHint] = useState(false);
  const timer = useRef(0);
  const begin = () => {
    if (disabled || timer.current) return;
    setOn(true);
    setHint(false);
    timer.current = window.setTimeout(() => { timer.current = 0; setOn(false); onDone(); }, HOLD_MS);
  };
  const cancel = () => {
    if (!timer.current) return;
    window.clearTimeout(timer.current);
    timer.current = 0;
    setOn(false);
    setHint(true);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const c = tone === "loss" ? { edge: "border-loss/70 text-loss", fill: "bg-loss/35" } : { edge: "border-foam/60 text-foam", fill: "bg-foam/25" };
  return (
    <div>
      <button
        disabled={disabled} aria-describedby="hold-hint" onContextMenu={(e) => e.preventDefault()}
        onPointerDown={(e) => { if (e.button === 0) begin(); }} onPointerUp={cancel} onPointerLeave={cancel} onPointerCancel={cancel} onBlur={cancel}
        onKeyDown={(e) => { if ((e.key === " " || e.key === "Enter") && !e.repeat) { e.preventDefault(); begin(); } }} onKeyUp={(e) => { if (e.key === " " || e.key === "Enter") cancel(); }}
        className={`relative min-h-15 w-full select-none overflow-hidden rounded-2xl border-2 px-4 font-display text-base font-bold disabled:opacity-45 ${c.edge}`}
      >
        <span className={`hold-fill absolute inset-0 origin-left ${c.fill}`} style={{ ["--hold" as string]: `${HOLD_MS}ms`, transform: on ? "scaleX(1)" : "scaleX(0)", transition: `transform ${on ? HOLD_MS : 180}ms linear` }} />
        <span className="relative text-ink">{on ? holding : label}</span>
      </button>
      <p id="hold-hint" aria-live="polite" className="mt-2 min-h-5 text-center text-xs text-soft">{hint ? "Let go too soon. Nothing changed." : "Press and hold for a second and a half."}</p>
    </div>
  );
}

export const sourceLabel = (s: BotState) => (s.source === "demo" ? "DEMO DATA" : s.source === "replay" ? "PRACTICE RUN" : null);
