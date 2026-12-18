#!/bin/bash
# 改善の試練：bash factory/gate.sh <商品の key> <前の final.mp4> <変わってよい秒 例 0-25 か none> "<案の名前>" <直したファイル…>
#   なぜ：オーナーが共有した資料（AI Trading Desk 05「バックテストの試練」2026-12-18）の「決まった順の関門・1つでも落ちたら却下・却下は記録に残り二度と戻らない」を
#   改善係（video-kaizen 手順 4）に当てた。これまでは lint → 描画 QC → 前後の比較を手で回していた（順番の抜け・記録の書き忘れが起きうる）。
#   関門の順：1 墓場（同じ案が却下済みなら試さない）→ 2 lint 0 → 3 手元の描画の QC ok → 4 前後の比較（申告した秒の外が変わっていない）
#   結果は docs/growth/trials.csv に1行足す（通っても落ちても）。消さない。
set -u
cd "$(dirname "$0")/.."
K=$1; BEFORE=$2; EXPECT=$3; IDEA=$4; shift 4
T=${TRIALS:-/home/user/jmas-ai-os/docs/growth/trials.csv}
[ -f "$T" ] || echo "日付,案,商品,結果,落ちた関門,理由" > "$T"
noq() { printf '%s' "$1" | tr -d '"'; }   # 表の区切りを壊す引用符を外す
log() { printf '%s,"%s",%s,%s,%s,"%s"\n' "$(TZ=Asia/Tokyo date +%F)" "$(noq "$IDEA")" "$K" "$1" "$2" "$(noq "$3")" >> "$T"; echo "$1 $2 $3"; exit $([ "$1" = 採用 ] && echo 0 || echo 1); }
# 1 墓場：同じ名前の案が却下済みなら、試さずに止める（こっそり戻さない）
python3 - "$T" "$(noq "$IDEA")" <<'PY' || { echo "却下 墓場 同じ案が却下済み（$T）"; exit 1; }
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
sys.exit(1 if any(r["案"] == sys.argv[2] and r["結果"] == "却下" for r in rows) else 0)
PY
# 2 lint：行の途中の // や # に飲まれたコード
for f in "$@"; do python3 factory/lint_swallow.py "$f" | grep -q "見つかった 0" || log 却下 lint "$f に飲まれたコード"; done
# 3 描画の点検（最後の行が QC ok）
R=$(bash factory/local_build.sh "$K" gate | tail -1)
case "$R" in "QC ok"*) ;; *) log 却下 QC "$R" ;; esac
# 4 前後の比較：申告していない秒が変わっていたら却下
A=$([ "$EXPECT" = none ] && echo "" || echo "--expect $EXPECT")
D=$(python3.13 factory/diffspans.py "$BEFORE" "stage/p/$K/gate/final.mp4" $A | tail -1)
python3 -c "import json,sys;sys.exit(0 if json.loads(sys.argv[1])['ok'] else 1)" "$D" || log 却下 前後の比較 "$(echo "$D" | cut -c1-200)"
log 採用 - "$R"
