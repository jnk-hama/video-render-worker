#!/bin/bash
# 箱・服・商品そのものの 3D のコード動画（jmas-ai-os の engine・build_edge.sh）を Actions で1本描いて点検する（edge-video.yml）
#   bash code-video-edge/build.sh <product_key> <作業場所>
#   engine/ は jmas-ai-os の samples/motion/engine の写し。並べ方は jmas-ai-os の motion-workspace（setup.sh の dest）と同じ
#   products/<key>/ に product.json・facts.json・prep.py（下ごしらえ）・assets.json（素材の取り方）を置く
# ★公開リポジトリ：商品画像・切り抜きはコミットしない（実行時に取り、ジョブと一緒に消える）
set -euo pipefail
KEY=$1; W=$2; HERE=$(cd "$(dirname "$0")" && pwd); PK=$HERE/products/$KEY
[[ "$KEY" =~ ^[a-z0-9][a-z0-9-]{2,60}$ ]] || { echo "::error::product_key の形が違います"; exit 1; }
for f in product.json facts.json prep.py assets.json; do [ -f "$PK/$f" ] || { echo "::error::products/$KEY/$f が無い"; exit 1; }; done
mkdir -p "$W/stage" "$W/factory"
# engine → 作業場所（factory/ はそのまま・.html と .js は stage/・他は上の段）
(cd "$HERE/engine" && find . -type f ! -path '*__pycache__*' | sed 's#^\./##') | while read -r rel; do
  case "$rel" in factory/*) d="$W/$rel";; *.html|*.js) d="$W/stage/$rel";; *) d="$W/$rel";; esac
  mkdir -p "$(dirname "$d")"; cp "$HERE/engine/$rel" "$d"
done
cp "$HERE/package.json" "$HERE/package-lock.json" "$W/"
cd "$W"
npm ci --no-audit --no-fund >/dev/null
mkdir -p stage/vendor && cp node_modules/three/build/three.module.min.js stage/vendor/ && cp -r node_modules/three/examples/jsm stage/vendor/
# 字：fonts（Dela Gothic One・Noto Sans JP 500/700/900）と fonts2（型が読む残り）。fonts2 は fetch-fonts.sh と同じ取り方で family だけ変える
bash fetch-fonts.sh >/dev/null
mkdir -p stage/fonts2 && (cd stage/fonts2 && UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36" &&
  curl -fsS -A "$UA" "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;500&family=Noto+Sans+JP:wght@300;400&family=Shippori+Mincho:wght@500;700&family=Noto+Serif+JP:wght@400;500&display=block" -o fonts.css &&
  for u in $(grep -oE 'https://fonts.gstatic.com[^)]+' fonts.css | sort -u); do f=$(echo "$u" | md5sum | cut -c1-12).woff2; curl -fsS -o "$f" "$u"; sed -i "s#$u#$f#g" fonts.css; done)
P=stage/p/$KEY; mkdir -p "$P/v" "$P/voice" "$P/out" "$P/b3d" "dl-$KEY"
cp "$PK/product.json" "$P/v/product.json"
# 素材：楽天の商品画像（各店の cabinet だけ）と VOICEVOX の声（engine の prep.vv_synth＝jmas-ai-os の取り寄せと同じ処理）
python3 - "$PK/assets.json" "dl-$KEY" "$P/voice" <<'PY'
import json, os, re, subprocess, sys
a, dl, vdir = sys.argv[1:4]; A = json.load(open(a))
for i, u in enumerate(A["asp_images"]):
    if not re.fullmatch(r"https://(image\.rakuten\.co\.jp|shop\.r10s\.jp)/[\w-]+/cabinet/[\w./-]+\.jpe?g", u): sys.exit(f"楽天の画像の住所ではない: {i}")
    subprocess.run(["curl", "-fsSL", "-A", "Mozilla/5.0", "-o", f"{dl}/asp{i}.jpg", u], check=True)
for i, u in enumerate(A.get("videos", [])):   # 本物の映像（Pexels・商用可・jmas #370）。Pexels の動画の住所だけ通す。公開リポジトリには置かない（実行時に取り、ジョブと一緒に消える）
    if not re.fullmatch(r"https://videos\.pexels\.com/video-files/\d+/[\w-]+\.mp4", u): sys.exit(f"Pexels の動画の住所ではない: {i}")
    subprocess.run(["curl", "-fsSL", "-o", f"{dl}/vid{i}.mp4", u], check=True)
for m in A.get("music", []):   # 既製の曲（jmas #386 #393：商品ごとに小さめの BGM）。Jamendo の置き場だけ通す。作者名の札（meta）は score_edge が投稿文の作者表示に使う
    if not re.fullmatch(r"https://prod-\d+\.storage\.jamendo\.com/\?trackid=\d+&format=mp3\d", m["url"]) or not re.fullmatch(r"[\w-]+\.m4a", m["file"]): sys.exit("曲の住所か名前の形が違う")
    md = os.path.join(os.path.dirname(vdir), "music"); os.makedirs(md, exist_ok=True); raw = f"{dl}/music_raw.mp3"
    subprocess.run(["curl", "-fsSL", "-o", raw, m["url"]], check=True)
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", raw, "-vn", "-c:a", "aac", "-b:a", "192k", f"{md}/{m['file']}"], check=True)
    json.dump(m["meta"], open(os.path.join(md, m["file"].rsplit(".", 1)[0] + ".json"), "w"), ensure_ascii=False, indent=1)
sys.path.insert(0, "factory"); import prep
for i, line in enumerate(A.get("lines", [])):
    prep.vv_synth(line, f"{vdir}/line{i}.mp3")
print("画像", len(A["asp_images"]), "枚・映像", len(A.get("videos", [])), "本・声", len(A.get("lines", [])), "行")
PY
# 写真の奥行き（jmas #343・#377）：assets.json に "depth": true がある商品だけ。モデルは Depth Anything V2 Small（Apache-2.0＝商用可）。版は depth.py が固定。
#   取り寄せの仕組み（jmas-ai-os の motion-sample-fetch）と同じ版の torch・transformers を入れる（版が違うと奥行きが変わり、絵が黙って変わる）
if python3 -c "import json,sys;sys.exit(0 if json.load(open(sys.argv[1])).get('depth') else 1)" "$PK/assets.json"; then
  python3 -m pip install --quiet --disable-pip-version-check torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
  python3 -m pip install --quiet --disable-pip-version-check transformers==4.46.3
  python3 factory/depth.py "dl-$KEY" < /dev/null
  [ "$(ls "dl-$KEY"/depth/asp*.png 2>/dev/null | wc -l)" = "$(ls "dl-$KEY"/asp*.jpg | wc -l)" ] || { echo "::error::奥行きの枚数が写真の枚数と違う"; exit 1; }
fi
# 下ごしらえ：組ごとに別の処理で（BiRefNet は1つの処理で2回呼ぶとメモリが 14GB まで膨らんで落ちた）
python3 -c "import json,sys;[print(' '.join(g)) for g in json.load(open(sys.argv[1]))['prep']]" "$PK/assets.json" | while read -r g; do
  # shellcheck disable=SC2086
  python3 "$PK/prep.py" "dl-$KEY" "$P/b3d" $g < /dev/null   # 中の ffmpeg が標準入力（＝残りの組の名前）を食べて、次の組が「e」になった（hiroshima-kaki）
done
# 3DCG の商品（jmas #366）：cycles-product が描いた絵を Release から取る。描いた本体（sha256）とコマの時刻が今の物と同じか照合してから使う
if [ -f "$PK/cycles.json" ]; then
  S=$(python3 -c "import json;print(json.load(open('$PK/cycles.json'))['script'])")
  mkdir -p "$P/cy" && curl -fsSL -o "$W/cy.tar" "https://github.com/${GH_REPO:-jnk-hama/video-render-worker}/releases/download/cycles-$KEY/cycles-frames.tar" && tar xf "$W/cy.tar" -C "$P/cy"
  [ "$(cat "$P/cy/SOURCE.sha256")" = "$(sha256sum "engine/$S" 2>/dev/null | cut -d' ' -f1)" ] || [ "$(cat "$P/cy/SOURCE.sha256")" = "$(sha256sum "$HERE/engine/$S" | cut -d' ' -f1)" ] || { echo "::error::描いた 3D の本体が今の $S と違う（cycles-product を描き直す）"; exit 1; }
  cmp -s "$P/cy/cycles_jobs.json" "$PK/cycles_jobs.json" || { echo "::error::3D のコマの時刻が設計書の cycles_jobs.json と違う"; exit 1; }
  echo "3D の絵 $(ls "$P/cy"/k_*.jpg | wc -l) コマ"
  # 30コマ/秒の 3D を 60コマ/秒へ補う（jmas #368・ffmpeg の minterpolate・切れ目は補わない）。cycles.json の interp が 60 の時だけ
  [ "$(python3 -c "import json;print(json.load(open('$PK/cycles.json')).get('interp', 0))")" = "60" ] && python3 factory/interp60.py "$P/cy"
fi
SUB=${SUB:-4} bash factory/build_edge.sh "$P/v/product.json" "$P/out" "$PK/facts.json" "$P/voice"
# 3DCG：この回の語りの時刻が、3D を描いた時刻（cycles_jobs.json）と 1コマ（1/30秒）以内か。ずれていれば届けない
if [ -f "$PK/cycles.json" ]; then
  python3 - "$P/out/timing.json" "$PK/cycles_jobs.json" <<'PY'
import json, sys
t, j = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])); bad = []
for e in t["events"]:
    if abs(e["t"] - j["events"].get(e["id"], -9)) > 1 / 30: bad.append(e["id"])
for s in t["scenes"]:
    if [s["t0"], s["t1"]] != j["scenes"].get(s["id"]): bad.append(s["id"])
if abs(t["end"] - j["end"]) > 1e-6: bad.append("end")
print("3D と語りの時刻", "ok" if not bad else bad); sys.exit(2 if bad else 0)
PY
fi
python3 -c "import json,sys;q=json.load(open(sys.argv[1]));bad=[k for k,v in q.items() if isinstance(v,dict) and not v['ok']];print('点検', 'ok' if q['ok'] else 'NG', bad);sys.exit(0 if q['ok'] else 2)" "$P/out/qc.json"
