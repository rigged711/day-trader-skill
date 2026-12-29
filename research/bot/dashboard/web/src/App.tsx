import { type ReactNode, useEffect, useState } from "react";
import { type BotState, usePoll } from "./api";
import { nyClock } from "./format";
import { Bone, Empty, Notice, PaperBadge, StatusDot, TextButton, sourceLabel } from "./ui/bits";
import { BotIcon, ChartIcon, HomeIcon, Mark } from "./ui/icons";
import { Bot } from "./screens/Bot";
import { Home } from "./screens/Home";
import { Stock } from "./screens/Stock";

function useRoute() {
  const [hash, set] = useState(window.location.hash);
  useEffect(() => { const f = () => { set(window.location.hash); window.scrollTo(0, 0); }; window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  const [name, sym, tf, ...mark] = hash.slice(1).split("-");                             // #home, #bot, #stock-QQQ, #stock-QQQ-5m-(trade)
  return { screen: name === "stock" || name === "bot" ? name : "home", sym: (sym ?? "").toUpperCase(), tf: tf ?? null, mark: mark.length ? decodeURIComponent(mark.join("-")) : null } as const;
}

const intoView = (b: HTMLButtonElement | null) => { b?.scrollIntoView({ block: "nearest", inline: "nearest" }); };

export function App() {
  const r = useRoute();
  const [book, setBook] = useState<string | null>(null);
  const { data: s, error, at, reload } = usePoll<BotState>("/api/state" + (book ? `?book=${encodeURIComponent(book)}` : ""), 4000);
  const main = s?.kind === "small" ? s.symbols[0] ?? "" : s?.waiting?.symbol ?? s?.rule.symbol ?? "QQQ", label = s && sourceLabel(s);
  const nav = [["home", "#home", "Home", <HomeIcon key="h" />], ["stock", `#stock-${main}`, "Chart", <ChartIcon key="c" />], ["bot", "#bot", "Bot", <BotIcon key="b" />]] as const;
  let screen: ReactNode;
  if (s) screen = r.screen === "bot" ? <Bot s={s} reload={reload} offline={!!error} /> : r.screen === "stock" ? <Stock key={(r.sym || main) + s.source} s={s} sym={r.sym || main} tf={r.tf} mark={r.mark} /> : <Home key={s.book + s.source} s={s} live={!error && !s.status.stale} />;
  else if (error) screen = <Empty title={error.offline ? "Can't reach the bot's data" : "The bot's files couldn't be read"}>{error.message} {error.offline && <>On the computer that runs the bot, start it with <code className="rounded bg-raise px-1.5 py-0.5 text-ink">python3 serve.py</code></>}<span className="mt-3 block"><TextButton onClick={reload}>Try again</TextButton></span></Empty>;
  else screen = <div aria-busy="true" aria-label="Loading" className="space-y-4"><Bone className="h-4 w-28" /><Bone className="h-12 w-60" /><Bone className="h-52" /><Bone className="h-12" /><Bone className="h-20" /></div>;
  return (
    <div className="lg:pl-24">
      <header className="sticky top-0 z-20 bg-navy/85 pt-[env(safe-area-inset-top)] backdrop-blur-lg">
        <div className="mx-auto flex min-h-14 max-w-6xl items-center gap-2.5 px-4 lg:px-8">
          <span className="lg:hidden"><Mark /></span><span className="font-display text-lg font-bold tracking-tight">Breakwater</span><PaperBadge />
          {s && <a href="#bot" className="ml-auto flex min-h-11 items-center gap-2 rounded-xl px-2 text-sm font-semibold hover:bg-lift"><StatusDot code={error ? "off" : s.status.code} live={!error} />{error ? "No connection" : s.status.label}</a>}
        </div>
        {label && <p className="bg-warn px-4 py-1 text-center text-xs font-bold tracking-wide text-navy">{label}<span className="font-semibold tracking-normal">{s!.source === "demo" ? ": made-up prices and trades, not results" : ": past days replayed, not live trades"}</span></p>}
      </header>
      <main className="mx-auto max-w-6xl px-4 pb-32 pt-4 lg:px-8 lg:pb-16 lg:pt-8">
        <div className="space-y-2.5 [&:not(:empty)]:mb-5">
          {s && error && <Notice kind="bad" action={<TextButton onClick={reload}>Retry</TextButton>}>{error.offline ? "Lost the connection." : error.message} These numbers are from {at ? nyClock(at) : "earlier"}.</Notice>}
          {s && !error && s.status.stale && <Notice kind="warn">{s.status.stale}</Notice>}
          {s && s.books.length > 1 && r.screen !== "stock" && (
            <div role="group" aria-label="Account" className="flex gap-2 overflow-x-auto pb-1">{s.books.map((b) => <button key={b.name} ref={b.name === s.book ? intoView : undefined} aria-pressed={b.name === s.book} onClick={() => setBook(b.name)} className={`min-h-11 shrink-0 rounded-full border px-4 text-sm font-semibold transition-colors ${b.name === s.book ? "border-foam bg-lift text-ink" : "border-line text-soft hover:text-ink"}`}>{b.label ?? b.name}</button>)}</div>
          )}
        </div>
        <div key={r.screen} className="rise">{screen}</div>
      </main>
      <nav aria-label="Screens" className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-navy/92 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg lg:inset-y-0 lg:right-auto lg:w-24 lg:border-r lg:border-t-0">
        <div className="mx-auto grid max-w-md grid-cols-3 lg:flex lg:flex-col lg:gap-2 lg:px-2 lg:pt-5">
          <span className="mb-5 hidden justify-center lg:flex"><Mark size={36} /></span>
          {nav.map(([id, href, name, icon]) => <a key={id} href={href} aria-current={r.screen === id ? "page" : undefined} className={`flex min-h-16 flex-col items-center justify-center gap-0.5 text-xs font-semibold transition-colors lg:rounded-xl ${r.screen === id ? "text-ink lg:bg-lift" : "text-faint hover:text-ink"}`}>{icon}{name}</a>)}
        </div>
      </nav>
    </div>
  );
}
