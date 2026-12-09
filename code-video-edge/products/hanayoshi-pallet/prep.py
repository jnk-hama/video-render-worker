#!/usr/bin/env python3
# 花由 プリザーブドフラワー パレットの下ごしらえ（native・#392・12/9 定期の制作）：python3 prep.py <取った素材の置き場> <出力先 b3d/>
#   販売ページの写真（750〜1080 幅）には上下に字がある＝字の無い範囲だけを切る（字を写さない・描き変えない #068）。
#   全部「写真を画面の上から大きく敷く」形（#392）で使う＝ここでは切るだけ。奥行きの連番は作らない（全画面に出せる大きさの写真が無い）
#   素材の順（assets.json）：asp6=贈る場面の写真の並び／asp11=クリアケースとリボン／asp15=19色の並び／asp22=春の小鳥／
#   asp23=クリスマス／asp24=冬のお家2つ／asp25=コーラルハウス（赤）／asp27=グリーンハウス（白）
import os, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
img = os.path.join(root, "img"); os.makedirs(img, exist_ok=True)
A = lambda i: Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
CROPS = {"b_xmas": (23, (255, 84, 750, 640)), "b_xmas2": (23, (0, 1805, 750, 2120)), "b_houses": (24, (0, 110, 1080, 650)),
         "b_coral": (25, (0, 1280, 750, 1685)), "b_green": (27, (0, 1280, 750, 1685)), "b_colors": (15, (0, 115, 750, 640)),
         "b_case": (11, (0, 62, 750, 335)), "b_spring": (22, (160, 110, 920, 860)), "b_scene": (6, (0, 0, 1080, 720)),
         "b_coral_top": (25, (260, 86, 750, 650)), "b_green_top": (27, (260, 86, 750, 650))}
for name, (i, bx) in CROPS.items(): A(i).crop(bx).save(os.path.join(img, f"{name}.jpg"), quality=93)
g = np.random.default_rng(7).normal(128, 26, (512, 512)).clip(0, 255).astype(np.uint8)
Image.fromarray(g, "L").filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(img, "grain.png")); print("grain")
