import { type KeyboardEvent, type ReactNode, useCallback, useRef, useState } from "react";
import { type BotState, type Equity, type Point, type Range, usePoll } from "../api";
import { LOG, chartDay, chartStamp, money, nyDate, price, shortDay, signedMoney, signedPct, tone } from "../format";
import { BandGauge } from "../ui/BandGauge";
import { Bone, Empty, Failed, Segments, TextButton } from "../ui/bits";
import { EquityChart } from "../ui/EquityChart";
import { Down, Next, Up } from "../ui/icons";
import { type Detail, TradeSheet } from "../ui/TradeSheet";

const RANGES = ["1D", "1W", "1M", "All"] as const;
const SPAN: Record<Range, string> = { "1D": "today", "1W": "past 5 sessions", "1M": "past 21 sessions", All: "since the start" };
const TABS = ["Positions", "Orders", "Closed", "History"] as const;
type Tab = (typeof TABS)[number];

export function Home({ s, live }: { s: BotState; live: boolean }) {
  const [range, setRange] = useState<Range>("1D");
  const [at, setAt] = useState<Point | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const eq = usePoll<Equity>(`/api/equity?range=${range}&book=${encodeURIComponent(s.book)}`, 10000);
  const a = s.account, today = s.source === "demo" || s.day === nyDate(s.now * 1000);
  const shown = at?.value ?? a.value;
  const base = eq.data?.base ?? a.day_open;
  const change = at || range !== "1D" ? shown - base : a.change;
  const pct = at || range !== "1D" ? 100 * (shown / base - 1) : a.change_pct;
  const span = at ? (range === "All" ? chartDay(at.time) : chartStamp(at.time, true)) : range === "1D" ? (today || !s.day ? "today" : `on ${shortDay(s.day)}`) : SPAN[range];
  const close = useCallback(() => setDetail(null), []);
  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_360px] lg:gap-x-10">
      <section aria-label="Account value" className="lg:col-start-1">
        <h1 className="text-sm font-medium text-soft" style={{ fontFamily: "var(--font-sans)" }}>Account value</h1>
        <p className="num mt-0.5 font-display text-[44px] font-bold leading-[1.1] tracking-[-0.02em]">{money(shown)}</p>
        <p className={`num mt-1 flex items-center gap-1.5 text-base font-semibold ${tone(change)}`}>
          {Math.abs(change) >= 0.005 && (change > 0 ? <Up /> : <Down />)}{signedMoney(change)} ({signedPct(pct)}) <span className="font-normal text-soft">{span}</span>
        </p>
        <div className="-mx-4 mt-3 h-52 sm:mx-0 lg:h-72">
          {eq.data ? (eq.data.points.length > 1 ? <EquityChart data={eq.data} onScrub={setAt} /> : <Empty title="No curve yet">{s.kind === "small" ? "The line starts after this account's first trading day." : "The line starts once the bot has been running for ten minutes."}</Empty>)
            : eq.error ? <Failed error={eq.error} retry={eq.reload} /> : <Bone className="mx-4 h-full" />}
        </div>
        <div className="mt-2"><Segments items={RANGES} value={range} onChange={(r) => { setAt(null); setRange(r); }} label="Range of the curve" /></div>
      </section>

      <aside className="lg:col-start-2 lg:row-span-2 lg:row-start-1">
        <dl className="num mt-6 grid grid-cols-3 divide-x divide-line rounded-2xl bg-raise/60 py-3 lg:mt-0">
          {([["Cash", money(a.cash)], ["Buying power", money(a.buying_power)], ["Exposure", money(a.exposure)]] as const).map(([k, v]) => (
            <div key={k} className="px-3"><dt className="text-xs text-soft">{k}</dt><dd className="mt-0.5 text-[15px] font-semibold tracking-tight">{v}</dd></div>
          ))}
        </dl>
        <table className="num mt-4 w-full text-[15px]">
          <thead><tr className="text-xs text-soft"><th className="pb-1 text-left font-medium">Profit and loss</th><th className="pb-1 text-right font-medium">{today ? "Today" : "Last day"}</th><th className="pb-1 text-right font-medium">Since start</th></tr></thead>
          <tbody className="divide-y divide-line">
            <PnlRow label="Open" cells={[s.pnl.open, s.pnl.open]} />
            <PnlRow label="Realized" cells={[s.pnl.realized_today, s.pnl.realized_all]} />
            <tr><th scope="row" className="py-2.5 text-left text-sm font-normal text-soft">Fees and slippage</th><td className="text-right font-medium">{money(s.pnl.fees_today)}</td><td className="text-right font-medium">{money(s.pnl.fees_all)}</td></tr>
          </tbody>
        </table>
        <p className="mt-1.5 text-xs text-faint">Realized results already have fees and slippage taken out.</p>
        {s.waiting && <div className="mt-7"><BandGauge w={s.waiting} live={live && (s.status.code === "running" || s.status.code === "paused")} /></div>}
      </aside>

      <Lists s={s} open={setDetail} />
      <TradeSheet detail={detail} newest={s.data_day ?? s.day ?? ""} small={s.kind === "small"} onClose={close} />
    </div>
  );
}

const PnlRow = ({ label, cells }: { label: string; cells: (number | null)[] }) => (
  <tr><th scope="row" className="py-2.5 text-left text-sm font-normal text-soft">{label}</th>{cells.map((v, i) => <td key={i} className={`text-right font-medium ${tone(v)}`}>{v === null ? "Not known" : signedMoney(v)}</td>)}</tr>
);

function Lists({ s, open }: { s: BotState; open: (d: Detail) => void }) {
  const [tab, setTab] = useState<Tab>("Positions");
  const [more, setMore] = useState(25);
  const bar = useRef<HTMLDivElement>(null);
  const count = { Positions: s.positions.length, Orders: s.orders.length, Closed: s.closed.length, History: null }[tab];
  const keys = (e: KeyboardEvent) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const i = (TABS.indexOf(tab) + step + TABS.length) % TABS.length;
    setTab(TABS[i]);
    (bar.current?.children[i] as HTMLElement).focus();
  };
  const total = tab === "History" ? s.history.length : count ?? 0;
  return (
    <section className="mt-8 lg:col-start-1">
      <div ref={bar} role="tablist" aria-label="Trades" onKeyDown={keys} className="grid grid-cols-4 border-b border-line">
        {TABS.map((t) => {
          const n = { Positions: s.positions.length, Orders: s.orders.length, Closed: s.closed.length, History: 0 }[t];
          return (
            <button key={t} role="tab" id={`tab-${t}`} aria-selected={t === tab} aria-controls="list" tabIndex={t === tab ? 0 : -1} onClick={() => { setTab(t); setMore(25); }}
              className={`num -mb-px min-h-12 border-b-2 text-sm font-semibold transition-colors ${t === tab ? "border-foam text-ink" : "border-transparent text-soft hover:text-ink"}`}>{t}{n ? <span className="ml-1 font-normal text-soft">{n}</span> : null}</button>
          );
        })}
      </div>
      <div id="list" role="tabpanel" aria-labelledby={`tab-${tab}`} key={tab} className="rise min-h-56">
        {tab === "Positions" && (s.positions.length ? s.positions.map((p) => (
          <Item key={p.id} onClick={() => open({ kind: "open", p })} left={p.symbol} sub={`${p.side === "long" ? "Bought" : "Shorted"} ${p.shares} at ${price(p.entry)}, stop ${price(p.stop)}`}
            right={<span className={tone(p.pnl)}>{p.pnl === null ? "No price yet" : signedMoney(p.pnl)}</span>} below={p.price === null ? "" : `now ${price(p.price)}`} />
        )) : <Empty title="No open trades">{s.kind === "small" ? "This account trades each day after it ends and never holds overnight, so nothing stays open here." : s.waiting ? "The bot opens one when a check finds the price outside its normal range." : "Trades show up here while the bot holds them. It never holds overnight."}</Empty>)}
        {tab === "Orders" && (s.orders.length ? s.orders.map((o) => (
          <Item key={o.id} left={`${o.kind} ${o.side}`} sub={o.note} right={`${o.shares} at ${price(o.price)}`} below={o.state === "working" ? <span className="text-warn">Working</span> : `Filled ${shortDay(o.day)}, ${o.time}`} />
        )) : <Empty title="No orders today">Pretend orders fill at once, so the only one that waits is the stop on an open trade.</Empty>)}
        {tab === "Closed" && (s.closed.length ? s.closed.slice(0, more).map((t) => (
          <Item key={t.id} onClick={() => open({ kind: "closed", t })} left={t.symbol} sub={`${shortDay(t.day)}, ${t.entry_time} to ${t.exit_time}${t.mode === "replay" ? ", replayed later" : ""}`} right={<span className={tone(t.pnl)}>{signedMoney(t.pnl)}</span>} below={<span className={tone(t.pnl)}>{signedPct(t.pnl_pct)}</span>} />
        )) : <Empty title="No closed trades">Every finished trade lands here with the reason it opened and closed.</Empty>)}
        {tab === "History" && (s.history.length ? s.history.slice(0, more).map((h, i) => (
          <div key={i} className="border-b border-line py-3"><p className="num flex justify-between text-sm"><span className={`font-semibold ${h.what === "error" || h.what === "stale" ? "text-warn" : ""}`}>{LOG[h.what] ?? h.what}</span><span className="text-soft">{shortDay(h.day)}{h.time && `, ${h.time}`}</span></p><p className="num mt-0.5 break-words text-sm leading-relaxed text-soft">{h.msg}</p></div>
        )) : <Empty title="Nothing logged yet">The bot writes a line here at every check, whether or not it trades.</Empty>)}
        {total > more && (tab === "Closed" || tab === "History") && <div className="pt-2 text-center"><TextButton onClick={() => setMore(more + 50)}>Show more</TextButton></div>}
      </div>
    </section>
  );
}

function Item({ left, sub, right, below, onClick }: { left: string; sub: string; right: ReactNode; below: ReactNode; onClick?: () => void }) {
  const inner = <><span className="min-w-0 flex-1 text-left"><span className="block font-semibold">{left}</span><span className="num mt-0.5 block text-sm leading-snug text-soft">{sub}</span></span><span className="num shrink-0 text-right"><span className="block font-semibold">{right}</span><span className="mt-0.5 block text-sm text-soft">{below}</span></span></>;
  const look = "flex min-h-16 w-full items-center gap-3 border-b border-line py-3";
  return onClick ? <button onClick={onClick} className={`${look} transition-colors hover:bg-raise/50`}>{inner}<span className="-mr-1 text-faint"><Next /></span></button> : <div className={look}>{inner}</div>;
}
