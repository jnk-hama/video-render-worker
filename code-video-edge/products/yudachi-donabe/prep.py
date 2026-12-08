#!/usr/bin/env python3
# 夕立窯 名入れ土鍋の下ごしらえ（native・#384 #385・12/8 定期の制作）：python3 prep.py <取った素材の置き場> <出力先 b3d/>
#   販売ページの写真は 1500 四方で、上か下に字が入っている＝字の無い範囲だけを切る（字を写さない・描き変えない #068）。
#   全画面（縦 9:16）は字の無い高さ 1090〜1230 から（季節の4枚は見出しの字が y 400 まで降りている）：2枚（asp0 ふたの名前・asp17 IH）は奥行きで動かし、季節の4枚と贈る2人は平らなまま寄る。
#   残りは帯（横幅いっぱい）＋同じ写真のぼかし背景。12色のふたは表の字（色の名前）を外し、ふただけを 4×3 に並べ直す（写真は1枚ずつ元のまま）。
#   素材の順（assets.json）：asp0=名前のふたと野菜の鍋／asp2=ふたりで土鍋を持つ／asp5=水引の贈り物と12色のふた／asp7=オレンジのふた／
#   asp8=魚介と青いふた／asp11〜14=春・夏・秋・冬の鍋／asp16=白地の黒い鍋（名前・1000 四方）／asp17=IHの上の鍋
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1:3]; root = os.path.dirname(out.rstrip("/"))
img, sb, dp = (os.path.join(root, d) for d in ("img", "sb", "dp"))
for d in (img, sb, dp): os.makedirs(d, exist_ok=True)
A = lambda i: Image.open(os.path.join(src, f"asp{i}.jpg")).convert("RGB")
# 1) 全画面・奥行き（縦 9:16・元の画素・字の無い所）
SHOTS = {"lid": (0, (700, 300, 1373, 1496)), "ih": (17, (451, 330, 1109, 1500))}
for name, (i, bx) in SHOTS.items():
    A(i).crop(bx).save(os.path.join(sb, f"{name}.png"))
    d = np.asarray(Image.open(os.path.join(src, "depth", f"asp{i}.png"))).astype(np.float32)[bx[1]:bx[3], bx[0]:bx[2]]
    d = (d - d.min()) / max(1e-6, d.max() - d.min()); Image.fromarray((d * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(sb, f"{name}_d.png"))
# 1-2) 全画面・平ら（縦 9:16）と帯（横長のまま）
CROPS = {"f_spring": (11, (200, 410, 813, 1500)), "f_summer": (12, (887, 410, 1500, 1500)), "f_autumn": (13, (520, 410, 1133, 1500)),
         "f_winter": (14, (800, 410, 1413, 1500)), "f_gift": (2, (760, 0, 1452, 1230)),
         "b_pot": (16, (0, 0, 1000, 680)), "b_lid": (7, (0, 0, 1500, 960)), "b_gift": (5, (0, 0, 1500, 640)), "b_sea": (8, (0, 0, 1500, 960))}
for name, (i, bx) in CROPS.items(): A(i).crop(bx).save(os.path.join(img, f"{name}.jpg"), quality=93)
# 1-3) 12色のふた：色の名前（字）を外して 4×3 に並べる。並びは販売ページの順（左上から）
XS, YS, R = (137, 372, 612, 860, 1107, 1352), (995, 1297), 112
lids = [A(5).crop((x - R, y - R, x + R, y + R)) for y in YS for x in XS]
T, G = 2 * R, 22; grid = Image.new("RGB", (4 * T + 5 * G, 3 * T + 4 * G), "white")
for k, l in enumerate(lids): grid.paste(l, (G + (k % 4) * (T + G), G + (k // 4) * (T + G)))
grid.save(os.path.join(img, "b_colors.jpg"), quality=93)
# 2) カメラ：名前 → (写真, コマ数, u → zoom, dx, dy, ox, oy)。30コマ/秒・dolly 0.6
oc = lambda u: 1 - (1 - u) ** 3; ios = lambda u: 0.5 - 0.5 * math.cos(math.pi * u)
CAM = {"lid_in": ("lid", 90, lambda u: (1.00 + 0.08 * oc(u), 0.0, 0.01 * ios(u), 0.55, 0.5)),     # 名前のふたへ寄る
       "ih_in": ("ih", 90, lambda u: (1.06 - 0.05 * oc(u), 0.0, -0.01 * ios(u), 0.5, 0.45))}     # IH の上の鍋から少し引く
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
