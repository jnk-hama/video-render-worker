#!/usr/bin/env python3
# EMU Stinger Micro（ムートンのショートブーツ）・映画のカメラの型（lux）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d
#   販売ページの写真と奥行き → img/a<番号>.jpg・a<番号>_d.png（factory/lux_prep.py・写真は元の画素のまま #068）。冒頭の実写の映像は使わない（商品の写真から入る）
import os, subprocess, sys

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
here = os.path.dirname(os.path.abspath(__file__))
fac = next(p for p in ("factory/lux_prep.py", os.path.join(here, "..", "..", "engine", "factory", "lux_prep.py")) if os.path.exists(p))
subprocess.run([sys.executable, fac, src, root] + [str(i) for i in range(9)], check=True)
n = len([f for f in os.listdir(os.path.join(root, "img")) if f.endswith("_d.png")])
if n < 9: sys.exit(f"奥行きのある写真が {n} 枚（9 必要）")
print("下ごしらえ ok：写真 9枚＋奥行き")
