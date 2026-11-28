# Floor decal flicker: diagnosis and device validation

2026-11-28, physical iPhone 14, iOS 27.2.1, Release build.

The map vertex shader uses `highp` floating point. The bundled raylib GLES default
vertex shader explicitly uses `mediump`, including its positions and MVP matrix.
Blood, scorch and contact shadows used that default. Their calculated depth could
fall behind the map as the camera moved, despite a 24-bit depth attachment.

`SurfaceShader` supplies the same textured/vertex-coloured rendering with highp
positions. It is used by the blood mesh, batched effects (including bullet holes
and scorch), and ground blobs. The 16-buffer ring and decal heights are retained.

## Reproduce and compare

`C2_DECAL_TEST=1` places overlapping blood pools, a two-layer contact shadow and
scorch three metres ahead of the initial camera. Use a fresh process for each
run, on the default map. This is a synthetic rendering fixture, not a combat bot.

Launch environment:

```json
{
  "CHERNOBYL_ARGS": "--god --no-enemies --seed 7",
  "C2_DECAL_TEST": "1",
  "CHERNOBYL_TURN": "2 1000000000 -0.5",
  "C2_FRAMEDUMP": "120 60 high16",
  "C2_BATCH_BUFFERS": "16"
}
```

The sentinel yaw preserves the spawn direction; the pitch looks down at the floor.
Wait for TAP TO BEGIN, then tap. Pull Documents/high16.rgba and high16.txt after
capture finishes. The raw frames are 1266 x 585 RGBA. Set `C2_DECAL_LOWP=1` and a
new frame-dump tag to restore the original shader in the same executable.
Both developer flags are disabled when absent; unset them for ordinary play.

## Results

The blood pool was effectively absent in these counts of 60 consecutive frames:

| Run | Missing frames |
| --- | ---: |
| Original shader, 16 buffers | 13 |
| Original shader, 1 buffer | 22 |
| New shader, 16 buffers | 0 |
| Same new executable, original shader restored with C2_DECAL_LOWP | 25 |

Measured red pixels in x=[300,1050), y=[0,450), with R>70, R>3G+20 and R>3B+20.
Fewer than 100 matching pixels counts as absent. With the fix, every frame held
11,347–12,510 red pixels and the count changed smoothly with the pan. Before the
fix it repeatedly fell to zero. Inspected consecutive-frame triples also show
stable contact shadow and scorch with the new shader. Whole-screen flicker
scores include HUD/weapon animation and are not a suitable decal metric.

Capture reduces frame rate, so these are rendering correctness checks, not a
performance benchmark. The baseline failure persisted with one render buffer;
reverting the performance improvement is not needed for this reproduced fault.

Local evidence is under /tmp/c2-floor-flicker (pan16, pan1, high16, low16).
The signed iOS Release build succeeded. Normal launch and firing were also
exercised on the device with the developer launch overrides removed.
