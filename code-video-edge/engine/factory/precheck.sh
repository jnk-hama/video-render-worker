#!/bin/bash
# 描画（Actions・約65〜110分）に出す前の点検：bash factory/precheck.sh <商品の key>   最後の行が「precheck ok」でなければ出さない（DECISIONS #413）
#   なぜ：12/15 以降、最後まで走った描画14回のうち5回が点検で落ち、約6時間をむだにした。落ちた理由の多くは描かなくても手元で分かる物だった。
#   見る物：作業場所・jmas・worker の product.json が同じか／ルールカード／投稿文／カットの時刻・絵と語りの組・事実／最小の字・1コマ目／はみ出し／字の読みやすさ／1コマの変化
set -u
cd "$(dirname "$0")/.."
K=$1; P=stage/p/$K; O=$P/pre; mkdir -p "$O"; NG=0
J=$P/v/product.json; W=${WORKS:-/home/user/jmas-ai-os/samples/motion/works}/$K; R=${WORKER:-/home/user/video-render-worker}/code-video-edge/products/$K
ng() { echo "NG $1"; NG=1; }
for f in "$W/product.json" "$R/product.json"; do cmp -s "$J" "$f" || ng "設計書が違う：$f（描かれるのは worker の物）"; done
cmp -s "$W/facts.json" "$R/facts.json" || ng "facts.json が jmas と worker で違う"
# 声の読み違い（#447）：VOICEVOX の読みを別の辞書と比べる。辞書は初回だけ .ff に入れる
Y=.ff/sudachi-20261015; [ -d "$Y" ] || python3 -m pip install -q --disable-pip-version-check --target "$Y" sudachipy==0.7.0 sudachidict_core==20261015 || { rm -rf "$Y"; echo "precheck NG：読みの辞書を入れられない"; exit 1; }
PYTHONPATH="$PWD/$Y" python3 factory/yomi.py "$R/assets.json" "$P/voice" || ng "声の読み（factory/readings.json に正しい読みを足して録り直す）"
# 声の長さは ffmpeg の版で変わる（12/23：手元の 9.0.2 は 24.0秒・本番は 24.5秒）。本番が固定している版を worker の constraints.txt から読んで使う
V=$(sed -n 's/^imageio-ffmpeg==//p' "${WORKER:-/home/user/video-render-worker}/constraints.txt"); [ -n "$V" ] || { echo "precheck NG：本番の ffmpeg の版が読めない"; exit 1; }
[ -d ".ff/$V" ] || python3 -m pip install -q --disable-pip-version-check --no-deps --target ".ff/$V" "imageio-ffmpeg==$V" || { rm -rf ".ff/$V"; echo "precheck NG：ffmpeg $V を入れられない"; exit 1; }
export FFMPEG=$(ls "$PWD/.ff/$V"/imageio_ffmpeg/binaries/ffmpeg-*)
python3 factory/test_prechecks.py > "$O/self.log" 2>&1 || { grep -v "^ok" "$O/self.log"; echo "precheck NG：点検そのものが壊れている（わざと壊した物を見逃す）"; exit 1; }
python3 factory/score_edge.py "$O" "$P/voice" "$J" > "$O/score.log" 2>&1 || { tail -5 "$O/score.log"; echo "precheck NG：時刻表が作れない"; exit 1; }
export CHROME=${CHROME:-$(ls -d /opt/pw-browsers/chromium-*/chrome-linux*/chrome | tail -1)} TL=$O/timing.json PRODUCT=$J
export PAGE=stage/$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['template'])" "$J").html WEBGL=$(python3 -c "import json,sys;print('1' if json.load(open(sys.argv[1])).get('webgl') else '')" "$J")
python3 factory/card.py "$J" "$W/facts.json" > "$O/card.txt" 2>&1 || { cat "$O/card.txt"; ng "ルールカード"; }
python3 factory/post.py "$J" "$O" > "$O/post.json" 2> "$O/post.err" || { cat "$O/post.err"; ng "投稿文"; }
python3 factory/prechecks.py "$J" "$O/timing.json" "$W/facts.json" || ng "カット・語り・事実"
# 止まって見える画面と要の色は、動く下書きでしか分からない（12/27：描画105分の後に落ちた・#427）。いまの設計書で合格した下書きが要る
python3 - "$J" "$P/dr/draft_qc.json" <<'PY' || ng "下書き：factory/draft.sh を先に（$P/dr へ）"
import hashlib, json, os, sys
j, q = sys.argv[1:]; d = json.load(open(q)) if os.path.exists(q) else sys.exit("下書きの点検の結果が無い")
if d["sha"] != hashlib.sha256(open(j, "rb").read()).hexdigest(): sys.exit("下書きの後に設計書が変わった")
if not d["ok"]: sys.exit("下書きの点検が不合格：" + json.dumps({k: v for k, v in d.items() if isinstance(v, dict) and not v["ok"]}, ensure_ascii=False))
PY
[ $NG = 0 ] || { echo "precheck NG（画面の点検は、上を直してから）"; exit 1; }
node factory/qcpage.mjs > "$O/page.json" 2> "$O/page.err" & node factory/qcsafe.mjs > "$O/safe.json" 2> "$O/safe.err" & QC_MISSING=1 node factory/qctext.mjs > "$O/miss.json" 2> "$O/miss.err" &
# 字の明るさの差は本番（4.5:1）より厳しく見る：手元で通った境目の字が、本番のブラウザで 4.5 を少し下回り、描画77分の後に落ちた（12/30 ニット帽）
for i in 0 1 2 3; do QC_CONTRAST=4.8 QC_PART=$i/4 node factory/qctext.mjs > "$O/con$i.json" 2> "$O/con$i.err" & done; wait
export CUTS=$(python3 -c "import json,sys;sys.path.insert(0,'factory');import prechecks;print(json.dumps(prechecks.cuts(json.load(open(sys.argv[1])),json.load(open(sys.argv[2])))[0]))" "$J" "$O/timing.json")
for i in 0 1 2 3; do QC_PART=$i/4 node factory/qcmotion.mjs > "$O/mot$i.json" 2> "$O/mot$i.err" & done; wait
python3 - "$O" <<'PY' || NG=1
import json, sys
O = sys.argv[1]; bad = []
def rd(n):
    try: return json.loads(open(f"{O}/{n}.json").read().strip().splitlines()[-1])
    except Exception: sys.exit(f"NG {n} が結果を出さずに終わった：{open(f'{O}/{n}.err').read()[-400:]}")   # 空振りを合格にしない（E-021）
p, s, c = rd("page"), rd("safe"), [rd(f"con{i}") for i in range(4)]
if not p["frame0"]["product"] or not p["frame0"]["texts"]: bad.append(f"1コマ目に商品か見出しが無い {p['frame0']}")
ed = [e for e in p.get("edges", []) if e[1] > 6]
if ed: bad.append(f"写真の外が写る（端が伸びて筋になる・px）。cam.x/y を狭めるか crop を広げる {ed}")
if p["minFont"] < 23: bad.append(f"文字が小さい {p['minFont']}px")
if s["outside"]: bad.append(f"はみ出し {s['outside'][:5]}")
m = rd("miss")
if m["missing"] or m["pr"] < 0.95 or not m["expected"]: bad.append(f"出るべき文字が出ていない {m}")
low = [x for q in c for x in q["lowContrast"]]; read = sum(q["read"] for q in c)
if low: bad.append(f"読みにくい文字 {low}")
mot = [rd(f"mot{i}") for i in range(4)]; mv = [x for q in mot for x in q["motion"]]
fast = [x for x in mv if x[2] > 27]   # 本番の線は 30%。手元の値は本番より少し低い（12/24：手元 35.1・本番 35.9）
if fast: bad.append(f"1コマの変化が大きすぎる（横滑りの幅 cam.x を狭める）{fast}")
if len(mv) != 2 * mot[0]["all"]: bad.append(f"動きを見たカットが足りない {len(mv)}/{2 * mot[0]['all']}")
if read == 0 or read != c[0]["all"]: bad.append(f"読みやすさを見た時刻が足りない {read}/{c[0]['all']}")
print(*(["NG " + b for b in bad] or [f"ok 最小の字 {p['minFont']}px・はみ出し0・読みやすさ {read}か所・1コマの変化 最大{max(x[2] for x in mv)}%"]), sep="\n"); sys.exit(1 if bad else 0)
PY
[ $NG = 0 ] && echo "precheck ok" || { echo "precheck NG"; exit 1; }
