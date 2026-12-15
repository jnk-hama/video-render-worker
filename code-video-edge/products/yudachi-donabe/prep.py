#!/usr/bin/env python3
# 夕立窯 名入れ土鍋・映画のカメラの型（lux）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d [組の名前…]
#   1) 販売ページの写真と奥行き → img/a<番号>.jpg・a<番号>_d.png（factory/lux_prep.py・写真は元の画素のまま #068）
#   2) 12色のふた：色の名前（字）を外して 4×3 に並べ直す（写真は1枚ずつ元のまま・並びは販売ページの順）→ img/b_colors.jpg
#   3) 冒頭の雪（Pexels 19602962・無料・商用可・60コマ/秒）：2〜4秒の 2秒を 60コマ/秒のまま連番に → fv/snow_0000.jpg …（型は半分の速さで流す）
import os, subprocess, sys
from PIL import Image

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
here = os.path.dirname(os.path.abspath(__file__))
fac = next(p for p in ("factory/lux_prep.py", os.path.join(here, "..", "..", "engine", "factory", "lux_prep.py")) if os.path.exists(p))
subprocess.run([sys.executable, fac, src, root, "0", "2", "5", "7", "8", "11", "12", "13", "14", "16", "17"], check=True)
A = lambda i: Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
XS, YS, R = (137, 372, 612, 860, 1107, 1352), (995, 1297), 112
lids = [A(5).crop((x - R, y - R, x + R, y + R)) for y in YS for x in XS]
T, G = 2 * R, 22; grid = Image.new("RGB", (4 * T + 5 * G, 3 * T + 4 * G), "white")
for k, l in enumerate(lids): grid.paste(l, (G + (k % 4) * (T + G), G + (k // 4) * (T + G)))
grid.save(os.path.join(root, "img", "b_colors.jpg"), quality=93)
fv = os.path.join(root, "fv"); os.makedirs(fv, exist_ok=True)
import imageio_ffmpeg
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-ss", "2", "-t", "2", "-i", os.path.join(src, "vid0.mp4"), "-vf", "fps=60,scale=1080:1920",
                "-q:v", "3", "-start_number", "0", os.path.join(fv, "snow_%04d.jpg")], check=True)
n = len([f for f in os.listdir(fv) if f.startswith("snow_")])
if n < 120: sys.exit(f"雪の連番が {n} コマ（120 必要）")
print("下ごしらえ ok：写真 11枚＋奥行き・12色・雪", n, "コマ")
