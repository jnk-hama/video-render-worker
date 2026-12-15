#!/usr/bin/env python3
# 映画のカメラの型（lux）の下ごしらえ：販売ページの写真と、その奥行き（Depth Anything V2・16bit）を、型が読む形にそろえる。
#   python3 factory/lux_prep.py <取った素材の置き場（asp*.jpg と depth/asp*.png）> <商品の置き場 stage/p/<key>> [番号 …]
#   出力：img/a<番号>.jpg（元の画素のまま・描き変えない #068）と img/a<番号>_d.png（近い=白・8bit・1〜99% で伸ばして少しぼかす）
#   なぜ少しぼかすか：奥行きの段差がそのまま視差になると、物の縁が裂けて見える（2〜3px で十分・描く側で 6回解く）
import os, sys
import numpy as np
from PIL import Image, ImageFilter

src, dst = sys.argv[1], sys.argv[2]
ids = sys.argv[3:] or sorted(f[3:-4] for f in os.listdir(src) if f.startswith("asp") and f.endswith(".jpg"))
os.makedirs(os.path.join(dst, "img"), exist_ok=True)
for i in ids:
    im = Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
    im.save(os.path.join(dst, "img", f"a{i}.jpg"), quality=95)
    dp = os.path.join(src, "depth", f"asp{i}.png")
    if not os.path.exists(dp):
        print(f"a{i}: 奥行き無し（平らな写真として使う）"); continue
    d = np.asarray(Image.open(dp)).astype(np.float32)
    lo, hi = np.percentile(d, 1), np.percentile(d, 99)
    d = np.clip((d - lo) / max(1e-6, hi - lo), 0, 1)
    dm = Image.fromarray((d * 255).astype(np.uint8), "L").resize(im.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(2.5))
    dm.save(os.path.join(dst, "img", f"a{i}_d.png"))
    print(f"a{i}: {im.size} 奥行き {lo:.0f}〜{hi:.0f}")
