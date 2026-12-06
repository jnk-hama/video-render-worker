#!/usr/bin/env python3
# ±0 電動ブラシの下ごしらえ（native・#384 #385・12/6 定期の制作）：python3 prep.py <取った素材の置き場> <出力先 b3d/>
#   全画面に出せる大きさ（長辺 1920）の写真は2枚だけ（asp0・asp7）＝この2枚は縦 9:16 に切って奥行きで動かす。
#   残り（1200×600 前後）を縦に伸ばすと 3倍でぼやける → 帯（横幅いっぱい・拡大 1.3倍まで）にして、背景は同じ写真を大きくぼかして敷く（型の far.img）。
#   素材の順（assets.json）：asp0=浴室の床に押し付ける手（広い）／asp7=タイルを泡で洗う手（寄り）／asp8=泡の中のブラシ／asp6=浴槽のへり（ブラウングレー）／
#   asp9=窓のサッシ（すきまブラシ）／asp12=床（ブラウングレー）／asp11=流しの焦げ／asp21=水をかける（上の写真）／asp1=両手で持つ／asp4=タイルの台の本体／asp3=台所の本体
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
img, sb, dp = (os.path.join(root, d) for d in ("img", "sb", "dp"))
for d in (img, sb, dp): os.makedirs(d, exist_ok=True)
A = lambda i: Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
# 1) 全画面（縦 9:16・元の画素・字の無い所）
SHOTS = {"scrub": (7, (697, 0, 1304, 1080)), "press": (0, (1127, 0, 1734, 1080))}
for name, (i, bx) in SHOTS.items():
    A(i).crop(bx).save(os.path.join(sb, f"{name}.png"))
    d = np.asarray(Image.open(os.path.join(src, "depth", f"asp{i}.png"))).astype(np.float32)[bx[1]:bx[3], bx[0]:bx[2]]
    d = (d - d.min()) / max(1e-6, d.max() - d.min()); Image.fromarray((d * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(sb, f"{name}_d.png"))
# 1-2) 帯（字の無い範囲・横長のまま）
BANDS = {"b_foam": (8, (0, 0, 1200, 600)), "b_tub": (6, (0, 140, 1200, 969)), "b_sash": (9, (0, 0, 1200, 600)), "b_floor": (12, (0, 0, 1200, 600)),
         "b_koge": (11, (0, 0, 1200, 600)), "b_water": (21, (0, 0, 1200, 660)), "b_hold": (1, (0, 0, 1200, 600)), "b_hero": (4, (0, 0, 1200, 1000)),
         "b_kitchen": (3, (0, 0, 1920, 770)), "b_colors": (5, (0, 0, 951, 421))}
for name, (i, bx) in BANDS.items(): A(i).crop(bx).save(os.path.join(img, f"{name}.jpg"), quality=92)
# 2) カメラ：名前 → (写真, コマ数, u → zoom, dx, dy, ox, oy)。30コマ/秒・dolly 0.6
oc = lambda u: 1 - (1 - u) ** 3; ios = lambda u: 0.5 - 0.5 * math.cos(math.pi * u)
CAM = {"scrub_in": ("scrub", 90, lambda u: (1.00 + 0.08 * oc(u), 0.0, 0.01 * ios(u), 0.5, 0.55)),      # 泡を洗う手へ寄る
       "press_in": ("press", 90, lambda u: (1.06 - 0.05 * oc(u), -0.01 * ios(u), 0.0, 0.55, 0.6))}     # 押し付ける手から少し引く
ONLY = [s for s in os.environ.get("ONLY", "").split(",") if s]
if ONLY: CAM = {k: v for k, v in CAM.items() if k in ONLY}
jobs = {}
for name, (ph, n, cam) in CAM.items():
    jobs[name] = []
    for k in range(n):
        z, dx, dy, ox, oy = cam(k / (n - 1))
        jobs[name].append({"src": f"{ph}.png", "depth": f"{ph}_d.png", "w": 1080, "h": 1920, "zoom": round(z, 5), "dx": round(dx, 5), "dy": round(dy, 5),
                           "focus": 0.8, "dolly": 0.6, "ox": ox, "oy": oy, "out": f"{name}_{k:04d}.jpg", "dof": None})
jp = os.path.join(sb, "depth_jobs.json"); json.dump(jobs, open(jp, "w"))
subprocess.run([sys.executable, os.path.join("factory", "depthwarp.py"), jp, sb, dp], check=True)
for name, (ph, n, _) in CAM.items():
    m = len([f for f in os.listdir(dp) if f.startswith(name + "_")])
    if m != n: sys.exit(f"奥行きの連番 {name} が足りない {m}/{n}")
g = np.random.default_rng(7).normal(128, 26, (512, 512)).clip(0, 255).astype(np.uint8)
Image.fromarray(g, "L").filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(img, "grain.png")); print("grain")
