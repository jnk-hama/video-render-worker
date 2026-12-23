#!/usr/bin/env python3
# 描かずに数秒で分かる点検。本番の点検（qc_edge.py）と描画前の precheck.sh が同じ関数を使う＝決まりを2か所に書かない。
#   なぜ：12/23 に「絵と語りの組」の読点1つの違いのために、Actions の約105分をむだにした（DECISIONS #413）
#   単独で：python3 factory/prechecks.py <product.json> <timing.json> <facts.json>   1つでも落ちたら exit 1
import json, re, sys


def cuts(PJ, TL):
    """(カットの時刻, 結果)。native の型だけ。それ以外は空"""
    KN = PJ.get("kinetic") or {}; CUTS, R = [], {}
    if not KN.get("native"): return CUTS, R
    SC_ = {s["id"]: s for s in TL["scenes"]}; EV_ = {e["id"]: e["t"] for e in TL.get("events", [])}
    for s in KN["shots"][1:]:
        a = s.get("at"); CUTS.append(a if isinstance(a, (int, float)) else SC_[a[1]]["t0"] + (a[2] if len(a) > 2 else 0) if a[0] == "t0" else SC_[a[1]]["t1"] + (a[2] if len(a) > 2 else 0) if a[0] == "t1" else EV_[a[1]] + (a[2] if len(a) > 2 else 0))
    if len(CUTS) != len(KN["shots"]) - 1: sys.exit("カットの時刻が読めない（読まずに合格にしない）")
    # 語りと絵を合わせる（#385・オーナー「ナレーションとシーンが合ってない」）：切り替えは「語りの行の頭（場面の切れ目）」か「言葉の頭（score.events の cue）」だけ。
    #   決めた秒数で切ると、言っている物と違う絵に替わる（v1 は 1.5秒・1.6秒の所で切っていた）
    HEADS = [s["t0"] for s in TL["scenes"]] + list(EV_.values())
    off = [[round(c, 3), round(min(abs(c - h) for h in HEADS), 3)] for c in CUTS if min(abs(c - h) for h in HEADS) > 0.12]
    R["カットは語りか言葉の頭"] = {"ok": not off, "ずれたカット": off, "調べたカット": len(CUTS)}
    #   絵が先（#385）：カットごとに「この絵の間に言う言葉」says を書き、その時に流れている語りの文に入っていること（絵と言葉の組を、書く時に必ず決める）
    SAY_ = {b["kind"]: b["say"] for b in PJ["beats"]}; starts = [0.0] + CUTS; nos = []
    for s, t in zip(KN["shots"], starts):
        sc = max((x for x in TL["scenes"] if x["t0"] <= t + 0.13), key=lambda x: x["t0"])
        if not s.get("says") or s["says"] not in SAY_.get(sc["id"], ""): nos.append([s["id"], s.get("says"), sc["id"]])
    R["絵と語りの組"] = {"ok": not nos, "合わないカット": nos}
    return CUTS, R


def facts(P, FA):
    """(出典の無い id, 原文に無い数字)：画面の各文字の出典 id が facts.json にある／画面の数字がすべて facts.json の原文にある"""
    ids = {c["id"] for c in FA["claims"]}; corpus = json.dumps(FA, ensure_ascii=False)
    def strings(v):
        if isinstance(v, str): yield v
        elif isinstance(v, list):
            for x in v: yield from strings(x)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("kind", "source"): yield from strings(x)
    miss_id, miss_num = [], []
    for b in P["beats"]:
        for i in [x.strip() for x in b.get("source", "").split(",") if x.strip()]:
            if i not in ids: miss_id.append(f'{b["kind"]}:{i}')
        for s in strings(b):
            for n in re.findall(r"\d+(?:\.\d+)?", s):
                if n == "4" and "F7" in b.get("source", ""): continue    # 「4色」＝F7 の色の数（グレー 水色 ホワイト ピンク）
                if n not in corpus: miss_num.append(f'{b["kind"]}「{s[:16]}」の {n}')
    return miss_id, miss_num


if __name__ == "__main__":
    P, TL, FA = (json.load(open(f, encoding="utf-8")) for f in sys.argv[1:4])
    C, R = cuts(P, TL); mi, mn = facts(P, FA)
    R["事実（出典）"] = {"ok": not mi and not mn, "出典の無い id": mi, "原文に無い数字": mn}
    if (P.get("kinetic") or {}).get("native") and len(C) < 1: sys.exit("カットが1つも読めない（読まずに合格にしない）")
    for k, v in R.items(): print("ok" if v["ok"] else "NG", k, "" if v["ok"] else json.dumps({a: b for a, b in v.items() if a != "ok"}, ensure_ascii=False))
    sys.exit(0 if all(v["ok"] for v in R.values()) else 1)
