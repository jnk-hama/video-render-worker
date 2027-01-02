#!/usr/bin/env python3
"""点検の点検：小さな正しい設計書は通り、わざと1か所ずつ壊した物は、狙った点検がその場所を挙げて落ちるか（数秒・描かない）。
  なぜ：何も読まずに「ok」を出す点検は、合格と見分けがつかない（E-021・12/31 は数の点検が番号の札を読めていなかった）。考え方は kajisho5/ffmpeg-skill（MIT）の prove：わざと傷めた物をもう一度読ませる。コードは写していない
  python3 factory/test_prechecks.py   1つでも見逃すか、正しい物を落としたら exit 1。FFMPEG があれば、止まった画面と黒いコマも試す"""
import copy, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import prechecks as q

lay = lambda n, num: {"items": [{"img": "a.png", **({"n": str(i + 1)} if num else {})} for i in range(n)]}
P = {"product_key": "yt-test", "beats": [{"kind": "S1", "source": "F1", "say": "持ち手は、本革。", "sub": "<b style='font-size:99px'>約280g</b>"}, {"kind": "S2", "source": "F2", "voice": "line3.mp3", "say": "色は、5色。何番が好き？", "sub": "全5色"}],
     "kinetic": {"native": True, "shots": [{"id": "a", "says": "持ち手は", "plate": {"seq": "x"}}, {"id": "b", "at": ["ev", "k"], "says": "本革"}, {"id": "c", "at": ["t0", "S2"], "says": "色は", "lay": lay(5, True)}]}}
TL = {"scenes": [{"id": "S1", "t0": 0.0, "t1": 2.0}, {"id": "S2", "t0": 2.0, "t1": 5.0}], "events": [{"id": "k", "t": 1.0}]}
FA = {"claims": [{"id": "F1", "text": "本体 約280g"}, {"id": "F2", "text": "5色"}]}
bad = []


def case(name, run, hit, ok=False):
    """run() が返す結果が ok か。壊した物は、落ちた上で hit（挙げるべき場所）も書かれていること"""
    r = run(); good = r["ok"] if ok else (not r["ok"] and hit in str(r))
    print("ok" if good else "NG", name); good or bad.append(f"{name} → {r}")


def edit(f):
    p = copy.deepcopy(P); f(p, p["kinetic"]["shots"], p["beats"]); return p


def fact(p):
    i, n = q.facts(p, FA); return {"ok": not i and not n, "id": i, "数字": n}


def tags(n, skip=()):   # 番号の札で1枚ずつ見せる形（別の場面で数を言う）
    return edit(lambda p, s, b: s.__setitem__(slice(2, 3), [{"id": f"t{i}", "says": "いち", "tag": {"n": str(i + 1)}} for i in range(n) if i not in skip]))


cut = lambda p, k, tl=TL: q.cuts(p, tl)[1][k]
case("正しい設計書：カット", lambda: cut(P, "カットは語りか言葉の頭"), "", True); case("正しい設計書：絵と語り", lambda: cut(P, "絵と語りの組"), "", True)
case("正しい設計書：事実", lambda: fact(P), "", True); case("正しい設計書：数", lambda: q.counts(P), "", True); case("正しい設計書：最初の1コマ", lambda: q.opening(P), "", True)
case("カットが言葉の途中", lambda: cut(edit(lambda p, s, b: s[1].update(at=1.5)), "カットは語りか言葉の頭"), "1.5")
case("映る物と語りが違う", lambda: cut(edit(lambda p, s, b: s[1].update(says="布製")), "絵と語りの組"), "布製")
case("根拠に無い数字", lambda: fact(edit(lambda p, s, b: b[0].update(sub="約290g"))), "290"); case("数字の一部だけ同じ（28 と 280）", lambda: fact(edit(lambda p, s, b: b[0].update(sub="約28g"))), "28"); case("出典の番号と同じ数字", lambda: fact(edit(lambda p, s, b: b[0].update(sub="2つ"))), "2つ"); case("寸法線に根拠に無い数字", lambda: fact(edit(lambda p, s, b: s[1].update(dim=[{"n": 39}]))), "寸法線の 39"); case("無い出典の番号", lambda: fact(edit(lambda p, s, b: b[0].update(source="F9"))), "F9")
case("5色と言って4枚", lambda: q.counts(edit(lambda p, s, b: s[2].update(lay=lay(4, True)))), "見せた数 4"); case("5色と言って4枚（番号なし）", lambda: q.counts(edit(lambda p, s, b: s[2].update(lay=lay(4, False)))), "見せた数 4")
case("番号の札が1つ足りない", lambda: q.counts(tags(5, (3,))), "番号の札"); case("番号の札がそろう", lambda: q.counts(tags(5)), "", True)
case("番号を札と並びに分けて5つ", lambda: q.counts(edit(lambda p, s, b: (s[1].update(tag={"n": "4"}), s[0].update(tag={"n": "5"}), s[2].update(lay=lay(3, True))))), "", True)
case("全部は番号で見せて、予告は3枚", lambda: q.counts(edit(lambda p, s, b: (b[0].update(sub="全5色"), s[0].update(lay=lay(3, False)), s[2].update(lay=lay(5, True))))), "", True); case("番号が4つで、予告は3枚", lambda: q.counts(edit(lambda p, s, b: (b[0].update(sub="全5色"), s[0].update(lay=lay(3, False)), s[2].update(lay=lay(4, True))))), "見せた数 4")
NM = lambda *names: edit(lambda p, s, b: s.__setitem__(slice(2, 3), [{"id": f"t{i}", "says": "いち", "tag": {"n": str(i + 1), "s": x}} for i, x in enumerate(names)]))
case("番号に名前が無い", lambda: q.named(tags(5)), "'5'"); case("1つだけ名前が無い（字の飾りだけ）", lambda: q.named(NM("赤", "<b> </b>", "青")), "'2'"); case("番号に名前がある", lambda: q.named(NM("赤", "黒", "青")), "", True)
case("並べた写真だけ番号・名前は前のカット", lambda: q.named(edit(lambda p, s, b: (s[0].update(tag={"n": "1", "s": "赤"}), s[1].update(tag={"n": "2", "s": "青"}), s[2].update(lay={"items": [{"n": 1}, {"n": 2}, {"n": 3}]})))), "'3'"); case("番号の無い並び", lambda: q.named(edit(lambda p, s, b: s[2].update(lay=lay(5, False)))), "", True)
SZ = lambda *ws: {"kinetic": {"shots": [{"id": f"c{i}", "plate": {"img": "a"}} if w is None else {"id": f"c{i}", "lay": {"items": [{"box": [0, 0, 9, 16], "x": 540, "y": 960, "w": w}]}} for i, w in enumerate(ws)]}}
case("全部が画面いっぱい", lambda: q.size(SZ(None, None, None)), "", True); case("並べる場面が1つだけ小さい", lambda: q.size(SZ(None, None, None, None, 400)), "", True)
case("小さい写真ばかり", lambda: q.size(SZ(None, 500, 500, 500)), "c1"); case("最初の1カットが小さい", lambda: q.size(SZ(600, *[None] * 9)), "31%"); case("写真のカットが無い", lambda: q.size(SZ()), "読めない")
case("一部と書いてある", lambda: q.counts(edit(lambda p, s, b: (s[2].update(lay=lay(3, True)), b[1].update(sub="全5色の一部")))), "", True)
case("キッチンの頭が写真", lambda: q.opening(edit(lambda p, s, b: s[0].update(plate={"img": "a.png"}))), "a")
FU = lambda **c: edit(lambda p, s, b: (p.update(product_key="fuku"), s[0].pop("plate"), s[0].update(c)))
case("服の頭が商品の写真", lambda: q.opening(FU(plate={"img": "a.png"})), "", True); case("服の頭が借り物の映像", lambda: q.opening(FU(plate={"seq": "x"})), "商品の写真"); case("服の頭が並べた写真", lambda: q.opening(FU(lay=lay(2, False))), "商品の写真")
row = lambda k, v, look="語りの字幕": dict(zip(("key", "構成", "始まり", "証拠", "終わり", "曲", "見せ方"), (k, *v, look)))   # 直近の動画と同じ作り（#452・#453）
PV = edit(lambda p, s, b: p.update(score={"music": {"file": "m"}})); OLD = [row("p1", "abcdx"), row("p2", "efghy"), row("p3", "ijklz")]; ME = row("yt-test", "nabcm"); QA = lambda *e: [row(f"p{i}", (f"{i}", f"{i}", f"{i}", x, f"{i}")) for i, x in enumerate(e)]
SERIF = edit(lambda p, s, b: (p.update(score={"music": {"file": "m"}}), p["kinetic"].update(look="serif"))); RATE = edit(lambda p, s, b: (p.update(score={"music": {"file": "m"}}), b[1].update(rating="4.6")))
case("構成が変わっている", lambda: q.variety(PV, OLD + [ME]), "", True); case("表に行が無い", lambda: q.variety(PV, OLD), "行が無い")
case("構成が3本前と同じ", lambda: q.variety(PV, OLD + [row("yt-test", "aopqm")]), "構成「a」"); case("曲が3本前と同じ", lambda: q.variety(edit(lambda p, s, b: p.update(score={"music": {"file": "x"}})), OLD + [row("yt-test", "nopqx")]), "曲「x」")
case("始まりが3本続く", lambda: q.variety(PV, [row("p1", "a困cdx"), row("p2", "e困ghy"), row("yt-test", "n困pqm")]), "始まり「困」")
case("問いかけが2本前にもある", lambda: q.variety(PV, QA("問い", "答え") + [row("yt-test", ("n", "o", "p", "問い", "m"))]), "問いかけは3本に1本"); case("問いかけが3本ぶり", lambda: q.variety(PV, QA("問い", "答え", "注意") + [row("yt-test", ("n", "o", "p", "問い", "m"))]), "", True)
case("明朝が2本続く", lambda: q.variety(SERIF, [row("p1", "abcdx", "明朝"), row("yt-test", "nopqm", "明朝")]), "明朝が2本"); case("明朝が1本おき", lambda: q.variety(SERIF, OLD + [row("yt-test", "nopqm", "明朝")]), "", True)
case("売り文句でないのに評価", lambda: q.variety(RATE, OLD + [ME]), "評価の場面"); case("評価が売り文句", lambda: q.variety(RATE, OLD + [row("yt-test", ("証拠から", "a", "b", "c", "m"))]), "", True)
with tempfile.TemporaryDirectory() as d:
    im = np.random.default_rng(1).integers(40, 160, (200, 200, 3), dtype=np.uint8); Image.fromarray(im).save(f"{d}/a.png"); case("ふちの無い写真", lambda: q.rims(P, d), "", True)
    for side, cutx in (("上", np.s_[:4]), ("下", np.s_[-4:]), ("左", np.s_[:, :4]), ("右", np.s_[:, -4:])):
        w = im.copy(); w[cutx] = 255; Image.fromarray(w).save(f"{d}/a.png"); case(f"写真の{side}に白いふち", lambda: q.rims(P, d), f"の{side}に")
    FF = os.environ.get("FFMPEG")
    if FF:
        def film(vf): subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x568:r=30:d=6", "-vf", vf, "-pix_fmt", "yuv420p", f"{d}/v.mp4"], check=True); return q.still(FF, f"{d}/v.mp4", 6.0)
        case("動き続ける動画", lambda: {"ok": all(v["ok"] for v in film("null").values())}, "", True)
        case("1秒止まる動画", lambda: film("loop=loop=30:size=1:start=60,trim=duration=6")["静止0.5秒超え"], "1.9"); case("黒いコマ", lambda: film("drawbox=c=black:t=fill:enable='between(t,2,2.2)'")["黒いコマ"], "")
    else: print("--", "動画の点検は試していない（FFMPEG が無い）")
if bad: print("点検が見逃す・誤って落とす：", *bad, sep="\n  "); sys.exit(1)
