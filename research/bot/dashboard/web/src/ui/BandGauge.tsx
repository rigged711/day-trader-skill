import type { Waiting } from "../api";
import { every, price, shortDay } from "../format";

/** Where the price is against the range the bot calls normal for this time of day. It only trades when a check finds the price outside. */
export function BandGauge({ w, live }: { w: Waiting; live: boolean }) {
  const span = w.high - w.low || 1;
  const lo = Math.min(w.low - span * 0.35, w.price - span * 0.12), hi = Math.max(w.high + span * 0.35, w.price + span * 0.12);
  const at = (v: number) => (100 * (v - lo)) / (hi - lo);
  const exit = w.holding === "short" ? Math.min(w.low, w.vwap) : Math.max(w.high, w.vwap);
  const where = w.price > w.high ? "above" : w.price < w.low ? "below" : "inside";
  const say = w.holding
    ? `In a trade. It closes if a check finds ${w.symbol} back ${w.holding === "short" ? "above" : "below"} ${price(exit)}.`
    : where === "above" ? `Above its normal range. The bot buys if it's still above ${price(w.high)} at a check.`
    : where === "below" ? (w.sides === "both" ? `Below its normal range. The bot shorts if it's still below ${price(w.low)} at a check.` : "Below its normal range. This account only buys, so it waits.")
    : `Inside its normal range, so the bot waits. It buys above ${price(w.high)}${w.sides === "both" ? ` and shorts below ${price(w.low)}` : ""}.`;
  return (
    <section aria-labelledby="gauge" className={live ? "" : "opacity-75"}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="gauge" className="text-base font-bold">What the bot is watching</h2>
        <span className="num text-xs text-soft">{live ? (w.next ? `Next check ${w.next} ET` : "No more checks today") : `Last seen ${shortDay(w.day)}, ${w.time} ET`}</span>
      </div>
      <p className="mt-1 text-sm leading-relaxed text-soft">{say}</p>
      <div className="relative mt-9 h-9" role="img" aria-label={`${w.symbol} at ${price(w.price)}. Normal range ${price(w.low)} to ${price(w.high)}.`}>
        <div className="absolute inset-x-0 top-1/2 h-2 -translate-y-1/2 rounded-full bg-raise" />
        <div className="absolute top-1/2 h-9 -translate-y-1/2 rounded-md border-x-2 border-foam/80 bg-linear-to-r from-lift via-raise to-lift" style={{ left: `${at(w.low)}%`, width: `${at(w.high) - at(w.low)}%`, transition: "left 600ms, width 600ms" }} />
        <div className="absolute top-1/2 h-9 -translate-y-1/2" style={{ left: `${at(w.price)}%`, transition: "left 600ms" }}>
          <span className="absolute top-0 h-9 w-[3px] -translate-x-1/2 rounded-full bg-ink" />
          <span className="num absolute -top-7 -translate-x-1/2 rounded-md bg-ink px-1.5 py-0.5 text-xs font-bold text-navy">{price(w.price)}</span>
        </div>
      </div>
      <div className="num relative mt-1.5 h-4 text-xs text-soft">
        <span className="absolute -translate-x-1/2" style={{ left: `${at(w.low)}%` }}>{price(w.low)}</span>
        <span className="absolute -translate-x-1/2" style={{ left: `${at(w.high)}%` }}>{price(w.high)}</span>
      </div>
      <p className="mt-2 text-xs text-faint">It checks every {every(w.every)}. The range widens as the day goes on.</p>
    </section>
  );
}
