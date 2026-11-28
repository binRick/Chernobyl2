# Handoff: black circles flicker on the floor (Chernobyl 2, iPhone)

## The report
User, playing on an iPhone 14 (iOS build): "there's black circles on the floor after I kill people,
they flicker" when moving around. Earlier: "stuff on floor flickers when I move around, like blood,
bodies, black spots" and "the red and black spots on the floor after I kill people flicker".
Not yet seen by anyone but the user. No screenshot yet: ask for one first.

## Recent changes (any could matter; all iPhone-only unless noted)
- 452017c: ring of 16 render-batch buffers (`rlLoadRenderBatch(16,8192)` after InitWindow, C2_IOS).
  29 -> 60 FPS. `C2_BATCH_BUFFERS=1` env restores the single buffer for A/B.
- ad62838 / ccc74b0: bloom cut to 4 passes on iPhone (bright folded into blur, 1 blur round, no wide veil).
- 452d4e8: LampBlocked visibility cache (per 1 m cell), gun re-pose only on frame change, low-poly trap
  lamps, rigs loaded up front.
- a467512: dev frame recorder (`C2_FRAMEDUMP`), off unless set.
Unknown whether the flicker existed before these. A quick A/B: launch with `C2_BATCH_BUFFERS=1`.

## Candidates in src/main.c (floor things after a kill)
- **Ground blobs** `DrawGroundBlobs` (~line 1317): soft black radial-gradient quads under every
  standing *and dying* enemy (`GroundBlob` calls ~5286, two stacked per enemy, y+0.025). Drawn through
  the rlgl batch with depth mask off. Best match for "black circles after I kill people".
- **Blood stains** `StainDraw` / `StainAddPool` / `StainAddGob` (~1069-1170): one big dynamic mesh
  (~400k verts) updated in place with `UpdateMeshBuffer` (glBufferSubData) while frames are in flight;
  overlapping coplanar discs at floor+7..15 mm, depth writes ON.
- **Scorch** `DrawScorch` (~1363): flamethrower soot, 7 dark discs per mark, 2.8 cm off the surface,
  rlgl batch, depth writes ON.
- Depth buffer is 24-bit (measured on device: scene FBO GL_DEPTH_BITS=24, HDR path on), near/far
  0.08/400. Precision alone is not the cause.
- I tried depth-mask-off for stains and scorch (env toggle); could not show any difference, reverted.

## What I could not do
I never captured the flicker. Methods and their limits (iPhone 14, Xcode 27.2):
- `devicectl ... capture screenshot`: ~1/s. `axe stream-video` mjpeg: full res, ~3 fps. AXe h264
  (recording-iphone-video skill): 60 fps but 448x976, too compressed for small decals.
- In-game recorder (works): `C2_FRAMEDUMP="startFrame count tag"` writes half-size raw RGBA to the
  app's Documents (25-55 FPS while recording). Pull + flicker scan:
  `~/.claude/skills/testing-iphone-frames/scripts/pull-frames.sh UDID app.ximg.chernobyl2 TAG OUTDIR`
  then `.../flicker.sh OUTDIR/TAG` (A-B-A pixel scan, writes the worst triple PNG).
- My scenes were the problem: `--bot` jerks the camera and wanders, so every "flicker" found was a
  muzzle flash or a camera snap; `--corpses N` places bodies at random spots (and corpses get no
  blob/blood); `--no-enemies --look 0 -35` + flamethrower left no visible scorch.
- Suggested scene: `CHERNOBYL_ARGS="--god"`, kill a few enemies close to spawn by hand (axe taps:
  FIRE at 623,223 in 693x320 points, hold with `axe touch --down --up --delay`), then pan slowly
  (`CHERNOBYL_TURN="10"`) with the recorder on, framing the bodies. Compare `C2_BATCH_BUFFERS=1` vs 16.

## Device notes
- Phone UDID 00008110-000659E621F2601E, bundle app.ximg.chernobyl2. Build:
  `xcodebuild build -project ios/Chernobyl2.xcodeproj -scheme Chernobyl2 -configuration Release
  -destination generic/platform=iOS -derivedDataPath <dir> DEVELOPMENT_TEAM=4L7XW5NPCX -allowProvisioningUpdates`,
  install with `xcrun devicectl device install app`. Env vars via `devicectl device process launch
  --environment-variables '{...}'` (omit the flag when empty: '{}' is rejected).
- `Failed to allocate RSD device (0xE8000003)`: `pkill -f CoreDeviceService`, not a replug.
- Test on the phone, not the simulator; one build at a time (the user's Mac CPU).
- Release is blocked on this: 1.0.2 (build 6 with the 60 FPS fix) not uploaded yet.

## Resolution (2026-11-28)
Reproduced on the physical iPhone 14. Root cause was vertex precision: the map uses
`highp`, while raylib's default GLES shader uses `mediump` for near-floor decal
positions. Moving the camera could round marks behind the floor; the 24-bit depth
buffer was not the issue. The render-batch ring was not the cause either.

Commit `4d46b67` adds `SurfaceShader`, a high-precision GLES shader used for blood,
scorch, bullet holes, and contact shadows. A 60-frame controlled pan showed blood
absent in 13/60 frames with the original shader and 0/60 with the fix. Restoring the
original shader in the same executable produced 25/60 absent frames. See
`docs/floor-flicker-validation.md` for the fixture, capture method and measurements.
The signed Release build succeeded, and normal gameplay was checked on-device.
The installed phone was returned to the title screen with test overrides cleared.
