// Recheck dated F319 charts against a local daily OHLC JSON export.
// node research/xanh_hong/f319_check.mjs VNINDEX bars.json
// bars.json is an array with ISO date, numeric close, high and low in chart units.
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";

export const samples = [
  {
    "symbol": "PET",
    "date": "2026-03-18",
    "zone": "green",
    "image": "https://voz.vn/attachments/green-blob-financial-management-facebook-post-6-webp.3522210/",
    "post": "https://f319.com/threads/xanh-mua-hong-tim-ban-cuc-chuan-tra-loi-cau-hoi.1948635/",
    "note": "Promotional panel; image price scale differs from adjusted OHLC. Compare zone only."
  },
  {
    "symbol": "VNINDEX",
    "date": "2026-03-19",
    "zone": "pink",
    "resistance": 1918.46,
    "image": "https://voz.vn/attachments/screenshot_1773913182-webp.3523531/",
    "post": "https://f319.com/threads/xanh-mua-hong-tim-ban-cuc-chuan-tra-loi-cau-hoi.1948635/",
    "note": "Date is the post date; chart is cropped. Resistance visible on screenshot."
  }
];

export function compareChart(bars, sample) {
  const history = bars.filter(bar => bar.date <= sample.date).sort((a, b) => a.date.localeCompare(b.date));
  if (new Set(history.map(bar => bar.date)).size !== history.length) throw Error("Duplicate dates");
  if (history.at(-1)?.date !== sample.date || history.length < 60) throw Error("Insufficient daily history");
  let fast = history[0].close, slow = fast;
  for (const bar of history) {
    if (![bar.close, bar.high, bar.low].every(Number.isFinite)) throw Error("Invalid OHLC values");
    fast += (bar.close - fast) * 2 / 9;
    slow += (bar.close - slow) * 2 / 22;
  }
  const zone = fast >= slow ? "green" : "pink";
  const prior = history.slice(0, -1);
  const peak = n => Math.max(...prior.slice(-n).map(bar => bar.high));
  return { zone, matchesZone: zone === sample.zone, resistance20: peak(20), resistance40: peak(40),
    support20: Math.min(...prior.slice(-20).map(bar => bar.low)) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , symbol, path] = process.argv;
  const sample = samples.find(item => item.symbol === symbol);
  if (!sample || !path) throw Error("Usage: node f319_check.mjs PET|VNINDEX bars.json");
  const bars = JSON.parse(readFileSync(path, "utf8"));
  console.log(JSON.stringify({sample, result: compareChart(bars, sample)}, null, 2));
}
