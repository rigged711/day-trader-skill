import { useState } from "react";
import { type Action, type BotState, control } from "../api";
import { ago, every, money, nyClock, shortDay, signedMoney, tone } from "../format";
import { HoldButton, Notice, Row, StatusDot } from "../ui/bits";
import { Pause, Play } from "../ui/icons";

const DONE: Record<Action, string> = { pause: "Paused. No new trades.", resume: "Trading is back on.", kill: "Kill switch on. The bot closes any open trade within seconds.", unkill: "Kill switch off." };

export function Bot({ s, reload, offline }: { s: BotState; reload: () => void; offline: boolean }) {
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<{ ok: boolean; text: string } | null>(null);
  const st = s.status, x = s.stats, L = s.limit;
  const act = async (a: Action) => {
    setBusy(true);
    const err = await control(s, a);
    setSaid(err ? { ok: false, text: err } : { ok: true, text: DONE[a] });
    setBusy(false);
    reload();
  };
  const locked = busy || offline || !s.controls.allowed;
  const age = s.beat === null ? null : s.now - s.beat;
  return (
    <div className="lg:grid lg:grid-cols-2 lg:gap-x-14">
      <section aria-labelledby="status">
        <h1 id="status" className="flex items-center gap-3 text-[34px] font-bold leading-tight tracking-[-0.01em]"><StatusDot code={st.code} live={!offline} />{st.label}</h1>
        <p className="mt-1 text-[15px] leading-relaxed text-soft">{st.reason}</p>
        <dl className="mt-4 divide-y divide-line border-y border-line">
          <Row label={s.kind === "small" ? "Last run" : "Last report from the bot"}>{s.beat === null ? "None yet" : <>{age !== null && age < 86400 ? nyClock(s.beat * 1000) : ""} <span className="text-soft">{ago(age ?? 0)}</span></>}</Row>
          <Row label="Prices up to">{s.data_day && s.data_time ? `${shortDay(s.data_day)}, ${s.data_time} ET` : "None yet"}</Row>
          {s.rule.text === undefined && <Row label="Trades">{s.rule.symbol}, {s.rule.sides === "long" ? "buys only" : "buys and shorts"}, every {every(s.rule.every)}</Row>}
        </dl>
        {s.rule.text && <><h2 className="mt-8 text-base font-bold">What it trades</h2><p className="mt-1 text-sm leading-relaxed text-soft">{s.rule.text}</p></>}

        <h2 className="mt-8 text-base font-bold">Daily loss limit</h2>
        <p className="num mt-1 text-sm text-soft">{L.lost > 0 ? <><span className="font-semibold text-ink">{money(L.lost)}</span> of {money(L.limit)} used</> : <>Nothing lost today. The limit is {money(L.limit)}.</>}</p>
        <div role="progressbar" aria-label="Daily loss limit used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(L.used)} className="mt-2.5 h-4 overflow-hidden rounded-full bg-raise">
          <div className={`h-full rounded-full transition-[width] duration-500 ${L.used >= 75 ? "bg-loss" : L.used >= 40 ? "bg-warn" : "bg-foam"}`} style={{ width: `${L.used}%` }} />
        </div>
        <p className="mt-2 text-xs leading-relaxed text-faint">At {L.pct}% down on the day, the bot closes everything and stops until the next session.</p>
      </section>

      <section aria-labelledby="controls" className="mt-9 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:mt-1">
        <h2 id="controls" className="text-base font-bold">Controls</h2>
        {!s.controls.allowed && <div className="mt-3"><Notice kind="info">Controls only work on the computer running the bot. This page is read-only here.</Notice></div>}
        {s.controls.allowed && !st.alive && s.kind !== "small" && <div className="mt-3"><Notice kind="info">The bot isn't running. Whatever you set here applies when it starts.</Notice></div>}
        <button disabled={locked} onClick={() => act(st.paused ? "resume" : "pause")} className="mt-4 flex min-h-15 w-full items-center justify-center gap-2.5 rounded-2xl bg-foam px-4 font-display text-base font-bold text-navy transition-colors hover:bg-ink disabled:opacity-45 disabled:hover:bg-foam">
          {st.paused ? <Play /> : <Pause />}{st.paused ? "Resume trading" : "Pause new trades"}
        </button>
        <p className="mb-6 mt-2 text-center text-xs text-soft">{st.paused ? "The bot isn't opening trades right now." : "An open trade keeps its stop and still closes before the bell."}</p>
        {st.killed
          ? <HoldButton key="off" label="Turn the kill switch off" holding="Keep holding" tone="foam" disabled={locked} onDone={() => act("unkill")} />
          : <HoldButton key="on" label="Stop everything" holding="Keep holding" tone="loss" disabled={locked} onDone={() => act("kill")} />}
        <p className="mt-1 text-center text-xs leading-relaxed text-soft">{st.killed ? "Turning it off lets the bot trade again, today included." : "The kill switch closes any open trade and blocks new ones until you turn it off."}</p>
        {s.kind === "small" && s.controls.allowed && s.books.length > 1 && <p className="mt-3 text-center text-xs font-semibold leading-relaxed text-soft">Both buttons work on all {s.books.length} accounts at once.</p>}
        <div aria-live="assertive" className="mt-4 min-h-14">{said && <div key={said.text} className="rise"><Notice kind={said.ok ? "info" : "bad"}>{said.text}</Notice></div>}</div>
      </section>

      <section aria-labelledby="results" className="mt-6">
        <h2 id="results" className="text-base font-bold">Results so far</h2>
        <dl className="num mt-3 grid grid-cols-2 gap-px overflow-hidden rounded-2xl bg-line">
          {([
            ["Win rate", x.win === null ? "None yet" : `${x.win.toFixed(0)}%`, x.avg_win !== null ? <>Average win <b className={tone(x.avg_win)}>{signedMoney(x.avg_win)}</b></> : ""],
            ["Profit factor", x.no_losses ? "No losses" : x.pf === null ? "None yet" : x.pf.toFixed(2), "Above 1.00 makes money"],
            ["Max drawdown", x.maxdd === null ? "None yet" : `${x.maxdd < 0 ? "\u2212" : ""}${Math.abs(x.maxdd).toFixed(1)}%`, "Worst drop from a high"],
            ["Trades", String(x.trades), x.avg_loss !== null ? <>Average loss <b className={tone(x.avg_loss)}>{signedMoney(x.avg_loss)}</b></> : `${x.sessions} ${x.sessions === 1 ? "session" : "sessions"}`],
          ] as const).map(([k, v, note]) => <div key={k} className="bg-navy px-4 py-3.5"><dt className="text-xs text-soft">{k}</dt><dd className="mt-0.5 font-display text-2xl font-bold">{v}</dd><dd className="mt-0.5 text-xs text-soft">{note}</dd></div>)}
        </dl>
        {x.trades > 0 && x.trades < 100 && <p className="mt-2.5 text-xs leading-relaxed text-faint">{x.trades} {x.trades === 1 ? "trade is" : "trades are"} too few to judge the bot by. The test needs at least 100.</p>}
      </section>
    </div>
  );
}
