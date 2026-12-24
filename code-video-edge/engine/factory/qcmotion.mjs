// 1コマの変化（qc_edge の「1コマで画面の30%超が変わらない」）を描く前に見る。なぜ：12/24 ラックの横滑りが速すぎ、2時間描いてから落ちた（#416）
//   カットごとに、つなぎが終わった直後（glide は頭が一番速い）と真ん中の、隣り合う2コマを撮って qc_edge と同じ縮め方・同じ数え方で比べる
import { chromium } from "../node_modules/playwright-core/index.mjs";
import { chromeArgs } from "../chrome.mjs";
import { spawnSync } from "node:child_process";
import fs from "node:fs"; import path from "node:path";
const root = path.dirname(path.dirname(new URL(import.meta.url).pathname));
const TL = JSON.parse(fs.readFileSync(path.resolve(root, process.env.TL), "utf8"));
const PR = JSON.parse(fs.readFileSync(process.env.PRODUCT, "utf8"));
const CUTS = JSON.parse(process.env.CUTS), SH = PR.kinetic.shots, only = process.env.ONLY ? process.env.ONLY.split(",") : null;   // CUTS＝prechecks.cuts の時刻（2本目から）
const b = await chromium.launch({ executablePath: process.env.CHROME, args: chromeArgs(["--no-sandbox", "--allow-file-access-from-files"]) });
const p = await b.newPage({ viewport: { width: 1080, height: 1920 } }); p.setDefaultTimeout(180000);
await p.addInitScript((a) => { window.TIMELINE = a[0]; window.PRODUCT = a[1]; }, [TL, PR]);
await p.goto("file://" + path.join(root, process.env.PAGE)); await p.evaluate(() => window.READY);
const small = async (f) => { await p.evaluate((t) => window.seek(t), f / TL.fps); const png = await p.screenshot({ type: "png" });
  const r = spawnSync(process.env.FFMPEG, ["-v", "error", "-f", "png_pipe", "-i", "-", "-vf", "scale=72:128,format=gray", "-f", "rawvideo", "-"], { input: png }); if (r.stdout.length !== 72 * 128) throw new Error("縮めたコマが読めない " + r.stderr); return r.stdout; };
const starts = [0, ...CUTS], out = [], [part, of] = (process.env.QC_PART || "0/1").split("/").map(Number);
for (let i = 0; i < SH.length; i++) { if (i % of !== part || (only && !only.includes(SH[i].id))) continue;
  const hw = (k) => (SH[k] && SH[k].tin && SH[k].tin.fx !== "cut" ? SH[k].tin.dur / 2 : 0), a = starts[i] + (i ? hw(i) : 0), z = (starts[i + 1] ?? TL.end) - hw(i + 1);
  for (const f of [Math.ceil(a * TL.fps + 2), Math.round((a + z) / 2 * TL.fps)]) { const A = await small(f - 1 < 0 ? 0 : f), B = await small(f + 1); let n = 0; for (let j = 0; j < A.length; j++) if (Math.abs(A[j] - B[j]) > 30) n++;
    out.push([SH[i].id, +(f / TL.fps).toFixed(3), +(n / A.length * 100).toFixed(1)]); } }
console.log(JSON.stringify({ all: SH.length, motion: out })); await b.close();
