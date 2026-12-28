#!/usr/bin/env python3
# HUG.U 裏起毛シフォンスカート（見せ方 look:"serif"）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d
#   販売ページの写真 17枚を img/a<番号>.jpg に置くだけ（元の画素のまま #068）。奥行きは使わない（写真全体にピント＝手本の見え方）
import os, sys
from PIL import Image

src, out = sys.argv[1:3]; img = os.path.join(os.path.dirname(out.rstrip("/")), "img"); os.makedirs(img, exist_ok=True)
for i in range(17): Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB").save(os.path.join(img, f"a{i}.jpg"), quality=95)
print("下ごしらえ ok：写真 17枚")
