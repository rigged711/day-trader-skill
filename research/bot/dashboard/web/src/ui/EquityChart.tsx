import { BaselineSeries, ColorType, type IChartApi, type ISeriesApi, LineStyle, type UTCTimestamp, createChart } from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { Equity, Point } from "../api";
import { chartMonth, chartStamp } from "../format";

export const GAIN = "#3ccf91", LOSS = "#ff7583";
export const chartBase = {
  autoSize: true,
  layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#a9b5de", fontFamily: "'Red Hat Text Variable', system-ui, sans-serif", fontSize: 12, attributionLogo: false },
  handleScale: { axisPressedMouseMove: false },
} as const;

/** Account value against where the range started: green above that line, red below it. */
export function EquityChart({ data, onScrub }: { data: Equity; onScrub: (p: Point | null) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const made = useRef<{ chart: IChartApi; line: ISeriesApi<"Baseline"> } | null>(null);
  const scrub = useRef(onScrub);
  scrub.current = onScrub;
  useEffect(() => {
    const chart = createChart(box.current!, {
      ...chartBase, grid: { vertLines: { visible: false }, horzLines: { visible: false } }, rightPriceScale: { visible: false }, handleScroll: false, handleScale: false,
      timeScale: { borderVisible: false, timeVisible: true, lockVisibleTimeRangeOnResize: true },
      crosshair: { horzLine: { visible: false, labelVisible: false }, vertLine: { color: "#7a8fdc", style: LineStyle.Solid, width: 1, labelVisible: false } },
    });
    const line = chart.addSeries(BaselineSeries, {
      topLineColor: GAIN, topFillColor1: "rgba(60,207,145,0.30)", topFillColor2: "rgba(60,207,145,0.02)", bottomLineColor: LOSS, bottomFillColor1: "rgba(255,117,131,0.02)", bottomFillColor2: "rgba(255,117,131,0.26)",
      lineWidth: 2, priceLineVisible: false, lastValueVisible: false,
    });
    line.priceScale().applyOptions({ scaleMargins: { top: 0.12, bottom: 0.08 } });
    chart.subscribeCrosshairMove((e) => {
      const v = e.seriesData.get(line) as { value: number } | undefined;
      scrub.current(e.time && v ? { time: e.time as number, value: v.value } : null);
    });
    made.current = { chart, line };
    return () => { made.current = null; chart.remove(); };
  }, []);
  useEffect(() => {
    const m = made.current;
    if (!m) return;
    const intraday = data.range !== "All";
    m.chart.applyOptions({ timeScale: { timeVisible: intraday, tickMarkFormatter: data.range === "1D" ? (t: number) => chartStamp(t, true).slice(-8, -3) : (t: number) => (data.points.length > 200 ? chartMonth(t) : chartStamp(t, false)) } });
    m.line.applyOptions({ baseValue: { type: "price", price: data.base }, autoscaleInfoProvider: (o: () => { priceRange: { minValue: number; maxValue: number } | null } | null) => {
      const r = o();
      if (!r?.priceRange) return r;
      const pad = Math.max(data.base * 0.0004, 0);                                         // a $5 wobble shouldn't look like a crash
      return { ...r, priceRange: { minValue: Math.min(r.priceRange.minValue, data.base - pad), maxValue: Math.max(r.priceRange.maxValue, data.base + pad) } };
    } });
    const old = m.line.priceLines();
    old.forEach((l) => m.line.removePriceLine(l));
    m.line.createPriceLine({ price: data.base, color: "#5f70b5", lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: false, title: "" });
    m.line.setData(data.points.map((p) => ({ time: p.time as UTCTimestamp, value: p.value })));
    const n = data.points.length;
    m.chart.timeScale().setVisibleLogicalRange({ from: 0, to: n - 1 + Math.max(0.5, n * 0.06) });                 // room for the last time label
  }, [data]);
  return <div ref={box} className="h-full w-full" role="img" aria-label="Account value over the chosen range" />;
}
