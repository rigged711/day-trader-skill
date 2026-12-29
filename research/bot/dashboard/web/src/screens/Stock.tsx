import { useEffect, useState } from "react";
import { type BotState, type Chart, type Quote, type Tf, usePoll } from "../api";
import { did, NAMES, money, price, reason, shortDay, signedMoney, signedPct, signedPrice, tone, volume } from "../format";
import { Bone, Empty, Failed, Notice, Segments } from "../ui/bits";
import { CandleChart, FAST, SLOW, VWAP } from "../ui/CandleChart";
import { Back, Down, Up } from "../ui/icons";

const TFS = ["1m", "5m", "15m", "1D"] as const;
const REACH_SMALL = "8:00 to 16:00 on ";
const REACH: Record<Tf, string> = { "1m": "2 sessions", "5m": "5 sessions", "15m": "10 sessions", "1D": "6 months" };

export function Stock({ s, sym, tf: asked, mark }: { s: BotState; sym: string; tf: string | null; mark: string | null }) {
  const [tf, setTf] = useState<Tf>(TFS.find((x) => x === asked) ?? "5m");
  const [picked, setPicked] = useState<string | null>(mark);
  useEffect(() => { if (asked) setTf(TFS.find((x) => x === asked) ?? "5m"); setPicked(mark); }, [asked, mark, sym]);
  const small = s.kind === "small", trade = small && mark ? `&trade=${encodeURIComponent(mark)}` : "";      // a small cap opens on the day of the trade that was tapped
  const known = small ? s.closed.some((t) => t.symbol === sym) : s.symbols.includes(sym);
  const q = usePoll<Quote>(known ? `/api/stock/${sym}?book=${encodeURIComponent(s.book)}${trade}` : null, small ? 60000 : 5000);
  const c = usePoll<Chart>(!known ? null : `/api/chart/${sym}?tf=${tf}&book=${encodeURIComponent(s.book)}${trade}`, s.source === "demo" ? 4000 : small ? 60000 : 20000);
  const d = q.data, marks = c.data ? [...c.data.marks].reverse() : [], held = s.positions.find((p) => p.symbol === sym);
  if (small && !s.closed.length) return <Empty title="No charts yet">After the first trade, the stock's chart shows up here with the buy and the sell marked.</Empty>;
  if (!known) return <Empty title={`${sym} isn't one of the bot's stocks`}>{small ? "It hasn't traded that one." : `It only trades ${s.symbols.join(" and ")}.`}</Empty>;
  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-x-10">
      <section aria-label="Quote" className="lg:col-start-1">
        <div className="flex items-center gap-1">
          <a href="#home" aria-label="Back to home" className="-ml-3 grid size-12 place-items-center rounded-full text-soft hover:bg-lift hover:text-ink"><Back /></a>
          <h1 className="text-xl font-bold">{sym}</h1><span className="ml-2 text-sm text-soft">{NAMES[sym] ?? ""}</span>
          {s.symbols.length > 1 && <span className="ml-auto flex gap-1">{s.symbols.filter((x) => x !== sym).map((x) => <a key={x} href={`#stock-${x}`} className="grid min-h-11 min-w-14 place-items-center rounded-xl bg-raise px-3 text-sm font-semibold text-soft hover:text-ink">{x}</a>)}</span>}
        </div>
        {d ? (
          <>
            <p className="num mt-1 font-display text-[40px] font-bold leading-[1.1] tracking-[-0.02em]">{price(d.price)}</p>
            <p className={`num mt-1 flex items-center gap-1.5 text-base font-semibold ${tone(d.change)}`}>
              {d.change !== null && Math.abs(d.change) >= 0.005 && (d.change > 0 ? <Up /> : <Down />)}{d.change === null ? "" : signedPrice(d.change)} {d.change_pct === null ? "" : `(${signedPct(d.change_pct)})`} <span className="font-normal text-soft">{d.live ? "today" : `${shortDay(d.day)} close`}</span>
            </p>
            {d.stale && <div className="mt-3"><Notice kind="warn">{d.stale}</Notice></div>}
          </>
        ) : q.error ? <div className="h-28"><Failed error={q.error} retry={q.reload} /></div> : <div className="mt-2 space-y-2"><Bone className="h-10 w-44" /><Bone className="h-5 w-32" /></div>}
        {d && (
          <dl className="num mt-4 grid grid-cols-3 gap-y-3 rounded-2xl bg-raise/60 px-1 py-3">
            {([[d.live ? "Bid" : "Last bid", d.bid === null ? "None" : price(d.bid)], [d.live ? "Ask" : "Last ask", d.ask === null ? "None" : price(d.ask)], [d.partial ? "Volume, IEX" : "Volume", volume(d.volume)], ["High", price(d.high)], ["Low", price(d.low)], ["Prior close", d.prev_close === null ? "None" : price(d.prev_close)]] as const).map(([k, v]) => (
              <div key={k} className="px-3"><dt className="text-xs text-soft">{k}</dt><dd className="mt-0.5 text-[15px] font-semibold">{v}</dd></div>
            ))}
          </dl>
        )}
      </section>

      <section aria-label="Chart" className="mt-5 lg:col-start-1">
        <Segments items={small ? TFS.slice(0, 3) : TFS} value={tf} onChange={(x) => { setTf(x); setPicked(null); }} label="Bar size" />
        <div className="mt-3 h-[400px] lg:h-[520px]">
          {c.data ? (c.data.bars.length ? <CandleChart data={c.data} picked={picked} onPick={setPicked} /> : <Empty title="No bars">There were no trades in the sessions shown.</Empty>) : c.error ? <Failed error={c.error} retry={c.reload} /> : <Bone className="h-full" />}
        </div>
        {c.data && (
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-soft">
            {tf !== "1D" && <Key color={VWAP} label="VWAP" />}{c.data.averages.map((a, i) => <Key key={a.label} color={i ? SLOW : FAST} dashed={i === 1} label={a.label} />)}<li>Hollow bars rose, filled bars fell. New York time.</li>
          </ul>
        )}
        {c.data && <p className="mt-1 text-xs text-faint">{c.data.feed} Charts drawn with TradingView Lightweight Charts.</p>}
        {c.data && c.error && <div className="mt-3"><Notice kind="warn">The chart isn't updating: {c.error.message}</Notice></div>}
      </section>

      <section aria-labelledby="trades" className="mt-8 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:mt-1">
        {held && (
          <div className="mb-7"><h2 className="text-base font-bold">Open trade</h2>
            <p className="num mt-1 flex items-baseline justify-between"><span className="text-sm text-soft">{held.shares} shares at {price(held.entry)}</span><span className={`font-semibold ${tone(held.pnl)}`}>{held.pnl === null ? "No price yet" : signedMoney(held.pnl)}</span></p>
            <p className="num mt-0.5 text-sm text-soft">Stop at {price(held.stop)}, which would lose about {money(held.risk)}.</p></div>
        )}
        <h2 id="trades" className="text-base font-bold">Bot trades on this chart{s.books.length > 1 && <span className="font-normal text-soft"> ({s.books.find((b) => b.name === s.book)?.label ?? s.book})</span>}</h2>
        <p className="text-sm text-soft">{small ? REACH_SMALL + (c.data?.day ? shortDay(c.data.day) : "the day it traded") : `Last ${REACH[tf]}`}. Tap one to find it on the chart.</p>
        {c.data ? (marks.length ? (
          <ol className="mt-2 max-h-[560px] overflow-y-auto">
            {marks.map((m) => (
              <li key={m.id}>
                <button aria-pressed={m.id === picked} onClick={() => setPicked(m.id === picked ? null : m.id)} className={`w-full border-b border-line py-3 pl-3 pr-1 text-left transition-colors ${m.id === picked ? "bg-lift/70 shadow-[inset_3px_0_0_var(--color-foam)]" : "hover:bg-raise/50"}`}>
                  <span className="num flex justify-between gap-3 text-[15px] font-semibold"><span>{did(m)} {m.shares} at {price(m.price)}</span>{m.pnl !== null && <span className={tone(m.pnl)}>{signedMoney(m.pnl)}</span>}</span>
                  <span className="num mt-0.5 block text-xs text-faint">{shortDay(m.day)}, {m.clock} ET</span>
                  <span className="num mt-1 block text-sm leading-relaxed text-soft">{reason(m.why)}</span>
                </button>
              </li>
            ))}
          </ol>
        ) : <Empty title="No trades here">{sym === s.rule.symbol ? `The bot didn't trade ${sym} in the sessions shown. ${tf === "1D" ? "" : "Try 1D for a longer view."}` : `The ${s.book} account only trades ${s.rule.symbol}. Pick another account on Home to see its trades.`}</Empty>) : <div className="mt-3 space-y-3"><Bone className="h-14" /><Bone className="h-14" /></div>}
      </section>
    </div>
  );
}

const Key = ({ color, label, dashed }: { color: string; label: string; dashed?: boolean }) => <li className="flex items-center gap-1.5"><span className="w-5 border-t-2" style={{ borderColor: color, borderStyle: dashed ? "dashed" : "solid" }} />{label}</li>;
