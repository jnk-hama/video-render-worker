#!/usr/bin/env python3
# 表紙：動画の1コマ目を JPEG にして Storage（images/code/cover-<job_id>.jpg）へ置く（jmas 決定#433）
#   TikTok は1コマ目がそのまま表紙になる。YouTube ショートは途中のコマが勝手に選ばれるので、この画像を投稿係が渡す
#   cover.py <job_id> [final.mp4]   mp4 を省くと Storage の完成動画から作る（投稿済みの分）。環境変数 SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY ★URL・鍵はログに出さない
import os, re, subprocess, sys, tempfile, urllib.error, urllib.request
import imageio_ffmpeg
job, src = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if not re.fullmatch(r"marie-code-[a-z0-9-]{3,70}", job): sys.exit("job_id の形が違います")
raw = re.sub(r"[^A-Za-z0-9:/._-]", "", os.environ.get("SUPABASE_URL") or ""); host = re.sub(r"^https?://", "", raw).split("/")[0]
host = host if "." in host else host + ".supabase.co"; key = re.sub(r"[^A-Za-z0-9._-]", "", os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "")
if not key: sys.exit("鍵がありません")
with tempfile.TemporaryDirectory() as d:
    if not src:
        src = f"{d}/v.mp4"
        try:
            with urllib.request.urlopen(f"https://{host}/storage/v1/object/public/videos/code/{job}.mp4", timeout=120) as r: open(src, "wb").write(r.read())
        except urllib.error.HTTPError as e: sys.exit("完成動画が取れません（HTTP %d）" % e.code)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", src, "-frames:v", "1", "-q:v", "2", f"{d}/c.jpg"], check=True)
    b = open(f"{d}/c.jpg", "rb").read()
if not 20_000 < len(b) < 2_000_000: sys.exit("表紙の大きさがおかしい（%d バイト）" % len(b))   # YouTube の上限は 2MB。小さすぎる物は真っ黒・真っ白の疑い
req = urllib.request.Request(f"https://{host}/storage/v1/object/images/code/cover-{job}.jpg", data=b, method="POST",
                             headers={"Authorization": "Bearer " + key, "apikey": key, "Content-Type": "image/jpeg", "x-upsert": "true"})
try:
    with urllib.request.urlopen(req, timeout=60) as r: print("表紙を置きました（HTTP %d・%d バイト）" % (r.status, len(b)))
except urllib.error.HTTPError as e: sys.exit("表紙を置けません（HTTP %d）" % e.code)
