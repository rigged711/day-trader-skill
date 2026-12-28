import { CandlestickSeries, HistogramSeries, type IChartApi, type ISeriesApi, type ISeriesMarkersPluginApi, LineSeries, LineStyle, type SeriesMarker, type Time, type UTCTimestamp, createChart, createSeriesMarkers } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import type { Bar, Chart } from "../api";
import { did, chartStamp, price, volume } from "../format";
import { GAIN, LOSS, chartBase } from "./EquityChart";

export const VWAP = "#d99a2b", FAST = "#4c94f7", SLOW = "#c9d2f2";
const ts = (t: number) => t as UTCTimestamp;

interface Made { chart: IChartApi; candles: ISeriesApi<"Candlestick">; vol: ISeriesApi<"Histogram">; vwap: ISeriesApi<"Line">; avg: ISeriesApi<"Line">[]; marks: ISeriesMarkersPluginApi<Time> }

export function CandleChart({ data, picked, onPick }: { data: Chart; picked: string | null; onPick: (id: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const made = useRef<Made | null>(null);
  const seen = useRef("");
  const jumped = useRef<string | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const latest = useRef(data);
  latest.current = data;
  const [over, setOver] = useState<Bar | null>(null);
  useEffect(() => {
    const chart = createChart(box.current!, {
      ...chartBase, grid: { vertLines: { visible: false }, horzLines: { color: "rgba(122,143,220,0.13)" } }, rightPriceScale: { borderVisible: false }, timeScale: { borderVisible: false, timeVisible: true, rightOffset: 3 },
      crosshair: { vertLine: { color: "#7a8fdc", labelBackgroundColor: "#1b2659" }, horzLine: { color: "#7a8fdc", labelBackgroundColor: "#1b2659" } }, localization: { timeFormatter: (t: number) => chartStamp(t, latest.current.tf !== "1D") },
    });
    const vol = chart.addSeries(HistogramSeries, { priceScaleId: "vol", priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false, color: "rgba(122,143,220,0.28)" });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
    const thin = { lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false } as const;
    const vwap = chart.addSeries(LineSeries, { ...thin, color: VWAP });
    const avg = [chart.addSeries(LineSeries, { ...thin, color: FAST }), chart.addSeries(LineSeries, { ...thin, color: SLOW, lineStyle: LineStyle.Dashed, lineWidth: 1 })];
    // Rising candles are hollow and falling ones are filled, so the direction doesn't rest on telling green from red.
    const candles = chart.addSeries(CandlestickSeries, { upColor: "#0d1538", borderUpColor: GAIN, wickUpColor: GAIN, downColor: LOSS, borderDownColor: LOSS, wickDownColor: LOSS, priceLineColor: "#4a5cab" });
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.1, bottom: 0.2 } });
    made.current = { chart, candles, vol, vwap, avg, marks: createSeriesMarkers(candles, []) };
    chart.subscribeCrosshairMove((e) => {
      const b = e.seriesData.get(candles) as Bar | undefined;
      setOver(b && e.time ? { ...b, volume: latest.current.bars.find((x) => x.time === (e.time as number))?.volume ?? 0 } : null);
    });
    chart.subscribeClick((e) => {
      const id = e.hoveredInfo?.objectId;
      if (typeof id === "string") return pick.current(id);
      const at = latest.current.marks.filter((m) => m.time === (e.time as number));
      if (at.length) pick.current(at[at.length - 1].id);
    });
    return () => { made.current = null; seen.current = ""; chart.remove(); };
  }, []);
  useEffect(() => {
    const m = made.current;
    if (!m) return;
    m.candles.setData(data.bars.map((b) => ({ ...b, time: ts(b.time) })));
    m.vol.setData(data.bars.map((b) => ({ time: ts(b.time), value: b.volume })));
    // VWAP starts again every morning, so the line is broken overnight instead of drawn across the gap.
    m.vwap.setData(data.vwap.map((p, i) => ({ time: ts(p.time), value: p.value, ...(data.vwap[i + 1] && data.vwap[i + 1].time - p.time > 20000 ? { color: "transparent" } : {}) })));
    data.averages.forEach((a, i) => m.avg[i].setData(a.points.map((p) => ({ time: ts(p.time), value: p.value }))));
    m.chart.applyOptions({ timeScale: { timeVisible: data.tf !== "1D" } });
    const key = data.symbol + data.tf;
    if (seen.current !== key) {
      seen.current = key;
      jumped.current = null;
      const n = data.bars.length, show = Math.round((box.current?.clientWidth ?? 390) / 6);
      const first = data.day ? data.bars.findIndex((b) => b.time === data.marks[0]?.time) : -1;             // a finished day opens on its first trade
      const from = Math.max(0, first >= 0 ? Math.min(n - show, first - 8) : n - show);
      m.chart.timeScale().setVisibleLogicalRange({ from, to: first >= 0 ? Math.min(n + 3, from + 2 * show) : n + 3 });
    }
  }, [data]);
  useEffect(() => {
    const m = made.current;
    if (!m) return;
    m.marks.setMarkers(data.marks.map((k): SeriesMarker<Time> => ({
      id: k.id, time: ts(k.time), position: k.side === "buy" ? "belowBar" : "aboveBar", shape: k.side === "buy" ? "arrowUp" : "arrowDown", color: k.id === picked ? "#ffffff" : "#8fb0ff", size: k.id === picked ? 2 : data.tf === "1D" ? 0.8 : 1.3,
      text: data.tf === "1D" && k.id !== picked ? "" : did(k),
    })));
    const k = data.marks.find((x) => x.id === picked);
    if (!picked) jumped.current = null;
    if (k && jumped.current !== picked) {
      jumped.current = picked;
      const i = data.bars.findIndex((b) => b.time === k.time), r = m.chart.timeScale().getVisibleLogicalRange();
      if (i >= 0 && r && (i < r.from + 2 || i > r.to - 4)) { const half = (r.to - r.from) / 2; m.chart.timeScale().setVisibleLogicalRange({ from: i - half, to: i + half }); }
    }
  }, [data, picked]);
  const b = over ?? data.bars[data.bars.length - 1];
  return (
    <div className="flex h-full flex-col">
      <div className="num flex min-h-9 flex-wrap items-baseline gap-x-3 text-xs text-soft">
        {b && <><span className="text-ink">{chartStamp(b.time, data.tf !== "1D")}</span>{(["open", "high", "low", "close"] as const).map((k) => <span key={k}>{k[0].toUpperCase()} <span className="text-ink">{price(b[k])}</span></span>)}<span>Vol <span className="text-ink">{volume(b.volume)}</span></span></>}
      </div>
      <div ref={box} className="min-h-0 flex-1" role="img" aria-label={`${data.symbol} candlestick chart, ${data.tf} bars, with the bot's trades marked`} />
    </div>
  );
}
