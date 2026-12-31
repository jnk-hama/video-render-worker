#!/usr/bin/env python3
"""声なしの動画の音と時刻表（#454・オーナー「声なしで曲に合わせる動画を試作して」）：既製の曲の拍を測り、場面と切り替えを全部、拍の頭に置く。
  score_edge.py が、設計書の score.beat が true の時にこちらを呼ぶ（出す物の名前と形は同じ＝描く側・点検は変えない）
  score：{"beat": true, "scenes": [[場面, 拍の数], …], "music": {"file", "at": 使い始めの秒（一番近い拍に合わせる）}, "drop": [場面, 何拍目], "events": [{"id", "at": ["beat", 場面, 何拍目], "sfx"（任意）}]}
  拍の見つけ方：立ち上がりの強さの自己相関でテンポ → 位相 → 山に直線を当てて直す。最後に、使った区間の曲から立ち上がりを測り直し、切り替えとのずれ（コマ）を timing.json に残す"""
import json, os, subprocess, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import synth
SR, FF, FPS = synth.SR, synth.FF, 60


def onsets(x, sr, hop):
    """立ち上がりの強さ（hop サンプルごと）"""
    _, _, Z = signal.stft(x, sr, nperseg=1024, noverlap=1024 - hop); M = np.log1p(100 * np.abs(Z) * 32768 / 1000); d = np.maximum(0, np.diff(M, axis=1))
    o = d.sum(0); return np.maximum(0, o - signal.medfilt(o, 151))


def grid(x, sr):
    """(1拍の秒, 最初の拍の秒)。小節の頭は推測しない：曲の長さや音量が少し違うだけで答えが変わり、手元（最初の90秒）と本番（139秒）で別の拍から始まった（12/31・描画49分をむだにした）"""
    hop = 128; o = onsets(x, sr, hop); R = sr / hop; z = o - o.mean(); n = 1 << int(np.ceil(np.log2(2 * len(z)))); ac = np.fft.irfft(np.abs(np.fft.rfft(z, n)) ** 2)[:len(z)]
    bpm = max(np.arange(80, 170, .05), key=lambda b: sum(ac[int(round(k * 60 / b * R))] for k in (1, 2, 4, 8, 16))); P = 60 / bpm * R
    ph = max(np.arange(0, P, 1), key=lambda p: o[np.round(np.arange(p, len(o) - 1, P)).astype(int)].sum())
    k = np.arange(int((len(o) - 1 - ph) / P)); c = np.round(ph + k * P).astype(int); w = int(.05 * R); pk = np.array([max(0, i - w) + int(np.argmax(o[max(0, i - w): i + w + 1])) for i in c]); st = o[pk]
    ok = st > np.median(st); a, b = np.polyfit(k[ok], pk[ok], 1)
    for lim in (.02, .012, .008): r = pk - (a * k + b); q = np.abs(r - np.median(r[ok])) < lim * R; a, b = np.polyfit(k[q], pk[q], 1); ok = q   # 外れた山（弱い拍・シンコペーション）を少しずつ除いて当て直す
    return a / R, b / R


def main(OUT, VDIR, pj):
    SC = json.load(open(pj))["score"]; MU = SC["music"]; os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(os.path.dirname(os.path.abspath(VDIR)), "music", MU["file"]); json.dump([json.load(open(os.path.splitext(mp)[0] + ".json"))], open(f"{OUT}/music_credit.json", "w"), ensure_ascii=False, indent=1)
    subprocess.run([FF, "-v", "error", "-y", "-i", mp, "-ac", "2", "-ar", str(SR), f"{OUT}/music_src.wav"], check=True)
    _, x = wavfile.read(f"{OUT}/music_src.wav"); x = (x.astype(np.float64) / (32768 if x.dtype == np.int16 else 1)).T
    w0 = max(0.0, MU["at"] - 3); y = signal.resample_poly(x[:, int(w0 * SR): int((w0 + 32) * SR)].mean(0), 1, 2); B, b0 = grid(y, SR // 2)   # 使う所の前後だけを見る＝曲の残りの長さで答えが変わらない
    i0 = w0 + b0 + round((MU["at"] - w0 - b0) / B) * B
    S, n = [], 0
    for sid, k in SC["scenes"]: S.append((sid, n, n + k)); n += k
    END = n * B; N = int(round(END * SR)); s0 = {s: a for s, a, _ in S}; T = lambda k: k * B
    if not 10 <= END <= 25: sys.exit(f"長さ {END:.1f}秒 が 10〜25秒から外れる（場面の拍の数を変える）")
    st = int(round(i0 * SR)); m = x[:, st: st + N].copy()
    if m.shape[1] < N: sys.exit(f"曲が短い（{m.shape[1] / SR:.1f}秒＜{END:.1f}秒）。music.at を小さく")
    t = np.arange(N) / SR; m *= np.clip(t / .01, 0, 1) * np.clip((END - t) / (1.5 * B), 0, 1)
    EV = [(e["id"], T(s0[e["at"][1]] + e["at"][2]), e.get("what", ""), e.get("sfx")) for e in SC["events"]]; sfx = np.zeros((2, N)); g = vars(synth)
    for _, et, _, f in EV:
        if not f: continue
        y = g[f[0]](*f[1:]); lead = len(y) / SR * .62 if f[0] == "whoosh" else 0; i = max(0, int((et - lead) * SR)); y = y[: N - i]; k = np.sqrt(np.mean(m[:, i:i + len(y)] ** 2)) / (np.sqrt(np.mean(y ** 2)) + 1e-12) * .5; sfx[:, i:i + len(y)] += y * k
    mix = m + sfx; k = .8 / np.abs(mix).max(); mix *= k; m *= k; sfx *= k; w = lambda p, b: wavfile.write(f"{OUT}/{p}", SR, b.T.astype(np.float32)); w("music.wav", m); w("sfx.wav", sfx); w("mix_raw.wav", mix)

    def meas(p):
        e = subprocess.run([FF, "-hide_banner", "-i", p, "-af", "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr; i = e.rindex("{"); return json.loads(e[i:e.index("}", i) + 1])

    def norm(src, dst, args, trim=0.0):   # 曲はそのままの強弱で、全体の大きさだけ −14 LUFS へ（山は頭打ちで −1.6 dBTP に収める）
        q = meas(src); subprocess.run([FF, "-v", "error", "-y", "-i", src, "-af", f"volume={-14 - float(q['input_i']) - trim:.2f}dB,aresample=192000,alimiter=limit=0.81:level=false,aresample=48000", "-t", f"{END:.3f}", *args, dst], check=True); return meas(dst)
    aac = ["-c:a", "aac", "-b:a", "192k"]; f = norm(f"{OUT}/mix_raw.wav", f"{OUT}/audio.m4a", aac)
    if abs(float(f["input_i"]) + 14) > .5: f = norm(f"{OUT}/mix_raw.wav", f"{OUT}/audio.m4a", aac, float(f["input_i"]) + 14)
    norm(f"{OUT}/mix_raw.wav", f"{OUT}/audio_mix.wav", []); norm(f"{OUT}/music.wav", f"{OUT}/music_only.m4a", aac)
    # 測り直し：切り替えの拍ごとに、曲の一番強い立ち上がりがどこにあるか（弱い拍は「休み」＝音が無いので測らない）
    o = onsets(m.mean(0) / np.abs(m).max(), SR, 64); R = SR / 64; med = np.median(o[o > 0]); beats = []
    for k in range(n):
        c = int(T(k) * R); a = max(0, c - int(.06 * R)); q = o[a: c + int(.06 * R)]; j = int(np.argmax(q)); hit = q[j] > 4 * med
        beats.append({"b": k, "t": round(T(k), 4), "frame": round(T(k) * FPS), **({"detected_t": round((a + j) / R, 4), "err_frames": round(((a + j) / R - T(k)) * FPS, 2)} if hit else {"rest": True})})
    er = [abs(b["err_frames"]) for b in beats if "err_frames" in b]; leq = lambda b: round(10 * np.log10(np.mean(b ** 2) + 1e-20), 1); D = SC.get("drop", [S[0][0], 0]); dk = s0[D[0]] + D[1]
    worst = round(float(np.percentile(er, 90)), 2) if er else 99
    if worst > 1.5 or len(er) * 2 < n: sys.exit(f"拍が合っていない（ずれ {worst}コマ・聞こえた拍 {len(er)}/{n}）。描く前に止める")   # 線は qc_edge.py と同じ
    TL = {"fps": FPS, "bpm": round(60 / B, 2), "end": round(END, 4), "frames": round(END * FPS), "beat_sec": B, "climax": {"b": dk, "t": T(dk), "frame": round(T(dk) * FPS)},
          "scenes": [{"id": s, "b0": a, "b1": z, "t0": T(a), "t1": T(z), "f0": round(T(a) * FPS), "f1": round(T(z) * FPS)} for s, a, z in S],
          "voice": [{"scene": s, "file": None, "start": T(a) + .05, "len": T(z - a) - .1} for s, a, z in S],   # 声は無い。画面の字を出す時間としてだけ使う
          "events": [{"id": i, "t": round(q, 4), "frame": round(q * FPS), "what": h, "sfx": bool(f_), "band": ""} for i, q, h, f_ in EV], "beats": beats, "beat_sync_worst_frames": worst, "beats_heard": len(er), "music_from": round(i0, 3), "music_file": MU["file"], "silent": True,
          "loudness": {"mix_I": f["input_i"], "mix_TP": f["input_tp"], "music_Leq_db": leq(m), "sfx_Leq_db": leq(sfx), "music_stem_I": meas(f"{OUT}/music.wav")["input_i"], "sfx_stem_I": meas(f"{OUT}/sfx.wav")["input_i"], "sfx_below_music_Leq": bool(np.mean(sfx ** 2) < np.mean(m ** 2)), "sfx_local_peaks": []}}
    json.dump(TL, open(f"{OUT}/timing.json", "w"), ensure_ascii=False, indent=1); print(json.dumps({"end": TL["end"], "bpm": TL["bpm"], "曲の使い始め（秒）": round(i0, 3), "drop_t": round(T(dk), 2), "拍のずれ（コマ・90%点）": TL["beat_sync_worst_frames"], "音が鳴った拍": f"{len(er)}/{n}", "LUFS": f["input_i"], "TP": f["input_tp"]}, ensure_ascii=False))
