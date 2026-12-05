#!/usr/bin/env python3
"""Assemble the Short (ffmpeg only; runs on the mini):  edit.py <work> <cut.txt> <mix.json> <out.mp4>
<work> holds takes/<take>.mp4, cards/*.png (cards.py) and mix.wav (mix.py). 1080x1920, 30 fps, H.264 yuv420p + AAC.
- a gameplay segment: a 1080x1080 square cut from the 1920x1080 take round the segment's centre x, set into
  cards/frame.png at y=330 (title band above, captions below)
- captions: cards/cap_<seg>.png over the joined gameplay, shown at the times mix.json gives (when its words are spoken)
- the end card: cards/end_<i>.png layers fading in one after another over a take (blurred, darkened: it still moves)"""
import glob, json, os, subprocess, sys

WK, CUT, MJ, OUT = sys.argv[1:5]
W = os.path.join(WK, "work"); os.makedirs(W, exist_ok=True); C = os.path.join(WK, "cards"); FPS = 30
mix = json.load(open(MJ))

def ff(*a):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *a], check=True)

ENC = ["-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), "-an"]
segs = [[x.strip() for x in l.split("|")] for l in open(CUT) if l.strip() and not l.startswith("#")]
body, card = [], None
for p in segs:
    name, take, tin, dur = p[0], p[1], float(p[2]), float(p[3]); n = int(round(dur * FPS))
    out = os.path.join(W, f"{name}.mp4")
    if take.startswith("card:"):                       # card:<name>@<take>: text layers over that take, blurred and dark
        cname, _, bgtake = take[5:].partition("@"); x0 = max(0, min(1920 - 608, int(p[4]) - 304))
        layers = sorted(glob.glob(os.path.join(C, f"{cname}_[0-9].png")))
        args = ["-ss", str(tin), "-t", str(dur + 0.5), "-i", os.path.join(WK, "takes", bgtake + ".mp4")]
        fc = (f"[0:v]fps={FPS},crop=608:1080:{x0}:0,scale=1080:1920:flags=bicubic,gblur=sigma=14,"
              f"lutrgb=r=val*0.24:g=val*0.24:b=val*0.24,setsar=1,format=rgba[b];")
        for i, l in enumerate(layers):
            args += ["-loop", "1", "-t", str(dur), "-i", l]
            fc += f"[{i + 1}]format=rgba,fade=t=in:st={0.2 + 0.4 * i:.2f}:d=0.5:alpha=1[l{i}];"
        prev = "b"
        for i in range(len(layers)):
            fc += f"[{prev}][l{i}]overlay[o{i}];"; prev = f"o{i}"
        fc += f"[{prev}]fps={FPS},format=yuv420p[v]"
        ff(*args, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n), *ENC, out); card = out
    else:
        x0 = max(0, min(1920 - 1080, int(p[4]) - 540))
        ff("-loop", "1", "-t", str(dur + 1), "-i", os.path.join(C, "frame.png"),
           "-ss", str(tin), "-t", str(dur + 0.5), "-i", os.path.join(WK, "takes", take + ".mp4"),
           "-filter_complex", f"[1:v]fps={FPS},crop=1080:1080:{x0}:0,setsar=1[g];[0:v][g]overlay=0:330,format=yuv420p[v]",
           "-map", "[v]", "-frames:v", str(n), *ENC, out)
        body.append(out)

lst = os.path.join(W, "body.txt"); open(lst, "w").write("".join(f"file '{os.path.basename(x)}'\n" for x in body))
ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(W, "body.mp4"))
# captions over the joined gameplay, each while its words are spoken
args, fc, prev = ["-i", os.path.join(W, "body.mp4")], "", "0:v"
for k, c in enumerate(mix["captions"]):
    args += ["-loop", "1", "-t", str(mix["body_end"]), "-i", os.path.join(C, f"cap_{c['seg']}.png")]
    fc += (f"[{k + 1}]format=rgba,fade=t=in:st={c['start']:.3f}:d=0.12:alpha=1[c{k}];"
           f"[{prev}][c{k}]overlay=0:0:enable='between(t,{c['start']:.3f},{c['end']:.3f})'[v{k}];")
    prev = f"v{k}"
fc += f"[{prev}]format=yuv420p[v]"
nb = int(round(mix["body_end"] * FPS))
ff(*args, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(nb), *ENC, os.path.join(W, "body_cap.mp4"))
open(lst, "w").write("file 'body_cap.mp4'\n" + (f"file '{os.path.basename(card)}'\n" if card else ""))
ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(W, "video.mp4"))
ff("-i", os.path.join(W, "video.mp4"), "-i", os.path.join(WK, "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
   "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", OUT)
# contact sheet: 8 frames evenly spaced (the middle of each eighth), 4x2
d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", OUT]))
for k in range(8):
    ff("-ss", f"{(k + 0.5) * d / 8:.3f}", "-i", OUT, "-frames:v", "1", "-vf", "scale=405:720", os.path.join(W, f"sheet{k}.png"))
ff("-i", os.path.join(W, "sheet%d.png"), "-vf", "tile=4x2:padding=6:color=white", "-frames:v", "1",
   os.path.join(os.path.dirname(OUT), "contact-sheet.png"))
print("built", OUT, f"{d:.2f}s")
