#!/usr/bin/env python3
# UGREEN「一本の線」の品質の門番（#333・v3 語りつき）。プロンプトの品質基準＋社内の点検（qcpage/qctext/ovl を再利用）
#   python3 factory/qc_edge.py <product.json> <outdir> <facts.json>
#   1つでも落ちたら ok=false。結果は JSON（qc.json）
import json, os, re, subprocess, sys, glob, shutil
import numpy as np
from PIL import Image
import prechecks
pj, outdir, factsp = sys.argv[1:4]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.environ["FFMPEG"]; V = os.path.join(outdir, "final.mp4"); env = dict(os.environ, QC_CONTRAST="4.5"); R = {}
TL = json.load(open(os.path.join(ROOT, env["TL"]) if not os.path.isabs(env["TL"]) else env["TL"]))
def node(js):   # 道具が何も出さずに落ちた時、IndexError ではなく「どれが・なぜ」を出す（12/21 qctext が落ちて原因が見えなかった・Anthropic「エラーは直せる形で返す」）
    r = subprocess.run(["node", os.path.join(ROOT, js)], capture_output=True, text=True, env=env, cwd=ROOT); out = r.stdout.strip().splitlines()
    if not out: sys.exit(f"{js} が結果を出さずに終わった（exit {r.returncode}）。最後のエラー：\n" + "\n".join(r.stderr.strip().splitlines()[-8:]))
    return json.loads(out[-1])

# 1) 長さ・大きさ・フレームレート（完全に一致）
e = subprocess.run([FF, "-hide_banner", "-i", V, "-map", "0:v", "-f", "null", "-"], capture_output=True, text=True).stderr   # ffprobe は同梱されないので ffmpeg で数える
nfr = int(re.findall(r"frame=\s*(\d+)", e)[-1]); wh = re.search(r", (\d{3,4})x(\d{3,4})", e); fps = float(re.search(r"(\d+(?:\.\d+)?) fps", e).group(1))
h_, m_, s_ = re.search(r"Duration: (\d+):(\d+):([0-9.]+)", e).groups(); dur = int(h_) * 3600 + int(m_) * 60 + float(s_)
w_, hh_ = int(wh.group(1)), int(wh.group(2))
R["長さ・大きさ・fps"] = {"ok": nfr == TL["frames"] and (w_, hh_) == (1080, 1920) and abs(fps - TL["fps"]) < 1e-6 and abs(dur - TL["end"]) <= 1 / TL["fps"],
                     "フレーム数": nfr, "期待": TL["frames"], "大きさ": f"{w_}x{hh_}", "fps": fps, "秒": round(dur, 3)}

# 2) 1コマ目（完成した絵：商品と見出し）・文字の最小サイズ
pg = node("factory/qcpage.mjs")
R["1コマ目に商品"] = {"ok": pg["frame0"]["product"]}; R["1コマ目に見出し"] = {"ok": pg["frame0"]["texts"] > 0, "数": pg["frame0"]["texts"]}
R["文字の最小サイズ"] = {"ok": pg["minFont"] >= 23, "px": pg["minFont"]}

# 3) 文字と写真の重なり（エレメントの干渉なし）
ov = os.path.join(outdir, "ov"); shutil.rmtree(ov, ignore_errors=True)
subprocess.run(["node", os.path.join(ROOT, "ovl.mjs"), "0.1", str(TL["end"] - 0.1), "0.3", ov], cwd=ROOT, env=env, check=True, capture_output=True)
bad = []
for f in sorted(glob.glob(f"{ov}/txt_*.png")):
    a = np.array(Image.open(f).convert("RGBA"))[:, :, 3] > 20; b = np.array(Image.open(f.replace("txt_", "prd_")).convert("RGBA"))[:, :, 3] > 60
    n = int((a & b).sum())
    if n > 500: bad.append([re.findall(r"txt_(\d+\.\d+)", f)[0], n])
R["文字と写真の重なり"] = {"ok": not bad, "重なったコマ": bad[:10]}

# 4) 文字：文字化け・豆腐・コントラスト 4.5:1・出るべき文字が欠けずに 0.5秒以上・PR 95%
tx = node("factory/qctext.mjs")
R["文字化け"] = {"ok": not tx["mojibake"], "見つけた所": tx["mojibake"][:10]}
R["豆腐（字の欠け）"] = {"ok": not tx["tofu"], "字": tx["tofu"][:10]}
R["コントラスト4.5:1"] = {"ok": not tx.get("lowContrast"), "読みにくい文字": tx.get("lowContrast", [])[:10]}
R["出るべき文字が見える"] = {"ok": not tx["missing"] and tx["prRatio"] >= 0.95, "見えない文字": tx["missing"][:10], "PRが見える割合": tx["prRatio"], "調べた文字列": tx["expected"]}

# 5) セーフ領域
sf = node("factory/qcsafe.mjs"); R["セーフ領域"] = {"ok": not sf["outside"], "はみ出し": sf["outside"][:10]}

# 6) 凍結・静止（0.5秒を超える静止が無い）・黒いコマ・1コマだけ飛び出すコマ
R.update(prechecks.still(FF, V, TL["end"]))   # 静止・黒いコマ・止まって見える時間。下書き（draft.sh）も同じ関数を使う（#427）
raw = subprocess.run([FF, "-v", "error", "-i", V, "-vf", "scale=72:128,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, 128, 72).astype(np.float32)
da, db, dc = (np.abs(fr[1:-1] - fr[:-2]).mean((1, 2)), np.abs(fr[2:] - fr[1:-1]).mean((1, 2)), np.abs(fr[2:] - fr[:-2]).mean((1, 2)))
pops = (np.nonzero((da > 4) & (db > 4) & (dc < 0.35 * np.minimum(da, db)))[0] + 1).tolist()
R["1コマだけ飛び出すコマ"] = {"ok": not pops, "コマ": pops[:10]}
# 1コマで画面の 30% 超が変わらない（洪水・アイリスを速く緩めると1コマで画面の半分が変わる・#334。v3 の最大 13.6%／直す前の v4 55.5%）
#   native（#384・切るだけの切り替え）：設計書が決めたカットの頭の ±1.5コマだけは数えない（普通のカットは1コマで全部が替わる）。それ以外のコマは同じ線で見る
PJ = json.load(open(pj)); KN = PJ.get("kinetic") or {}
CUTS, cr = prechecks.cuts(PJ, TL); R.update(cr)   # カットは語りか言葉の頭（#385）・絵と語りの組。描く前の precheck.sh も同じ関数を使う（#413）
#   映画のカメラの型（lux・2026-12-14）：設計書の tin（つなぎ：ホイップ・寄りの抜け・奥行き・光の焼け）は、カットの頭を真ん中に dur 秒かけて替える＝その間も「切り替え」として数えない
HW = [((s.get("tin") or {}).get("dur", 0) / 2 if (s.get("tin") or {}).get("fx", "cut") != "cut" else 0) for s in KN.get("shots", [])[1:]] if KN.get("native") else []
atcut = lambda t: any(abs(t - c) <= 1.5 / TL["fps"] + (HW[i] if i < len(HW) else 0) for i, c in enumerate(CUTS))
chg = (np.abs(fr[1:] - fr[:-1]) > 30).mean((1, 2)); big = [[round((i + 1) / TL["fps"], 3), round(float(chg[i]) * 100, 1)] for i in np.argsort(chg)[::-1] if chg[i] > 0.30 and not atcut((i + 1) / TL["fps"])][:5]
R["1コマで画面の30%超が変わらない"] = {"ok": not big, "最大%": round(float(chg.max()) * 100, 1), "越えたコマ": big, "数えないカットの頭": [round(c, 3) for c in CUTS]}

# 7) 音：−14 LUFS・TP ≤ −1・拍の同期（1フレーム以内）・効果音は全体として音楽より下
e = subprocess.run([FF, "-hide_banner", "-i", V, "-vn", "-af", "loudnorm=print_format=summary", "-f", "null", "-"], capture_output=True, text=True).stderr
I = float(re.search(r"Input Integrated:\s+(-?[0-9.]+)", e).group(1)); TP = float(re.search(r"Input True Peak:\s+(-?[0-9.]+)", e).group(1))
R["ラウドネス"] = {"ok": abs(I + 14) <= 1.0 and TP <= -1.0, "LUFS": I, "TP": TP}
if "voice_over_bed_db" in TL["loudness"]:   # 語りの時：声と背景の差（合格 9dB 以上・#267-7／狙い 14dB・#309）
    R["声と背景の差"] = {"ok": TL["loudness"]["voice_over_bed_db"] >= 9, "dB": TL["loudness"]["voice_over_bed_db"]}
if tx.get("credit") is not None:   # #308 VOICEVOX の声の時だけ。クレジット「VOICEVOX:話者名」が出ているか
    R["VOICEVOXクレジット"] = {"ok": tx["credit"]["ok"], **{k: v for k, v in tx["credit"].items() if k != "ok"}}
if TL.get("silent"):   # 声なし・曲の拍で切る動画（#454）：拍は使った曲から測り直してある（score_beat.py）。1.5コマ＝25ミリ秒。聞こえた拍が半分に満たなければ、測れていない＝不合格
    R["拍の同期"] = {"ok": TL["beat_sync_worst_frames"] <= 1.5 and TL["beats_heard"] * 2 >= len(TL["beats"]), "ずれ（コマ・90%点）": TL["beat_sync_worst_frames"], "聞こえた拍": f"{TL['beats_heard']}/{len(TL['beats'])}"}
elif TL.get("music_file"):   # 既製の曲（#386）：120BPM の格子が無い＝拍は測れない。切り替えは「カットは語りか言葉の頭」で見る native の時だけ通す（測らずに合格にしない）
    R["拍の同期"] = {"ok": bool(KN.get("native")) and "カットは語りか言葉の頭" in R, "既製の曲": TL["music_file"], "見方": "拍ではなく言葉の頭で切る（native）"}
else:
    R["拍の同期"] = {"ok": TL["beat_sync_worst_frames"] <= 1.0, "最大のずれ（フレーム）": TL["beat_sync_worst_frames"], "休符": [b["b"] for b in TL["beats"] if b.get("rest")]}
Lq = TL["loudness"]; R["効果音は音楽より下（全体）"] = {"ok": Lq["sfx_below_music_Leq"], "音楽Leq": Lq["music_Leq_db"], "効果音Leq": Lq["sfx_Leq_db"],
                                              "参考_積算LUFS（ゲートで無音を除く）": {"音楽": Lq["music_stem_I"], "効果音": Lq["sfx_stem_I"]}}

# 8) 色（描画されたブランド色）：1コマ目の地＝#F5F6F8・「8.6」の銅色の画素がある
f0 = os.path.join(outdir, "frame0.png"); subprocess.run([FF, "-v", "error", "-y", "-i", V, "-frames:v", "1", f0], check=True)
R.update(prechecks.brand(json.load(open(pj)), f0))

# 9) 事実：画面の各文字の出典 id が facts.json にある／画面の数字がすべて facts.json の原文にある
miss_id, miss_num = prechecks.facts(PJ, json.load(open(factsp)))
R["事実（出典）"] = {"ok": not miss_id and not miss_num and not tx.get("countOver"), "出典の無い id": miss_id, "原文に無い数字": miss_num,
                   "数え上がりの行き過ぎ": tx.get("countOver", []), "数え上げを読んだ数": tx.get("countRead", 0)}   # #381

# 10) 配信の重さ
kbps = os.path.getsize(V) * 8 / 1000 / dur; R["配信の重さ"] = {"ok": kbps <= 8000, "kbps": round(kbps)}
R["ok"] = all(v["ok"] for v in R.values() if isinstance(v, dict))
print(json.dumps(R, ensure_ascii=False, indent=1))
