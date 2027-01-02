#!/usr/bin/env python3
# 描かずに数秒で分かる点検。本番の点検（qc_edge.py）と描画前の precheck.sh が同じ関数を使う＝決まりを2か所に書かない。
#   なぜ：12/23 に「絵と語りの組」の読点1つの違いのために、Actions の約105分をむだにした（DECISIONS #413）
#   単独で：python3 factory/prechecks.py <product.json> <timing.json> <facts.json>   1つでも落ちたら exit 1
import csv, hashlib, json, os, re, subprocess, sys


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
    """(出典の無い id, 原文に無い数字)：画面の各文字の出典 id が facts.json にある／画面の数字がすべて facts.json の原文にある。
    数字は1つまるごとで比べる（「28」を「280」や出典の番号 F28 で通さない・12/31 test_prechecks.py が見つけた穴）"""
    ids = {c["id"] for c in FA["claims"]}; num = lambda s: re.findall(r"(?<!\d)0*(\d+(?:\.\d+)?)", re.sub(r"<[^>]+>", " ", s).replace(",", ""))    # 字の飾り（style）の数字は画面に出ない
    def strings(v, skip):
        if isinstance(v, (str, int, float)): yield str(v)
        for k, x in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()):
            if k not in skip: yield from strings(x, skip)
    have = {n for s in strings(FA, ("id",)) for n in num(s)}; miss_id, miss_num = [], []
    for b in P["beats"]:
        for i in [x.strip() for x in b.get("source", "").split(",") if x.strip()]:
            if i not in ids: miss_id.append(f'{b["kind"]}:{i}')
        for s in strings(b, ("kind", "source", "voice", "x", "y", "at", "to")):
            for n in num(s):
                if n not in have: miss_num.append(f'{b["kind"]}「{s[:16]}」の {n}')
    for h in (P.get("kinetic") or {}).get("shots", []):   # 寸法線（dim）の数字も画面に出る（#451）
        miss_num += [f'{h["id"]} の寸法線の {m["n"]}' for m in h.get("dim", []) if str(m["n"]) not in have]
    return miss_id, miss_num


def still(FF, V, end):
    """静止0.5秒超え・黒いコマ・止まって見える時間。本番の mp4 でも 30fps の下書きでも同じ線で見る（#427）"""
    ff = lambda vf: subprocess.run([FF, "-hide_banner", "-i", V, "-vf", vf, "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    e = ff("blackdetect=d=0.05:pix_th=0.03,freezedetect=n=0.0005:d=0.5"); R = {}
    R["静止0.5秒超え"] = {"ok": "freeze_start" not in e, "区間": re.findall(r"freeze_start: ([0-9.]+)", e)[:10]}
    R["黒いコマ"] = {"ok": "black_start" not in e}
    # 止まって見える時間（echris6/motion-video-kit の frozen-time・MIT）：上の freezedetect は「完全に同じ絵」しか拾わない。
    #   10fps・幅320の明るさの差の平均が 0.35 未満の所を「止まって見える」とし、1か所 0.6秒を超えたら落とす（最後のボタンの 2秒は除く・キットの quality-bar）
    yv = [float(x) for x in re.findall(r"YAVG=([0-9.]+(?:e[+-]?[0-9]+)?)", ff("fps=10,scale=320:-1,format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG"))]
    if not yv: sys.exit("止まり時間：明るさの差が1つも読めない（読まずに合格にしない）")
    runs, cur = [], None
    for i, y in enumerate(yv):
        tt = (i + 1) / 10
        if y < 0.35 and tt < end - 2.0: cur = cur or [tt, tt]; cur[1] = tt
        elif cur: runs.append(cur); cur = None
    if cur: runs.append(cur)
    long_ = [[round(a, 1), round(b + 0.1, 1)] for a, b in runs if b + 0.1 - a > 0.6]
    R["止まって見える時間"] = {"ok": not long_, "0.6秒を超えた所": long_, "合計秒": round(sum(b + 0.1 - a for a, b in runs), 1), "読んだ数": len(yv)}
    return R


def brand(PJ, png):
    """地の色と要の色は設計書の brand（商品ごと）。要の色は1コマ目の決めた箱 [x0,y0,x1,y1] の中で数える"""
    import numpy as np
    from PIL import Image
    im = np.array(Image.open(png).convert("RGB")).astype(int)
    BR = PJ.get("brand") or sys.exit("設計書に brand（ground・accent・accent_box）が無い")
    ground = im[60:120, 900:1040].reshape(-1, 3).mean(0); hexv = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)])
    x0, y0, x1, y1 = BR["accent_box"]; reg = im[y0:y1, x0:x1].reshape(-1, 3); acc = (np.abs(reg - hexv(BR["accent"])).max(1) <= 8).sum() if len(reg) else 0
    # 全画面の映像の型（board・#377）は「地の色」が無い：設計書の brand.ground が null の時は地の色を見ず、要の色だけ見る（画素数の下限は同じ）
    ground_ok = BR["ground"] is None or bool(np.abs(ground - hexv(BR["ground"])).max() <= 3)
    return {"描画されたブランド色": {"ok": bool(ground_ok and acc > 2000), "地（実測）": "#%02X%02X%02X" % tuple(int(round(v)) for v in ground), "地（設計）": BR["ground"], "要の色の画素数": int(acc)}}


def draft(pj, outdir):
    """下書き（draft.mp4）を見て draft_qc.json に残す。precheck.sh は、いまの設計書で合格した下書きが無ければ通さない（#427）"""
    P = json.load(open(pj, encoding="utf-8")); FF = os.environ["FFMPEG"]; V = f"{outdir}/draft.mp4"
    subprocess.run([FF, "-v", "error", "-y", "-i", V, "-frames:v", "1", f"{outdir}/draft0.png"], check=True)
    R = {**still(FF, V, json.load(open(f"{outdir}/timing.json"))["end"]), **brand(P, f"{outdir}/draft0.png")}
    json.dump({"sha": hashlib.sha256(open(pj, "rb").read()).hexdigest(), "ok": all(v["ok"] for v in R.values()), **R}, open(f"{outdir}/draft_qc.json", "w"), ensure_ascii=False)
    return R


def rims(P, imgdir):
    """並べる場面（lay）の写真の端に、元の画像の白いふちが残っていないか。隣の写真と高さがずれて見える（12/28 裏起毛スカートの1コマ目・約6px）"""
    import numpy as np
    from PIL import Image
    n, bad = 0, []
    for s in (P.get("kinetic") or {}).get("shots", []):
        for it in (s.get("lay") or {}).get("items", []):
            n += 1; im = np.asarray(Image.open(f"{imgdir}/{it['img']}").convert("RGB")).astype(int); x, y, w, h = it.get("box") or [0, 0, im.shape[1], im.shape[0]]
            a = im[y:y + h, x:x + w]; b = a.transpose(1, 0, 2)
            for side, c in (("上", a), ("下", a[::-1]), ("左", b), ("右", b[::-1])):
                for p in range(1, max(3, len(c) // 20) + 1):   # 端から5%まで：外側がほぼ白で、幅の95%以上がいっせいに変わる線＝ふち（商品の底は 0.81〜0.88 だった）
                    if c[:p].min(2).mean() > 235 and max((np.abs(c[q] - c[p - 1]).max(1) > 5).mean() for q in (p, p + 1)) > 0.95:
                        bad.append(f"{s['id']} {it['img']} の{side}に {p}px（box をその分だけ内側へ）"); break
    return {"ok": not bad, "ふち": bad, "見た写真": n}


def counts(P):
    """「11色」と言う動画で並べる写真（lay）と番号の札（tag.n）の数が、言った数と同じか。11色と言って9枚だった（12/31 ナイロントート・審査役が見つけた）。
    番号を付けた物は動画全体の「◯色」と、番号の無い並びはその場面の「◯色」とだけ比べる。一部だけ見せる時は、画面に「一部」か「ほか」と書く"""
    word = lambda b: re.sub(r"<[^>]+>", "", "\n".join(v for k, v in b.items() if isinstance(v, str) and k not in ("voice", "source", "kind")))
    said = lambda tx: {int(x) for x in re.findall(r"(\d+) ?(?:色|柄|COLORS)", tx)}
    SH = (P.get("kinetic") or {}).get("shots", []); whole = "\n".join(map(word, P["beats"]))
    num = {str(n) for s in SH for n in [(s.get("tag") or {}).get("n", "")] + [x.get("n", "") for x in (s.get("lay") or {}).get("items", [])] if str(n).isdigit()}   # 1つずつの札と、並べた写真の番号を合わせて数える
    see = [("番号の札", len(num), whole)]
    for s in SH:
        it = (s.get("lay") or {}).get("items", [])
        if any(x.get("n") for x in it): continue
        see.append((s["id"], len(it), "\n".join(word(b) for b in P["beats"] if s.get("says") and s["says"] in b.get("say", ""))))
    see = [x for x in see if x[1] > 2 and said(x[2]) and (x[0] == "番号の札" or len(num) not in said(x[2]))]   # 番号で全部を1つずつ見せる動画なら、予告に4枚だけ並べてよい（#454）
    bad = [f"{i}：言った数 {sorted(said(tx))}・見せた数 {g}" for i, g, tx in see if g not in said(tx) and not re.search("一部|ほか", tx)]
    return {"ok": not bad, "数が違う": bad, "見た並び": len(see)}


def named(P):
    """番号を付けて見せる物（3つ以上）は、店の色や柄の名前も1回は画面に出ているか（カットの tag.s か、並べた写真の s）。
    なぜ：ニット帽（12/31）とナイロントート（1/1）は「何番が好き？」と聞くのに、何番が何色か書いていなかった＝気に入っても楽天で選べない（改善係 1/1・#454 の決まりを機械に）"""
    got = {}
    for s in (P.get("kinetic") or {}).get("shots", []):
        for x in [s.get("tag") or {}] + (s.get("lay") or {}).get("items", []):
            if str(x.get("n", "")).isdigit(): got[str(x["n"])] = got.get(str(x["n"]), False) or bool(re.sub(r"<[^>]+>|\s", "", x.get("s") or ""))
    no = sorted((n for n, ok in got.items() if not ok), key=int)
    return {"ok": len(got) < 3 or not no, "名前の無い番号": no, "番号の数": len(got)}


def variety(P, rows):
    """直近の動画と同じ作りになっていないか（オーナー 12/31「毎回同じような構成では視聴者も飽きる」・#452）。rows＝docs/growth/patterns.csv（古い順）。この商品の行を先に足しておく。
    なぜ機械で見るか：「前の動画と変える」（#302）は文章の決まりだけで、13本続けて最後から2つ目あたりが評価とレビュー、7本続けて最後が問いかけになった"""
    K = P["product_key"]; me = next((r for r in rows if r["key"] == K), None)
    if not me: return {"ok": False, "行が無い": f"patterns.csv に {K} の行を足す"}
    old = rows[:rows.index(me)]; song = ((P.get("score") or {}).get("music") or {}).get("file"); bad = []
    look = {"serif": "明朝", "sans": "ゴシックの札"}.get((P.get("kinetic") or {}).get("look"), "語りの字幕")
    if me["見せ方"] != look: bad.append(f"表の見せ方 {me['見せ方']} と設計書の {look} が違う")
    if look == "明朝" and old and old[-1]["見せ方"] == "明朝": bad.append("無地に細い明朝が2本続く（2本に1本まで）")
    if me["終わり"] == "問い" and "問い" in [r["終わり"] for r in old[-2:]]: bad.append("最後の問いかけは3本に1本まで")
    if any(b.get("rating") for b in P["beats"]) != (me["構成"] == "証拠から"): bad.append("評価の場面は、評価を売り文句にする時（構成「証拠から」）だけ・その時は必ず")
    if me["曲"] != song: bad.append(f"表の曲 {me['曲']} と設計書の曲 {song} が違う")
    for k, n in (("構成", 3), ("曲", 3)):
        if me[k] in [r[k] for r in old[-n:]]: bad.append(f"{k}「{me[k]}」は直近{n}本で使った")
    for k in ("始まり", "証拠"):
        if len(old) > 1 and {r[k] for r in old[-2:]} == {me[k]}: bad.append(f"{k}「{me[k]}」が3本続く")
    return {"ok": not bad, "同じ": bad, "比べた本数": len(old)}


def size(P, W=1080, H=1920, G=12):
    """写真が画面に占める広さ。カットの平均が8割以上・最初の1カットは75%以上。
    なぜ：白い地に小さく並べたデニム（1/2）は平均37%で、オーナーに「画面も小さかった」と言われた。字やアプリの部品をよけるうちに写真が縮んでいた（#457）。
    手本にしたコート・ソファは100%"""
    got = {}
    for s in (P.get("kinetic") or {}).get("shots", []):
        it = (s.get("lay") or {}).get("items", []); z = max((s.get("cam") or {}).get("z") or [1])
        if not it:
            if s.get("plate"): got[s["id"]] = 1.0
            continue
        R = [(W/2 + (i["x"] - W/2 - i["w"]/2)*z, H/2 + (i["y"] - H/2 - i["w"]*i["box"][3]/i["box"][2]/2)*z, W/2 + (i["x"] - W/2 + i["w"]/2)*z, H/2 + (i["y"] - H/2 + i["w"]*i["box"][3]/i["box"][2]/2)*z) for i in it]
        pt = [(x, y) for x in range(G//2, W, G) for y in range(G//2, H, G)]
        got[s["id"]] = sum(any(a <= x <= c and b <= y <= d for a, b, c, d in R) for x, y in pt) / len(pt)
    if not got: return {"ok": False, "読めない": "写真のあるカットが1つも無い"}
    av = sum(got.values()) / len(got); first = next(iter(got.values()))
    return {"ok": av >= .8 and first >= .75, "平均": f"{av:.0%}", "最初": f"{first:.0%}", "小さいカット": {k: f"{v:.0%}" for k, v in got.items() if v < .6}, "直し方": "1枚を画面いっぱい（plate）にして、字を写真の上に置く。並べる場面は3つまで"}


def opening(P):
    """最初の1カット。キッチン（product_key が yt-）は実写の映像（plate.seq）：伸びた台所の動画16本は全部動きから始まっていた（#442）。
    服と小物は、商品の写真1枚を画面いっぱい（plate.img）：そう始めた6本は YouTube で 493〜1,076回（真ん中 約1,000）、
    並べた写真や借り物の映像で始めた6本は 86〜1,019回（真ん中 174）だった（2027-01-02・#459。原因と決まったわけではない）"""
    s = P["kinetic"]["shots"][0]; p = s.get("plate") or {}; yt = P["product_key"].startswith("yt-")
    return {"ok": bool(p.get("seq") if yt else p.get("img") and not s.get("lay")), "最初のカット": s["id"], "直し方": "手元の実写（plate.seq）にする" if yt else "商品の写真1枚を画面いっぱい（plate.img）にして、最初のコマからカメラを動かす"}


if __name__ == "__main__":
    if sys.argv[1] == "draft": R = draft(*sys.argv[2:4])
    else:
        P, TL, FA = (json.load(open(f, encoding="utf-8")) for f in sys.argv[1:4])
        C, R = cuts(P, TL); mi, mn = facts(P, FA)
        R["事実（出典）"] = {"ok": not mi and not mn, "出典の無い id": mi, "原文に無い数字": mn}
        R["並べる写真の白いふち"] = rims(P, os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "../img"))
        R["言った数と並べた数"] = counts(P)
        R["番号に店の名前がある"] = named(P)
        if P.get("template") == "lux": R["写真の大きさ"] = size(P)
        with open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[3])), "../../../../docs/growth/patterns.csv"), encoding="utf-8") as f: R["構成が続いていない"] = variety(P, list(csv.DictReader(f)))
        if P.get("template") == "lux": R["最初の1カット"] = opening(P)
        if (P.get("kinetic") or {}).get("native") and len(C) < 1: sys.exit("カットが1つも読めない（読まずに合格にしない）")
    for k, v in R.items(): print("ok" if v["ok"] else "NG", k, "" if v["ok"] else json.dumps({a: b for a, b in v.items() if a != "ok"}, ensure_ascii=False))
    sys.exit(0 if all(v["ok"] for v in R.values()) else 1)
