#!/usr/bin/env python3
# 横長動画のサムネイル：販売ページの写真（実行時に取る・置かない）の上に、字だけの絵（thumbs/<key>.png）を重ねて Storage へ置く
#   thumb.py <key>     環境変数 SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY ★URL・鍵はログに出さない
import io, json, os, re, sys, urllib.error, urllib.request
from PIL import Image
key = sys.argv[1]
if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", key): sys.exit("key の形が違います")
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thumbs")
if os.path.exists(f"{here}/{key}.jpg"):   # 商品写真の無い動画（お役立ち）の表紙は、できた絵をそのまま上げる（#445）
    b = io.BytesIO(open(f"{here}/{key}.jpg", "rb").read())
else:
    c = json.load(open(f"{here}/{key}.json"))
    if not c["url"].startswith("https://image.rakuten.co.jp/"): sys.exit("写真は販売ページの物だけ")
    with urllib.request.urlopen(urllib.request.Request(c["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r: im = Image.open(io.BytesIO(r.read())).convert("RGB")
    if list(im.size) != c["size"]: sys.exit(f"写真の大きさが変わった: {im.size}")
    out, s = Image.new("RGB", (1920, 1080), "#F5F1EB"), c["scale"]
    for q in c["cells"]:
        x, y = q["src"]; out.paste(im.resize((q["w"], 1080), Image.LANCZOS, box=(x, y, x + q["w"] / s, min(im.height, y + 1080 / s))), (q["x"], 0))
    ov = Image.open(f"{here}/{key}.png").convert("RGBA"); out.paste(ov, (0, 0), ov); b = io.BytesIO(); out.resize((1280, 720), Image.LANCZOS).save(b, "JPEG", quality=92)
if os.environ.get("OUT"): open(os.environ["OUT"], "wb").write(b.getvalue())
raw = re.sub(r"[^A-Za-z0-9:/._-]", "", os.environ.get("SUPABASE_URL") or ""); host = re.sub(r"^https?://", "", raw).split("/")[0]
host = host if "." in host else host + ".supabase.co"; k = re.sub(r"[^A-Za-z0-9._-]", "", os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "")
if not k: sys.exit("鍵がありません")
req = urllib.request.Request(f"https://{host}/storage/v1/object/images/code/thumb-{key}.jpg", data=b.getvalue(), method="POST",
                             headers={"Authorization": "Bearer " + k, "apikey": k, "Content-Type": "image/jpeg", "x-upsert": "true"})
try:
    with urllib.request.urlopen(req, timeout=60) as r: print("Storage へ上げました（HTTP %d・%d バイト）" % (r.status, len(b.getvalue())))
except urllib.error.HTTPError as e: sys.exit("Storage へ上げられません（HTTP %d）%s" % (e.code, e.read()[:200].decode("utf-8", "replace")))
