#!/usr/bin/env python3
"""The Short's soundtrack, in numpy (run with a Python that has numpy + soundfile):  mix.py <build/short>  ->  mix.wav, mix.json
- game sound: each segment's own sound (takes/<take>.wav, the game's mix filmed with the picture), levelled per segment,
  run 0.25 s past each cut and crossfaded (equal power), then a look-ahead limiter on the game track alone
- a low drone under everything (one continuous tone, so no seams); it carries the end card
- voice: every ElevenLabs clip goes through vo_tails.py trim (end blips cut, 12 ms in / 60 ms out); "V4.1" is the
  second piece of V4 split at its pauses (>= 100 ms), each piece faded the same way; the game ducks under the voice
- one fixed gain to -14 LUFS, a brick-wall limiter for the true peak, a fade to silence after the last word
mix.json: segment marks, total length, where each voice clip sits and when each caption shows (edit.py reads it)."""
import json, os, subprocess, sys
import numpy as np, soundfile as sf

SR = 48000; XF = 0.25
B = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
VT = os.path.expanduser("~/.claude/skills/mixing-glitch-free-voiceovers/vo_tails.py")
TRIM = os.path.join(B, "vo", "trim"); os.makedirs(TRIM, exist_ok=True)

def ramp(n):
    return (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, max(n, 1)))).astype("float32")[:, None]

def fade(a, fin, fout):
    a = a.copy(); n = min(int(fin * SR), len(a) // 2)
    if n: a[:n] *= ramp(n)
    n = min(int(fout * SR), len(a) // 2)
    if n: a[-n:] *= ramp(n)[::-1]
    return a

def windows_db(a):
    m = np.abs(a).max(axis=1); w = int(0.01 * SR)
    return np.array([20 * np.log10(max(float(np.sqrt(np.mean(m[i:i + w] ** 2))), 1e-7)) for i in range(0, len(m) - w + 1, w)])

def clip(name):
    """name 'V3' -> the whole trimmed clip; 'V4.1' -> its second piece (split at each pause >= 100 ms)."""
    base, _, piece = name.partition(".")
    out = os.path.join(TRIM, base + ".wav")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(os.path.join(B, "vo", base + ".mp3")):
        subprocess.run([sys.executable, VT, "trim", os.path.join(B, "vo", base + ".mp3"), out], check=True)
    a, sr = sf.read(out, dtype="float32", always_2d=True); assert sr == SR
    if a.shape[1] == 1: a = np.repeat(a, 2, axis=1)
    if not piece: return a
    db = windows_db(a); on = db > db.max() - 40; runs, st = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and st is None: st = i
        if not v and st is not None: runs.append([st, i]); st = None
    groups = [runs[0]]
    for r in runs[1:]:
        if r[0] - groups[-1][1] >= 10: groups.append(r)
        else: groups[-1][1] = r[1]
    w = int(0.01 * SR); g = groups[int(piece)]
    print(f"  {name}: piece {piece} of {len(groups)} at {g[0] / 100:.2f}-{g[1] / 100:.2f}s")
    p = fade(a[max(0, g[0] * w - w): min(len(a), g[1] * w + int(0.12 * SR))], 0.012, 0.06)
    sf.write(os.path.join(TRIM, name + ".wav"), p, SR, subtype="FLOAT")
    return p

segs = []
for line in open(os.path.join(HERE, "cut.txt")):
    if line.startswith("#") or not line.strip(): continue
    p = [x.strip() for x in line.split("|")]
    segs.append(dict(name=p[0], take=p[1], tin=float(p[2]), dur=float(p[3]), vo=p[5], at=float(p[6]),
                     cap=(p[7] if len(p) > 7 else "")))
total = sum(s["dur"] for s in segs); N = int(round(total * SR))
game = np.zeros((N + int(2 * SR), 2), "float32"); voice = np.zeros((N, 2), "float32")
marks, placed, caps = [], [], []
t0 = 0.0
for i, s in enumerate(segs):
    marks.append(round(t0, 3)); a0 = int(round(t0 * SR))
    if not s["take"].startswith("card:"):
        w, sr = sf.read(os.path.join(B, "takes", s["take"] + ".wav"), dtype="float32", always_2d=True); assert sr == SR
        last = i + 1 < len(segs) and segs[i + 1]["take"].startswith("card:")
        tail = 1.2 if last else XF                       # the last shot's sound runs on under the end card
        j0 = int(s["tin"] * SR); n = int((s["dur"] + tail) * SR)
        seg = np.zeros((n, 2), "float32"); got = w[j0:j0 + n]; seg[:len(got)] = got
        core = seg[:int(s["dur"] * SR)]; rms = float(np.sqrt(np.mean(core ** 2))) + 1e-9
        g = float(np.clip(10 ** ((-21 - 20 * np.log10(rms)) / 20), 10 ** (-12 / 20), 10 ** (6 / 20)))
        seg *= g
        k = int(XF * SR)
        if i == 0: seg[:int(0.012 * SR)] *= ramp(int(0.012 * SR))
        else: seg[:k] *= np.sin(np.linspace(0, np.pi / 2, k)).astype("float32")[:, None]
        m = int(tail * SR); seg[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)).astype("float32")[:, None]
        game[a0:a0 + n] += seg
        print(f"  {s['name']:4} {s['take']:8} rms {20 * np.log10(rms):6.1f} dB  gain {20 * np.log10(g):+5.1f} dB")
    if s["vo"] != "-":
        v = clip(s["vo"]); j = a0 + int(round(s["at"] * SR))
        if j + len(v) > N: sys.exit(f"voice {s['vo']} runs past the end")
        if np.abs(voice[j:j + len(v)]).max() > 0: sys.exit(f"voice {s['vo']} overlaps the line before it")
        voice[j:j + len(v)] += v
        placed.append(dict(clip=s["vo"], seg=s["name"], start=round(j / SR, 3), end=round((j + len(v)) / SR, 3)))
        if s["cap"]: caps.append(dict(seg=s["name"], start=round(j / SR - 0.05, 3), end=round((j + len(v)) / SR, 3),
                                      seg_end=round(t0 + s["dur"], 3)))
    t0 += s["dur"]
game = game[:N]
body_end = sum(s["dur"] for s in segs if not s["take"].startswith("card:"))
for i, c in enumerate(caps):     # a caption stays to the end of its shot or 0.6 s after its words (the later), never past the next
    nxt = caps[i + 1]["start"] if i + 1 < len(caps) else body_end
    c["end"] = round(min(max(c["end"] + 0.6, c.pop("seg_end")), nxt, body_end), 3)

def limit(a, thr, look=0.004, release=0.06):
    from numpy.lib.stride_tricks import sliding_window_view
    lvl = np.abs(a).max(axis=1); w = int(look * SR)
    pk = sliding_window_view(np.pad(lvl, (w, w)), 2 * w + 1).max(axis=1)[:len(lvl)]
    g0 = np.minimum(1.0, thr / np.maximum(pk, 1e-6)); k = int(release * SR)
    g = np.minimum(np.convolve(g0, np.ones(k) / k, mode="same"), g0)
    return (a * g[:, None]).astype("float32")

game = limit(game, 0.35)
t = np.arange(N) / SR                                    # drone: low tones a tritone apart, slow swell, soft noise
sw = 0.6 + 0.4 * np.sin(2 * np.pi * t / 6.1)
drone = (0.55 * np.sin(2 * np.pi * 41.2 * t) + 0.35 * np.sin(2 * np.pi * 58.3 * t + 1.1) + 0.2 * np.sin(2 * np.pi * 82.4 * t + 0.4)) * sw
noise = np.random.default_rng(3).standard_normal(N).astype("float32"); k = int(SR / 150)
noise = np.convolve(noise, np.ones(k) / k, mode="same") * 6.0
bed = fade(((drone + 0.25 * noise) * 0.07).astype("float32")[:, None].repeat(2, axis=1), 0.8, 0.5)

env = (np.abs(voice).max(axis=1) > 0.01).astype("float32"); k = int(0.15 * SR)
env = np.convolve(env, np.ones(k) / k, mode="same")
duck = (1.0 - 0.6 * np.clip(env, 0, 1))[:, None]
mix = (game + bed) * duck + voice * 1.3
last_word = max(p["end"] for p in placed)
fl = max(0.4, min(1.5, total - last_word - 0.05))
mix = fade(mix, 0.0, fl)

def lufs(path):
    e = subprocess.run(["ffmpeg", "-nostdin", "-v", "info", "-i", path, "-af", "loudnorm=I=-14:TP=-1.5:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    return json.loads(e[e.rfind("{"):e.rfind("}") + 1])

out = os.path.join(B, "mix.wav")
sf.write(out + ".pre.wav", mix, SR, subtype="FLOAT")
gain = -14.0 - float(lufs(out + ".pre.wav")["input_i"])
mix = limit(mix * 10 ** (gain / 20), 0.78, look=0.003, release=0.05)
mix[-int(0.01 * SR):] = 0.0
mix[:int(0.015 * SR)] = 0.0; n = int(0.04 * SR); mix[int(0.015 * SR):int(0.015 * SR) + n] *= ramp(n)   # silent first 15 ms, 40 ms rise
sf.write(out, mix, SR, subtype="FLOAT"); os.remove(out + ".pre.wav")
j = lufs(out)
print(f"{out}: {total:.2f}s, gain {gain:+.1f} dB, {float(j['input_i']):.1f} LUFS, true peak {float(j['input_tp']):.1f} dBTP, "
      f"end fade {fl:.2f}s after the last word at {last_word:.2f}s")
json.dump(dict(marks=marks, total=total, body_end=body_end, voice=placed, captions=caps, gain_db=gain,
               lufs=float(j["input_i"]), true_peak=float(j["input_tp"])), open(os.path.join(B, "mix.json"), "w"), indent=1)
