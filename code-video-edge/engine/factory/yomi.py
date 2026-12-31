#!/usr/bin/env python3
# 声の読み違いを、描く前に見つける：python3 factory/yomi.py <assets.json> <声の置き場>   1つでも違えば exit 1（precheck.sh から呼ぶ・DECISIONS #447）
#   VOICEVOX が実際に使った読み（line<i>.kana.txt）を、別の辞書（SudachiPy・Apache-2.0）の読みと比べる。同じ道具で確かめても、同じ間違いを合格にするだけ
#   なぜ：「注ぎ口→そそぎこう」（公開済みのケトル）・「締め付け→しめずけ」（帽子）を、人も今までの点検も見落とした（12/30・過去125行で見つけた）
#   違った時：factory/readings.json に正しい読みを足して声を録り直す。辞書の方が違う時も、同じ所に足せば両方が揃う
#   数字とすぐ後ろの助数詞は比べない（読み方が何通りもある。数字そのものは prechecks.facts が見る）
import difflib, json, os, re, sys
from sudachipy import dictionary, tokenizer
HERE = os.path.dirname(os.path.abspath(__file__)); DIC = dictionary.Dictionary()
TK = (DIC.tokenizer if hasattr(DIC, "tokenizer") else DIC.create)()
VOWEL = {c: v for v, cs in {"ア": "アカサタナハマヤラワガザダバパャ", "イ": "イキシチニヒミリギジビピ", "ウ": "ウクスツヌフムユルグズブプュヴ", "エ": "エケセテネヘメレゲゼデベペェ", "オ": "オコソトノホモヨロゴゾドボポョ"}.items() for c in cs}


def norm(s, prev=""):
    """カタカナだけにして、伸ばす音の書き方を揃える（ひょうか＝ヒョオカ・れい＝レエ）。1文字ずつの置き換えなので長さは変わらない"""
    s = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s); s = re.sub(r"[^ァ-ヶー]", "", s.replace("スィ", "シ")); out = ""
    for c in s:
        c = {"ヅ": "ズ", "ヂ": "ジ", "ヲ": "オ", "ァ": "ア", "ィ": "イ", "ゥ": "ウ", "ェ": "エ", "ォ": "オ"}.get(c, c); v = VOWEL.get((prev + out)[-1:])
        out += v if v and (c == "ー" or (c, v) in (("ウ", "オ"), ("イ", "エ"))) else c
    return out


def expected(text):
    """(読み, 1文字ごとに（元の言葉, 比べない印）)"""
    out, own, num = "", [], False
    for m in TK.tokenize(text, tokenizer.Tokenizer.SplitMode.C):
        s, p = m.surface(), m.part_of_speech(); digit = bool(re.search(r"\d", s)); skip = digit or num and p[0] in ("名詞", "接尾辞")
        r = {"は": "ワ", "へ": "エ"}.get(s) if p[0] == "助詞" else None
        r = norm(r or re.sub("^イウ", "ユウ", m.reading_form()) if re.search(r"\w", s) else "", out); out += r; own += [(s, skip)] * len(r)
        num = digit or s == "." and num
    return out, own


def diff(text, kana):
    a, own = expected(text); c = norm(kana); bad = []
    for op, x, y, z, w in difflib.SequenceMatcher(None, a, c, False).get_opcodes():
        near = own[x:y] or own[max(0, x - 1):x + 1]
        if op != "equal" and not any(k for _, k in near): bad.append(f"「{'・'.join(dict.fromkeys(s for s, _ in near))}」 辞書は {a[max(0, x - 3):y + 2]}／声は {c[max(0, z - 3):w + 2]}")
    return bad


if __name__ == "__main__":
    if "lines" not in json.load(open(sys.argv[1])): print("ok 声なし（語りの行が無い）"); sys.exit()   # 曲の拍で切る動画（#454）。語りがあるのに書き忘れた時は、score_edge.py が声の数の違いで止める
    lines = [l["text"] for l in json.load(open(sys.argv[1]))["lines"]]; rd = {k: v for k, v in json.load(open(os.path.join(HERE, "readings.json"))).items() if k != "_"}; ng = 0
    if not lines: sys.exit("読みの点検：語りが1行も無い（読まずに合格にしない）")
    for i, t in enumerate(lines):
        for k, v in rd.items(): t = t.replace(k, v)
        for b in diff(t, open(os.path.join(sys.argv[2], f"line{i}.kana.txt")).read()): ng += 1; print(f"NG 読み {i}行目 {b}")
    print(f"読みの点検 {len(lines)}行・違い {ng}か所"); sys.exit(1 if ng else 0)
