import { type ReactNode, useEffect, useRef } from "react";
import type { Closed, Position } from "../api";
import { money, price, reason, shortDay, signedMoney, signedPct, tone } from "../format";
import { Row } from "./bits";
import { Close } from "./icons";

export type Detail = { kind: "closed"; t: Closed } | { kind: "open"; p: Position };

/** The bars to open the chart on so that this trade is in view: 5-minute bars reach back 5 sessions, 15-minute ones 10. */
const frame = (day: string, newest: string) => { const d = (Date.parse(newest) - Date.parse(day)) / 864e5; return d <= 4 ? "5m" : d <= 11 ? "15m" : "1D"; };

export function TradeSheet({ detail, newest, small, onClose }: { detail: Detail | null; newest: string; small: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current!; if (detail && !d.open) d.showModal(); if (!detail && d.open) d.close(); }, [detail]);
  let body: ReactNode = null;
  if (detail) {
    const x = detail.kind === "closed" ? detail.t : detail.p, pnl = x.pnl, pct = x.pnl_pct, id = x.id + (detail.kind === "closed" ? "-out" : "-in");
    body = (
      <>
        <div className="flex items-start justify-between gap-4">
          <div><h2 className="text-lg font-bold">{x.symbol} {x.side === "long" ? "bought" : "shorted"}, {x.shares} shares</h2><p className="text-sm text-soft">{shortDay(x.day)}{detail.kind === "closed" ? "" : ", still open"}</p></div>
          <button onClick={onClose} aria-label="Close" className="-mr-2 -mt-2 grid size-12 shrink-0 place-items-center rounded-full text-soft hover:bg-lift hover:text-ink"><Close /></button>
        </div>
        <p className={`num mt-3 font-display text-3xl font-bold ${tone(pnl)}`}>{pnl === null ? "No price yet" : signedMoney(pnl)}{pct !== null && <span className="ml-2 text-base font-semibold">{signedPct(pct)}{detail.kind === "closed" ? " of the account" : ""}</span>}</p>
        <h3 className="mt-5 text-sm font-bold">Why it opened</h3><p className="mt-1 text-sm leading-relaxed text-soft">{reason(detail.kind === "closed" ? detail.t.why_in : detail.p.why)}.</p>
        {detail.kind === "closed" && <><h3 className="mt-4 text-sm font-bold">Why it closed</h3><p className="mt-1 text-sm leading-relaxed text-soft">{reason(detail.t.why_out)}.</p></>}
        <dl className="mt-4 divide-y divide-line border-t border-line">
          <Row label={`In, ${detail.kind === "closed" ? detail.t.entry_time : detail.p.time} ET`}>{price(x.entry)}</Row>
          {detail.kind === "closed" ? <><Row label={`Out, ${detail.t.exit_time} ET`}>{price(detail.t.exit)}</Row><Row label="Stop">{price(x.stop)}</Row><Row label="Fees and slippage">{money(detail.t.costs)}</Row></>
            : <><Row label="Price now">{detail.p.price === null ? "Not known" : price(detail.p.price)}</Row><Row label="Stop">{price(x.stop)}</Row><Row label="Loss if stopped">{money(detail.p.risk)}</Row></>}
        </dl>
        <a href={`#stock-${x.symbol}-${small ? "1m" : frame(x.day, newest)}-${encodeURIComponent(id)}`} onClick={onClose} className="mt-5 grid min-h-13 place-items-center rounded-2xl bg-foam font-display font-bold text-navy transition-colors hover:bg-ink">See it on the chart</a>
      </>
    );
  }
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} className="sheet mx-auto mb-0 mt-auto w-full max-w-lg overflow-y-auto rounded-t-3xl border border-line bg-navy p-0 text-ink sm:mb-auto sm:rounded-3xl">
      <div className="p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">{body}</div>
    </dialog>
  );
}
