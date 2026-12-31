#!/usr/bin/env python3
# IMC カシミヤ100% 大判ストール（声なし・曲の拍で切る）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d
#   販売ページの写真 15枚を img/a<番号>.jpg に置くだけ（元の画素のまま #068）。1枚目は紹介ページの商品写真にも使うので、字の無い平置き（a13）にしてある
import os, sys
from PIL import Image

src, out = sys.argv[1:3]; img = os.path.join(os.path.dirname(out.rstrip("/")), "img"); os.makedirs(img, exist_ok=True); N = [13, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15]
for i, n in enumerate(N): Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB").save(os.path.join(img, f"a{n}.jpg"), quality=95)
print(f"下ごしらえ ok：写真 {len(N)}枚")
