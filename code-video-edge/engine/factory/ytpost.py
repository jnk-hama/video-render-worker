#!/usr/bin/env python3
# YouTube ショートの題名と説明欄を、承認済みの説明文から作る（DECISIONS #445）。LLM を使わない・言葉は説明文とタグにある物だけ
#   python3 ytpost.py "<商品名>" < caption.txt      1行目＝題名、3行目から＝説明欄。作れない時は NG と書いて 1 で終わる
#   python3 ytpost.py --test
# 公式ヘルプ 12948449・12340300：動画を表す言葉を1〜2つに絞って題名と説明の両方に入れ、大事な言葉は題名の先頭へ、ブランド名は後ろへ
import re, sys
MAX = 100; LINK = "商品はこちら → @jmasselect のプロフィールのリンクから（楽天・アフィリエイトリンク）"
def make(cap, name):
    ls = [l.strip() for l in cap.strip().split("\n")]
    if not ls[0].startswith("#PR "): raise ValueError("先頭が #PR ではない")
    tags = [t for l in ls[1:] if l.startswith("#") for t in l.split() if t != "#楽天"]
    if not tags: raise ValueError("タグが無い")
    hook = ls[0][4:].strip()
    if hook.count("。") > 1: hook = hook[:hook.index("。") + 1]
    word = tags[0][1:]                                                                      # 1つ目のタグ＝商品の種類。つかみに同じ言葉があれば足さない
    head = "#PR " + ("" if word in hook else word + "｜") + hook
    scene = next((t for t in reversed(tags[1:]) if t[1:] not in head + name), "")           # 最後のタグ＝場面か季節
    for tail in ([name, scene], [name], []):                                               # 100字を超えたら、後ろから外す
        title = " ".join([head] + [t for t in tail if t] + ["#Shorts"])
        if len(title) <= MAX: break
    else: raise ValueError("題名が100字に収まらない")
    if ls.count("商品リンクはプロフィールから") != 1: raise ValueError("商品リンクの行が1つではない")
    text = "\n".join([head] + [LINK if l == "商品リンクはプロフィールから" else l for l in ls[1:]])
    if ls[0][4:].strip() != hook: text = text.replace(hook, ls[0][4:].strip(), 1)           # 説明欄では、つかみの続きの文も落とさない
    if re.search(r"[<>]", title + text): raise ValueError("< か > が混ざっている（YouTube が断る）")
    return title, text
def test():
    c = "#PR 冬もスカートを履きたい人へ。\n薄手です。\n\n商品リンクはプロフィールから\n#裏起毛スカート #シフォンスカート #冬コーデ #楽天\n\n音源: A by B（BY） jamendo"
    t, d = make(c, "HUG.U 裏起毛シフォンスカート")
    assert t == "#PR 裏起毛スカート｜冬もスカートを履きたい人へ。 HUG.U 裏起毛シフォンスカート #冬コーデ #Shorts", t
    assert d.startswith("#PR 裏起毛スカート｜冬も") and LINK in d and "#楽天" in d and "音源: A by B" in d and "商品リンクは" not in d
    t, d = make(c.replace("冬もスカートを履きたい人へ。", "裏起毛スカートの話。続きの文。"), "x"); assert t.startswith("#PR 裏起毛スカートの話。 x") and "続きの文" in d and "｜" not in t
    assert len(make(c, "あ" * 90)[0]) <= MAX and "あ" not in make(c, "あ" * 90)[0]
    for bad in (c[4:], c.replace("商品リンクは", "リンクは"), c.replace("薄手", "<b>"), "#PR " + "あ" * 120 + c[4:]):
        try: make(bad, "x")
        except ValueError: continue
        raise AssertionError("止まらない: " + bad[:20])
    print("ytpost ok")
if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]: test()
    else:
        try: print("\n\n".join(make(sys.stdin.read(), sys.argv[1].strip())))
        except (ValueError, IndexError) as e: sys.exit(f"NG {e}")
