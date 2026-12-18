#!/usr/bin/env python3
# 作る前の「ルールカード」の検査：python3 factory/card.py <product.json> <facts.json>
#   なぜ：オーナーが共有した資料（AI Trading Desk 04「戦略ラボ」2026-12-18）の「1行で説明できないアイデアは、試す前に落とす」を動画に当てた。
#   商品ごとに「誰が・どんな場面で困り・ページのどの事実（F#）で答えるか」を1文で書けなければ、描く前に止める（描いてから気づくと約20分むだ）。
#   AI が考え、コードが測る：ここは文の良し悪しは見ない。形（全部ある・事実の番号が実在・1文・長すぎない）だけを決まった順で見る。
import json, re, sys

pj, fj = sys.argv[1], sys.argv[2]
P = json.load(open(pj)); F = json.load(open(fj))
ids = {c["id"] for c in F.get("claims", [])}
card = P.get("card")
bad = []
if not isinstance(card, dict):
    bad.append("product.json に card が無い（who・pain・fact・sentence）")
else:
    for k in ("who", "pain", "fact", "sentence"):
        if not isinstance(card.get(k), str) or not card[k].strip():
            bad.append(f"card.{k} が空")
    if card.get("fact") and card["fact"] not in ids:
        bad.append(f"card.fact {card['fact']} が facts.json に無い（書いていない事実で答えない）")
    s = card.get("sentence", "")
    if len(re.findall(r"[。！？!?]", s.rstrip("。！？!?"))) > 0:
        bad.append("card.sentence が2文以上（1文で言えない物は作らない）")
    if len(s) > 60:
        bad.append(f"card.sentence が長い（{len(s)}字・60字まで）")
print(json.dumps({"ok": not bad, "card": card, "NG": bad}, ensure_ascii=False))
sys.exit(1 if bad else 0)
