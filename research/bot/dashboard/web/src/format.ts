const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const two = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const MINUS = "\u2212";

const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
const cents = (v: number) => Math.round(v * 100) / 100 + 0;

export const money = (v: number) => (cents(v) < 0 ? MINUS : "") + usd.format(Math.abs(v));
export const price = (v: number) => two.format(v);
export const signedMoney = (v: number) => sign(cents(v)) + usd.format(Math.abs(v));
export const signedPct = (v: number) => sign(cents(v)) + two.format(Math.abs(v)) + "%";
export const signedPrice = (v: number) => sign(cents(v)) + two.format(Math.abs(v));
export const tone = (v: number | null) => (v === null || cents(v) === 0 ? "text-soft" : v > 0 ? "text-gain" : "text-loss");
export const volume = (v: number) => (v >= 1e9 ? two.format(v / 1e9) + "B" : v >= 1e6 ? two.format(v / 1e6) + "M" : v >= 1e4 ? whole.format(v / 1e3) + "K" : whole.format(v));

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** Aug 7, or Aug 7, 2025 when that isn't this year. */
export const shortDay = (d: string) => `${MONTHS[+d.slice(5, 7) - 1]} ${+d.slice(8, 10)}${d.slice(0, 4) === String(new Date().getFullYear()) ? "" : `, ${d.slice(0, 4)}`}`;
/** Chart times are New York clock times stored as if they were UTC, so UTC getters give back New York time. */
export const chartStamp = (t: number, withTime: boolean) => {
  const d = new Date(t * 1000);
  const day = `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}`;
  return withTime ? `${day}, ${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")} ET` : day;
};
export const chartDay = (t: number) => shortDay(new Date(t * 1000).toISOString());
export const chartMonth = (t: number) => { const d = new Date(t * 1000); return `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
export const nyClock = (ms: number) => new Date(ms).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" }).replace(/^24/, "00") + " ET";
export const nyDate = (ms: number) => new Date(ms).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
export const ago = (s: number) => (s < 5 ? "just now" : s < 90 ? `${Math.round(s)} s ago` : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 129600 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`);
export const every = (m: number) => (m === 60 ? "hour" : `${m} minutes`);
/** The log's short reasons, spelled out. */
export const reason = (w: string) => (w === "stop" ? "The price hit its stop" : w === "end of day" ? "Closed before the bell" : w[0].toUpperCase() + w.slice(1));
export const LOG: Record<string, string> = { enter: "Opened", exit: "Closed", hold: "Held", "no trade": "Waited", trade: "Trade", day: "The day", "day done": "Day done", error: "Error", stale: "Late prices" };
export const NAMES: Record<string, string> = { QQQ: "Nasdaq-100 fund", SPY: "S&P 500 fund" };

/** What a fill did, in plain words. */
export const did = (m: { side: "buy" | "sell"; opens: boolean }) => (m.side === "buy" ? (m.opens ? "Bought" : "Bought back") : m.opens ? "Shorted" : "Sold");
