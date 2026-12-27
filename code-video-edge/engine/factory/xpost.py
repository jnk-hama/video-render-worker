#!/usr/bin/env python3
# X 用の投稿文：LINE で承認された説明文（tiktok_posts.caption）を、言葉を変えずに 280 字へ縮める（DECISIONS #434）。LLM を使わない
#   python3 xpost.py < caption.txt      投稿係が使う。作れない時は何も出さず 1 で終わる
#   python3 xpost.py --test
# リンクは入れない（vidIQ は リンクなし 5 クレジット・あり 40）。@ も入れない（X の @jmasselect は別の人かもしれない）
import re, sys, unicodedata
MAX = 280; LINK = "商品はプロフィールのリンクから（楽天）"
xlen = lambda s: sum(2 if unicodedata.east_asian_width(c) in "WFA" else 1 for c in s)   # X の数え方（全角 2・半角 1）。URL は入れないので数えない
def make(cap):
    ls = [l.strip() for l in cap.strip().split("\n")]
    if not ls[0].startswith("#PR "): raise ValueError("先頭が #PR ではない")
    credit = [l for l in ls if l.startswith("音源")]                                      # CC BY の作者名は必ず残す
    tags = [t for l in ls[1:] if l.startswith("#") for t in l.split() if t != "#楽天"][:2]
    body, i = [], 1
    while i < len(ls) and ls[i] and not ls[i].startswith(("#", "商品リンク", "音源")):     # 「※」の行は、すぐ上の言葉の条件＝ひとまとめ（条件だけ落とさない）
        if ls[i].startswith("※") and body: body[-1] += "\n" + ls[i]
        else: body.append(ls[i])
        i += 1
    ask = body.pop() if body and re.search(r"[？?]$", body[-1]) else None                  # 最後の質問は先に席を取る
    tail = [LINK, " ".join(tags)] + credit
    build = lambda k: "\n".join([ls[0]] + body[:k] + ([ask] if ask else []) + [""] + [t for t in tail if t])
    for k in range(len(body), -1, -1):
        if xlen(build(k)) <= MAX: s = build(k); break
    else: raise ValueError("280字に収まらない")
    if re.search(r"https?://|www\.|@", s): raise ValueError("リンクか @ が混ざっている")
    return s
def test():
    c = "#PR 冬のブーツ、脱ぎ履きが面倒な人へ。\nEMUのショートブーツは、丈が短めで足元すっきり。中はオーストラリア産のシープスキンです。\n急な雨にも撥水加工\n※防水ではありません\n長い行" + "あ" * 60 + "\n何色にしますか？\n\n商品リンクはプロフィールから\n#冬ブーツ #ムートンブーツ #冬コーデ #楽天\n\n音源: Les épaules légères by Ehma（BY） jamendo"
    s = make(c); assert s.startswith("#PR ") and xlen(s) <= 280 and "Ehma" in s and "何色にしますか？" in s and LINK in s and "#楽天" not in s
    assert ("急な雨" in s) == ("防水ではありません" in s) and "ああ" not in s
    for bad in ("広告 つかみ\n本文", "#PR " + "あ" * 200, "#PR つかみ\nhttps://example.com を見て"):
        try: make(bad)
        except ValueError: continue
        raise AssertionError("止まらない: " + bad[:20])
    print("xpost ok")
if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]: test()
    else:
        try: print(make(sys.stdin.read()))
        except ValueError as e: sys.exit(f"NG {e}")
