#!/usr/bin/env python3
# セサミ家具 シープボアソファ・映画のカメラの型（lux）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d
#   1) 販売ページの写真と奥行き → img/a<番号>.jpg・a<番号>_d.png（factory/lux_prep.py・写真は元の画素のまま #068）
#   2) 冒頭のキャンドル（Pexels 29931444・無料・商用可・30コマ/秒）：1〜5秒の 4秒を連番に → fv/candle_0000.jpg …
import os, subprocess, sys

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
here = os.path.dirname(os.path.abspath(__file__))
fac = next(p for p in ("factory/lux_prep.py", os.path.join(here, "..", "..", "engine", "factory", "lux_prep.py")) if os.path.exists(p))
subprocess.run([sys.executable, fac, src, root, "6", "15", "18", "22", "23", "27", "28", "29", "30"], check=True)
fv = os.path.join(root, "fv"); os.makedirs(fv, exist_ok=True)
import imageio_ffmpeg
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-ss", "1", "-t", "4", "-i", os.path.join(src, "vid0.mp4"), "-vf", "fps=30,scale=1080:1920",
                "-q:v", "3", "-start_number", "0", os.path.join(fv, "candle_%04d.jpg")], check=True)
n = len([f for f in os.listdir(fv) if f.startswith("candle_")])
if n < 120: sys.exit(f"キャンドルの連番が {n} コマ（120 必要）")
print("下ごしらえ ok：写真 9枚＋奥行き・キャンドル", n, "コマ")
