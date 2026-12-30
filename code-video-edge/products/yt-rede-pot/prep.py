#!/usr/bin/env python3
# Re・De Pot 電気圧力鍋（見せ方 look:"serif"＋手元の実写）の下ごしらえ：python3 prep.py <取った素材の置き場> <商品の置き場>/b3d
#   1) 販売ページの写真 10枚を img/a<番号>.jpg に置くだけ（元の画素のまま #068）
#   2) 手元の実写（Pexels・無料・商用可・商品は写っていない）を 30コマ/秒の連番に（ほかの場面に合わせて少し明るく。商品の写真には掛けない） → fv/<名前>_0000.jpg …
import os, subprocess, sys
from PIL import Image
import imageio_ffmpeg

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/")); img, fv = os.path.join(root, "img"), os.path.join(root, "fv"); os.makedirs(img, exist_ok=True); os.makedirs(fv, exist_ok=True)
for i in range(10): Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB").save(os.path.join(img, f"a{i}.jpg"), quality=95)
CLIPS = [('stir', 0, 0.4, 90, '', 1.12), ('tea', 1, 5.4, 75, '', 1.05)]   # (名前, 取った映像の番号, 始まりの秒, コマ数, 寄る切り取り, 明るさ)
for name, k, ss, n, near, g in CLIPS:
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-ss", str(ss), "-i", os.path.join(src, f"vid{k}.mp4"), "-frames:v", str(n), "-vf", near + "fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,eq=gamma=%g:saturation=1.05" % g,
                    "-q:v", "3", "-start_number", "0", os.path.join(fv, name + "_%04d.jpg")], check=True)
    got = len([f for f in os.listdir(fv) if f.startswith(name + "_")])
    if got < n: sys.exit(f"{name} の連番が {got} コマ（{n} 必要）")
print("下ごしらえ ok：写真 10枚・実写", len(CLIPS), "本")
