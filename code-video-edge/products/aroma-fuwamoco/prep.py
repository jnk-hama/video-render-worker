#!/usr/bin/env python3
# aroma room ふわもこワンピースの下ごしらえ（#382 A：素材の良い商品・合成しない）：python3 prep.py <取った素材の置き場> <出力先 b3d/> [組]
#   販売ページの写真（1200px・字の帯つき）の字の無い範囲を、縦 9:16 に切って全画面に使う（約1.6〜2.5倍）。奥行きで動かす（画素の場所を動かすだけ・#343）。
#   切り抜きを別の映像に貼らない・人と商品を合成しない（#382・E-048）。服を着た人の写真は販売ページの物そのまま。
#   素材の順（assets.json）：asp6=アイボリーで襟を抱く人／asp7=ベッドで飲み物／asp8=台所の棚／asp9=カウンターでマグ／asp25=白い襟を顔まで引き上げる（字の帯の右側だけ）／
#                          asp21=ポケットに手／asp24=ネイビーとアイボリーの2人／asp26=2人でマグ／asp27=ウッドボタンの寄り
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1:3]; G = sys.argv[3] if len(sys.argv) > 3 else "base"; root = os.path.dirname(out.rstrip("/"))
img, fv, sb, dp = (os.path.join(root, d) for d in ("img", "fv", "sb", "dp"))
for d in (img, fv, sb, dp): os.makedirs(d, exist_ok=True)
try:
    import imageio_ffmpeg; FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception: FF = os.environ.get("FFMPEG", "ffmpeg")
A = lambda i: Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
if G != "base": sys.exit(f"組の名前が違う: {G}")
# 1) 縦 9:16 の範囲（元の画素・字の無い所・目で決めた）→ 1080×1920
SHOTS = {"hug": (6, (510, 0, 1180, 1191)), "bed": (7, (600, 700, 1061, 1520)), "counter": (9, (440, 232, 896, 1042)),
         "kitchen": (8, (105, 242, 544, 1022)), "collar": (25, (590, 110, 1065, 955)), "pocket": (21, (500, 262, 1100, 1329)),
         "pair": (24, (130, 320, 660, 1262)), "duo": (26, (240, 140, 836, 1200)), "button": (27, (130, 420, 557, 1180))}
for name, (i, bx) in SHOTS.items():
    A(i).crop(bx).save(os.path.join(sb, f"{name}.png"))
    d = np.asarray(Image.open(os.path.join(src, "depth", f"asp{i}.png"))).astype(np.float32)[bx[1]:bx[3], bx[0]:bx[2]]
    d = (d - d.min()) / max(1e-6, d.max() - d.min()); Image.fromarray((d * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(sb, f"{name}_d.png"))
# 2) カメラ（ここ1か所）：名前 → (写真, コマ数, u → zoom, dx, dy, ox, oy)。30コマ/秒・dolly 0.6（カメラごと近づく）
oc = lambda u: 1 - (1 - u) ** 3; ios = lambda u: 0.5 - 0.5 * math.cos(math.pi * u)
CAM = {"hug_in": ("hug", 100, lambda u: (1.00 + 0.10 * oc(u), 0.0, -0.01 * oc(u), 0.55, 0.35)),         # 襟を抱く顔へゆっくり寄る（約束）
       "button_in": ("button", 70, lambda u: (1.04 + 0.08 * ios(u), 0.01 - 0.02 * ios(u), 0.0, 0.4, 0.5)),    # 毛並みとボタンの上を横へ
       "counter_in": ("counter", 90, lambda u: (1.08 - 0.07 * oc(u), 0.0, 0.0, 0.5, 0.45)),                 # マグの人から引く
       "kitchen_in": ("kitchen", 110, lambda u: (1.00 + 0.09 * oc(u), 0.0, 0.01 * oc(u), 0.5, 0.35)),         # 棚へ手を伸ばす人へ寄る
       "collar_in": ("collar", 120, lambda u: (1.00 + 0.12 * oc(u), -0.01 * oc(u), 0.0, 0.6, 0.4)),          # 山場：立ち襟に顔を埋める所へゆっくり寄る
       "pocket_in": ("pocket", 90, lambda u: (1.08 - 0.07 * oc(u), 0.0, 0.0, 0.6, 0.6)),                   # ポケットの手から引く
       "duo_in": ("duo", 100, lambda u: (1.00 + 0.08 * oc(u), 0.01 * ios(u), 0.0, 0.5, 0.4)),
       "pair_in": ("pair", 90, lambda u: (1.06 - 0.06 * oc(u), 0.0, 0.0, 0.5, 0.45)),
       "bed_end": ("bed", 120, lambda u: (1.10 - 0.09 * oc(u), 0.0, 0.0, 0.5, 0.4))}                          # 終わり：ベッドでくつろぐ人から引く
ONLY = [s for s in os.environ.get("ONLY", "").split(",") if s]   # 直しの時は描き直す連番だけ（全部で約20分かかるため）
if ONLY: CAM = {k: v for k, v in CAM.items() if k in ONLY}
DOF = {"collar_in": lambda u: {"at": 0.8, "k": 3, "range": 0.6}, "button_in": lambda u: {"at": 0.75, "k": 3, "range": 0.6}}
jobs = {}
for name, (ph, n, cam) in CAM.items():
    jobs[name] = []
    for k in range(n):
        z, dx, dy, ox, oy = cam(k / (n - 1))
        jobs[name].append({"src": f"{ph}.png", "depth": f"{ph}_d.png", "w": 1080, "h": 1920, "zoom": round(z, 5), "dx": round(dx, 5), "dy": round(dy, 5),
                           "focus": 0.8, "dolly": 0.6, "ox": ox, "oy": oy, "out": f"{name}_{k:04d}.jpg", "dof": DOF[name](k / (n - 1)) if name in DOF else None})
jp = os.path.join(sb, "depth_jobs.json"); json.dump(jobs, open(jp, "w"))
subprocess.run([sys.executable, os.path.join("factory", "depthwarp.py"), jp, sb, dp], check=True)   # 作業場所の直下で動かす（factory/ がある所）
for name, (ph, n, _) in CAM.items():
    m = len([f for f in os.listdir(dp) if f.startswith(name + "_")])
    if m != n: sys.exit(f"奥行きの連番 {name} が足りない {m}/{n}")
# 3) 映像のコマ（開始秒・長さ）。30コマ/秒・1080×1920
CLIPS = {}   # 映像は重ねない（服の実写真の上に別の映像を足さない）
for k, (v, ss, dur) in CLIPS.items():
    subprocess.run([FF, "-v", "error", "-y", "-ss", str(ss), "-t", str(dur), "-i", os.path.join(src, v + ".mp4"),
                    "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920", "-q:v", "3", "-start_number", "0", os.path.join(fv, f"{k}_%04d.jpg")], check=True)
    n = len([f for f in os.listdir(fv) if f.startswith(k + "_")])
    if n < int(dur * 30) - 4: sys.exit(f"映像 {k} のコマが足りない {n}")
    print("clip", k, n)
g = np.random.default_rng(7).normal(128, 26, (512, 512)).clip(0, 255).astype(np.uint8)
Image.fromarray(g, "L").filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(img, "grain.png")); print("grain")
