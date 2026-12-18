#!/usr/bin/env python3
# ASP の成果を毎日集めて Supabase の public.asp_revenue へ入れる（jmas-ai-os DECISIONS #403「収益を自動で集計」）
#   いまはバリューコマースだけ（公式の注文別レポート API があるのはここだけ。楽天は API が無く画面と CSV だけ＝機械で画面を読まない）
#   仕様（2026-12-18 に公式の技術資料で確認）：
#     トークン  GET https://api.valuecommerce.com/auth/v1/affiliate/token/?grant_type=client_credentials
#               Authorization: Bearer base64("CLIENT_KEY|CLIENT_SECRET")（管理画面 ツール＞レポートAPI で発行）・30分有効
#     注文      GET https://api.valuecommerce.com/report/v2/affiliate/transaction/  Authorization: Bearer <token>
#               criteria=o（注文日）・from_date/to_date は最大6か月・approval_status=p,a,c,i・limit 最大1000・offset
#   ★このリポジトリは公開。注文の中身はログに出さない（件数と合計だけ）。
#   ★鍵が無い時は何もせずに終わる（閉じる側）。鍵はリポジトリの Actions のシークレット VC_CLIENT_KEY / VC_CLIENT_SECRET。
import base64, datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request

ck, cs = os.environ.get("VC_CLIENT_KEY", "").strip(), os.environ.get("VC_CLIENT_SECRET", "").strip()
if not ck or not cs:
    print("バリューコマース：鍵が未設定（VC_CLIENT_KEY / VC_CLIENT_SECRET）。集めずに終わります"); sys.exit(0)
raw = re.sub(r"[^A-Za-z0-9:/._-]", "", os.environ.get("SUPABASE_URL") or ""); host = re.sub(r"^https?://", "", raw).split("/")[0]
host = host if "." in host else host + ".supabase.co"; key = re.sub(r"[^A-Za-z0-9._-]", "", os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "")
if not host or not key: sys.exit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY がありません")
VC = "https://api.valuecommerce.com"


def get(url, bearer):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {bearer}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:   # error="…" は応答の頭（WWW-Authenticate 等）に入る。中身は出さず、番号と種類だけ
        sys.exit(f"バリューコマース：HTTP {e.code} {e.headers.get('WWW-Authenticate', '')[:120]}")


sig = base64.b64encode(f"{ck}|{cs}".encode()).decode()
tok = get(f"{VC}/auth/v1/affiliate/token/?grant_type=client_credentials", sig)
token = tok.get("bearer_token")   # 公式の技術資料のレスポンスの名前
if not token: sys.exit(f"バリューコマース：トークンの形が想定と違う（キー: {sorted(tok)[:8]}）")

today = datetime.date.today(); since = today - datetime.timedelta(days=int(os.environ.get("DAYS", "62")))   # 確定まで時間がかかるので2か月ぶん取り直す
rows, off = [], 0
while True:
    q = urllib.parse.urlencode({"criteria": "o", "from_date": since.isoformat(), "to_date": today.isoformat(),
                                "approval_status": "p,a,c,i", "limit": 1000, "offset": off})
    d = get(f"{VC}/report/v2/affiliate/transaction/?{q}", token)
    got = d.get("rowData") or []
    rows += got; off += len(got)
    if len(got) < 1000: break

def yen(v):
    try: return int(round(float(v)))
    except (TypeError, ValueError): return None

out = [{"asp": "valuecommerce", "order_id": str(r.get("transactionOid") or ""),
        "order_date": r.get("orderDate"), "status": r.get("approvalStatus"), "reward_yen": yen(r.get("affilPayment")),
        "merchant": r.get("merchantName"), "program": r.get("programName")} for r in rows]
out = [o for o in out if o["order_id"]]
if rows and not out: sys.exit(f"バリューコマース：注文IDの列が見つからない（列: {sorted(rows[0])[:12]}）")
if out:
    req = urllib.request.Request(f"https://{host}/rest/v1/asp_revenue?on_conflict=asp,order_id", data=json.dumps(out).encode(), method="POST",
                                 headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "Prefer": "resolution=merge-duplicates,return=minimal"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: pass
    except urllib.error.HTTPError as e: sys.exit(f"Supabase へ入れられません（HTTP {e.code}）")
print(f"バリューコマース：{since}〜{today} の注文 {len(out)} 件を入れました")   # 金額・状態は公開のログに出さない（表で見る）
