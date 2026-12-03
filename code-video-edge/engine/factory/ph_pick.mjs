// Phosphor のアイコン（MIT・phosphor-icons/core）から、使う物だけを engine/phosphor.js に書き出す（#383）。
//   node factory/ph_pick.mjs <phosphor-icons/core を clone した所> 名前 名前 …   （太さは bold だけ＝太い字 Dela Gothic One に合わせる）
//   全部 1,512個を入れない：型が読むのは使う物だけ（読み込みを軽く・何を使っているかが一目で分かる）
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const [repo, ...names] = process.argv.slice(2);
if (!repo || !names.length) { console.error("使い方: node factory/ph_pick.mjs <core の場所> 名前…"); process.exit(2); }
const sha = execFileSync("git", ["-C", repo, "rev-parse", "--short", "HEAD"]).toString().trim();
const out = {};
for (const n of [...new Set(names)].sort()) {
  const svg = execFileSync("git", ["-C", repo, "show", `HEAD:assets/bold/${n}-bold.svg`]).toString();   // 部分取得の clone でも読める
  const inner = svg.match(/<svg[^>]*viewBox="0 0 256 256"[^>]*>([\s\S]*)<\/svg>/);
  if (!inner || /<script|on\w+=/i.test(inner[1])) throw new Error(`${n}: 形が想定と違う`);   // 他人のファイル＝道の形だけを受け取る
  out[n] = inner[1].trim();
}
const dest = join(dirname(fileURLToPath(import.meta.url)), "..", "phosphor.js");
writeFileSync(dest, `// Phosphor Icons（bold）の写し。MIT License・Copyright (c) 2023 Phosphor Icons・https://github.com/phosphor-icons/core （${sha}）
// 作り方：node factory/ph_pick.mjs <core の場所> ${Object.keys(out).join(" ")}　（手で直さない）
window.PH = ${JSON.stringify(out, null, 1)};
`);
console.log("phosphor.js", Object.keys(out).length, "個");
