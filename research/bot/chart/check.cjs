// Plays made-up mornings through breakwater.pine, one candle a minute, in two open-source Pine emulators, and compares what the script writes and draws with what it should.
//   mkdir -p /tmp/pine && cd /tmp/pine && npm install --ignore-scripts pinets@0.13.2 openpinescript@0.2.2
//   NODE_PATH=/tmp/pine/node_modules node check.cjs
// An emulator isn't TradingView: this shows that the script says the right thing, not that TradingView's own compiler takes every line of it.
const fs = require('fs'), path = require('path'), { PineTS } = require('pinets'), { runScript } = require('openpinescript');
const SRC = fs.readFileSync(path.join(__dirname, 'breakwater.pine'), 'utf8'), EXAMPLE = '"1/2 ABCD 3.00 2.80 3.60 4.00"', T0 = Date.parse('2026-12-22T14:30:00Z');      // 9:30 in New York, 8:30 in Chicago
const bar = (k, o, h, l, c, v = 50000) => ({ openTime: T0 + k * 60000, closeTime: T0 + k * 60000 + 59999, open: o, high: h, low: l, close: c, volume: v }), flat = (k, p) => bar(k, p, p + 0.01, p - 0.01, p), many = (p, v) => Array.from({ length: 60 }, (_, i) => bar(i - 60, p, p + 0.02, p - 0.02, p, v));
const HIS = '12/22 ABCD 2.10 1.90 3.10 TEST 6.00 5.45 7.75 10.25 EFGH 2.70 2.55 3.20', MINE = '12/22 TEST OVER 5.41 4.87 6.22 ABCD 2.10 1.90 3.10', OLD = '12/21 TEST 4.00 3.80 4.50 5.00';
const pre = many(5.67), up = bar(1, 5.8, 6.35, 5.8, 6.3), dip = bar(2, 6.3, 6.3, 5.95, 5.97), wick = bar(3, 5.97, 6.01, 5.85, 6), run = bar(4, 6.05, 6.95, 6.05, 6.85), low = many(5.2), buy = bar(1, 5.2, 5.45, 5.2, 5.42);
const his = 'Target 10.25, Target 7.75, Half 6.92, Break 6.00, Stop 5.39', mine = 'Sell 6.22, Buy over 5.41, Stop 4.87', size = '40 shares. Stop 5.39, lose $24', mysize = '46 shares. Stop 4.87, lose $25', zone = '6.12 to 5.45';
// name, plan text, candles, the note, the lines, the blue zone, wick marks
const MORNINGS = [
  ['the evening before', HIS, [bar(-900, 5.25, 5.35, 5.15, 5.30)], `For 12/22: wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['before the open', HIS, pre, `From 8:30: wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['over the break before the open', HIS, [...pre, bar(-1, 5.95, 6.15, 5.95, 6.05)], `From 8:30: wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['no break yet', HIS, [...pre, bar(0, 5.67, 5.85, 5.65, 5.80)], `Wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['the break', HIS, [...pre, bar(1, 5.80, 6.09, 5.80, 6.05)], `It broke at 8:31. Don't buy the / jump. Wait for a dip to 6.00 | ${size}`, his, zone, 0],
  ['far over it', HIS, [...pre, up], `It broke at 8:31. Don't chase it. / Wait for a dip to 6.00 | ${size}`, his, zone, 0],
  ['the dip', HIS, [...pre, up, dip], `This is the dip. Wait for a wick / that stays over 5.45 | ${size}`, his, zone, 0],
  ['the wick', HIS, [...pre, up, dip, wick], `Wick at 8:33. That's the entry. / Pay 6.12 at most | ${size}`, his, zone, 1],
  ['a second wick', HIS, [...pre, up, dip, wick, bar(4, 6.01, 6.05, 5.87, 6.04)], `Wick at 8:33. That's the entry. / Pay 6.12 at most | ${size}`, his, zone, 1],
  ['the half', HIS, [...pre, up, dip, wick, run], 'It hit 6.92. Sell half, and move / the stop to the price you paid', his, '', 1],
  ['the target', HIS, [...pre, up, dip, wick, run, bar(5, 6.85, 7.85, 6.85, 7.65)], 'It hit 7.75. / Sell the rest', his, '', 1],
  ['back after the half', HIS, [...pre, up, dip, wick, run, bar(5, 6.85, 6.85, 5.95, 6.15)], 'It fell back to 6.00 after the half. / This plan is over', his, '', 1],
  ['the stop after the wick', HIS, [...pre, up, dip, wick, bar(4, 5.95, 5.95, 5.35, 5.37)], 'It fell to the stop. / This plan is over', his, '', 1],
  ['stop and half in one minute', HIS, [...pre, up, dip, wick, bar(4, 5.95, 7.05, 5.35, 6)], 'It fell to the stop. / This plan is over', his, '', 1],
  ['the stop without a wick', HIS, [...pre, up, bar(2, 6.30, 6.30, 5.35, 5.37)], 'It fell to the stop. / This plan is over', his, '', 0],
  ['under the hold', HIS, [...pre, up, bar(2, 6.30, 6.30, 5.42, 5.43)], `It's under 5.45. Don't buy | ${size}`, his, zone, 0],
  ['under VWAP', HIS, [...many(5.67, 100), bar(1, 5.80, 6.35, 5.80, 6.30, 9e6), bar(2, 6.30, 6.30, 5.55, 5.60)], `It's under VWAP. Don't buy | ${size}`, his, zone, 0],
  ['a wick under VWAP', HIS, [...many(5.67, 100), bar(1, 5.80, 6.35, 5.80, 6.30, 9e6), bar(2, 6.30, 6.30, 5.55, 5.60), bar(3, 5.60, 5.62, 5.47, 5.61)], `It's under VWAP. Don't buy | ${size}`, his, zone, 0],
  ['10:00 without a break', HIS, [...pre, bar(0, 5.67, 5.85, 5.65, 5.80), flat(90, 5.75)], 'No break by 10:00. / No trade', his, '', 0],
  ['10:00 after a break', HIS, [...pre, up, flat(90, 6.15)], 'No new buys after 10:00. / If you\'re in, keep the stop', his, '', 0],
  ['a wick after 10:00', HIS, [...pre, up, bar(91, 6.30, 6.30, 5.95, 5.97), bar(92, 5.97, 6.01, 5.85, 6.00)], 'No new buys after 10:00. / If you\'re in, keep the stop', his, '', 0],
  ['a break after 10:00', HIS, [...pre, flat(0, 5.75), bar(91, 5.75, 6.15, 5.75, 6.10)], 'No break by 10:00. / No trade', his, '', 0],
  ['14:31', HIS, [...pre, up, flat(361, 6.15)], 'Sell what you have left / by 14:50', his, '', 0],
  ['after the close', HIS, [...pre, up, flat(400, 6.15)], 'The plan for 12/22 is done. / Paste tonight\'s line', his, '', 0],
  ['the next day', HIS, [...pre, up, bar(1440, 6.15, 6.15, 6.05, 6.10)], 'The plan for 12/22 is done. / Paste tonight\'s line', '', '', 0],
  ['mine: the evening before', MINE, [bar(-900, 5, 5.1, 4.9, 5.05)], `For 12/22: buy if it goes / over 5.41 | ${mysize}`, mine, '', 0],
  ['mine: no break yet', MINE, [...low, flat(0, 5.2)], `Buy if it goes / over 5.41 | ${mysize}`, mine, '', 0],
  ['mine: the break', MINE, [...low, flat(0, 5.2), buy], `It broke at 8:31. / Pay 5.52 at most | ${mysize}`, mine, '', 0],
  ['mine: too late', MINE, [...low, flat(0, 5.2), bar(1, 5.2, 5.7, 5.2, 5.65)], `It broke at 8:31. Don't chase it. / Pay 5.52 at most | ${mysize}`, mine, '', 0],
  ['mine: opened too high', MINE, [...low, bar(0, 5.6, 5.7, 5.5, 5.65)], 'It opened over 5.52. / No trade', mine, '', 0],
  ['mine: sold', MINE, [...low, flat(0, 5.2), buy, bar(2, 5.42, 6.3, 5.4, 6.2)], 'It hit 6.22. / Sell', mine, '', 0],
  ['mine: stopped', MINE, [...low, flat(0, 5.2), buy, bar(2, 5.42, 5.42, 4.8, 4.85)], 'It fell to the stop. / This plan is over', mine, '', 0],
  ['another stock', '12/22 ABCD 2.10 1.90 3.10', pre, 'No plan for TEST', '', '', 0],
  ['numbers out of order', '12/22 TEST 5.00 5.20 7.50', pre, 'Check the numbers for TEST', '', '', 0],
  ['no date', 'TEST 6.00 5.45 7.75', pre, 'Start the line with the date, / like 12/22', '', '', 0],
  ['typed by hand', '12/22/26\ntest $6.00, 5.45, 7.75', pre, `From 8:30: wait for a break / over 6.00 | ${size}`, 'Target 7.75, Half 6.92, Break 6.00, Stop 5.39', '', 0],
  ['the old line still in front', OLD + ' ' + HIS, pre, `From 8:30: wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['the old line behind it', HIS + '\n' + OLD, pre, `From 8:30: wait for a break / over 6.00 | ${size}`, his, '', 0],
  ['only in the old line', OLD + ' 12/22 ABCD 2.10 1.90 3.10', pre, 'No plan for TEST', '', '', 0],
  ['the new year', '12/21 TEST 4.25 4.05 4.75 1/4 TEST 6.00 5.45 7.75', pre, `For 1/4: wait for a break / over 6.00 | ${size}`, 'Target 7.75, Half 6.92, Break 6.00, Stop 5.39', '', 0],
];
const info = { ticker: 'TEST', tickerid: 'NASDAQ:TEST', prefix: 'NASDAQ', type: 'stock', currency: 'USD', timezone: 'America/New_York', session: '0930-1600', mintick: 0.01 }, words = (L) => L.filter(Boolean).map((t) => t.replace(/\n/g, ' / ')).join(' | ');
const ENGINES = {
  async pinets(src, bars) {
    const c = await new PineTS({ configure() {}, async getMarketData() { return bars; }, async getSymbolInfo() { return info; } }, 'TEST', '1', bars.length).run(src), of = (k) => c.plots[k].data[0].value.filter((x) => !x._deleted);
    return [words(of('__tables__').slice(-1)[0].cells.map((r) => r[0] && r[0].text)), of('__labels__').map((x) => x.text).join(', '), of('__boxes__').map((x) => `${x.top} to ${x.bottom}`).join(', '), c.plots.Wick.data.filter((x) => x.value).length];
  },
  async openpinescript(src, bars) {
    const r = runScript(src, { candles: bars.map((b) => ({ time: b.openTime, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume })), chart: { symbol: 'NASDAQ:TEST', timeframe: '1', mintick: 0.01, type: 'stock', currency: 'USD', timezone: 'America/New_York', session: '0930-1600' } }), of = (k) => r.drawings.filter((d) => d.kind === k).map((d) => d.props);
    if (r.errors.length) throw new Error(JSON.stringify(r.errors));
    return [words([...of('table').slice(-1)[0].cells].sort().map(([, x]) => x.text)), of('label').map((x) => x.text).join(', '), of('box').map((x) => `${x.top} to ${x.bottom}`).join(', '), r.series.find((x) => x.title === 'Wick').data.filter(Boolean).length];
  },
};
(async () => {
  if (SRC.split(EXAMPLE).length !== 2) throw new Error('the example line is not in the script once'); let bad = 0;
  for (const [name, plan, bars, ...want] of MORNINGS) for (const [engine, play] of Object.entries(ENGINES)) { const got = await play(SRC.replace(EXAMPLE, JSON.stringify(plan)), bars); if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log(`WRONG in ${engine}: ${name}\n  got  ${JSON.stringify(got)}\n  want ${JSON.stringify(want)}`); } }
  console.log(`${MORNINGS.length} made-up mornings in ${Object.keys(ENGINES).length} emulators, ${bad} wrong`); process.exit(bad ? 1 : 0);
})();
