#!/usr/bin/env python3
# TikTok・YouTube・X の文を、承認済みの説明文から作る（DECISIONS #445）。LLM を使わない・言葉は説明文とタグにある物だけ
#   python3 snspost.py tiktok  < caption.txt              本文だけ
#   python3 snspost.py x       < caption.txt              本文だけ（280字に縮めるのは xpost.py）
#   python3 snspost.py youtube "<商品名>" < caption.txt     1行目＝題名、3行目から＝説明欄
#   python3 snspost.py --test                            作れない時は NG と書いて 1 で終わる
# 検索される言葉（1つ目のタグ＝商品の種類）を、先頭の #PR のすぐ後ろへ。つかみに同じ言葉があれば足さない。根拠は公式：
#   YouTube ヘルプ 12948449・12340300（主な言葉1〜2つを題名と説明に・大事な言葉は先頭）／TikTok Creator Academy（検索は打った言葉との合い方で並ぶ・関係ない言葉は逆効果）／X ヘルプ top-search-results-faqs（文に入っている言葉で見る）
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xpost
LINK = "商品リンクはプロフィールから"; YT = "商品はこちら → @jmasselect のプロフィールのリンクから（楽天・アフィリエイトリンク）"
def head(cap):
    ls = [l.strip() for l in cap.strip().split("\n")]
    if not ls[0].startswith("#PR "): raise ValueError("先頭が #PR ではない")
    if ls.count(LINK) != 1: raise ValueError("商品リンクの行が1つではない")
    tags = [t for l in ls[1:] if l.startswith("#") for t in l.split() if t != "#楽天"]
    if not tags: raise ValueError("タグが無い")
    first = ls[0][4:].strip(); word = tags[0][1:]
    return "" if word in first else word + "｜", first, ls[1:], tags
def tiktok(cap):   # 外の店へ買いに行かせる行と #楽天 は外す（#425）
    w, first, rest, _ = head(cap)
    out = ["#PR " + w + first] + [" ".join(t for t in l.split(" ") if t != "#楽天") if l.startswith("#") else l for l in rest if l != LINK]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))
def x(cap):
    w, first, rest, _ = head(cap)
    plain = xpost.make(cap)                                                                 # 足したせいで説明の行が落ちるなら足さない（言葉はタグにも入っている）
    try: more = xpost.make("\n".join(["#PR " + w + first] + rest))
    except ValueError: return plain
    return more if more.count("\n") == plain.count("\n") else plain
def youtube(cap, name):
    w, first, rest, tags = head(cap)
    hook = first[:first.index("。") + 1] if first.count("。") > 1 else first
    top = "#PR " + w + hook
    scene = next((t for t in reversed(tags[1:]) if t[1:] not in top + name), "")            # 最後のタグ＝場面か季節
    for tail in ([name, scene], [name], []):                                               # 100字を超えたら、後ろから外す
        title = " ".join([top] + [t for t in tail if t] + ["#Shorts"])
        if len(title) <= 100: break
    else: raise ValueError("題名が100字に収まらない")
    text = "\n".join(["#PR " + w + first] + [YT if l == LINK else l for l in rest])
    if re.search(r"[<>]", title + text): raise ValueError("< か > が混ざっている（YouTube が断る）")
    return title + "\n\n" + text
def test():
    c = "#PR 冬もスカートを履きたい人へ。\n薄手です。\n\n商品リンクはプロフィールから\n#裏起毛スカート #シフォンスカート #冬コーデ #楽天\n\n音源: A by B（BY） jamendo"
    n = "HUG.U 裏起毛シフォンスカート"; top = "#PR 裏起毛スカート｜冬もスカートを履きたい人へ。"
    y = youtube(c, n); assert y.startswith(top + " " + n + " #冬コーデ #Shorts\n\n" + top + "\n薄手です。") and YT in y and "音源: A by B" in y and LINK not in y, y
    assert tiktok(c) == top + "\n薄手です。\n\n#裏起毛スカート #シフォンスカート #冬コーデ\n\n音源: A by B（BY） jamendo", tiktok(c)
    assert x(c).startswith(top + "\n薄手です。") and xpost.xlen(x(c)) <= 280 and "音源" in x(c) and "@" not in x(c)
    long = c.replace("薄手です。", "あ" * 70); assert "あ" * 70 in x(long) and "｜" not in x(long)   # 説明の行を落とさない
    d = c.replace("冬もスカートを履きたい人へ。", "裏起毛スカートの話。続きの文。")   # 同じ言葉を2回書かない・題名だけ最初の文に
    y = youtube(d, "x"); assert y.startswith("#PR 裏起毛スカートの話。 x #冬コーデ") and "続きの文。" in y and "｜" not in y + tiktok(d) + x(d)
    assert youtube(c, "あ" * 90).split("\n")[0] == top + " #Shorts"
    for f in (tiktok, x, lambda s: youtube(s, "x")):
        for bad in (c[4:], c.replace("商品リンクは", "リンクは"), re.sub(r"(?m)^#裏.*$", "", c)):
            try: f(bad)
            except ValueError: continue
            raise AssertionError("止まらない: " + bad[:20])
    print("snspost ok")
if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--test"]: test()
    elif a in (["tiktok"], ["x"]) or (len(a) == 2 and a[0] == "youtube" and a[1].strip()):
        try: print({"tiktok": tiktok, "x": x, "youtube": youtube}[a[0]](sys.stdin.read(), *[v.strip() for v in a[1:]]))
        except ValueError as e: sys.exit(f"NG {e}")
    else: sys.exit("NG 使い方：snspost.py tiktok|x|youtube <商品名>")
