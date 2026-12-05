#!/bin/bash
# Build the YouTube Short:  tools/short/build.sh   ->  build/short/chernobyl2-short.mp4 + contact-sheet.png
# Takes first (tools/short/shoot.sh all; the swarm take is seed 2: tools/short/shoot.sh swarm 2), voice clips in
# build/short/vo/V*.mp3 (ElevenLabs George, tools/short/narration.txt; job in build/short/vo/job.json).
# Cards (PIL) and the mix (numpy) are made here; the video is encoded on the mini (ssh mini, ~/short-work/chernobyl2).
set -e
cd "$(dirname "$0")/../.."
B=build/short; M=short-work/chernobyl2; PY=${PY:-$HOME/.cache/rbterm-demo-tts/venv/bin/python}   # numpy + soundfile
VT=~/.claude/skills/mixing-glitch-free-voiceovers
ssh mini "mkdir -p $M/takes $M/cards $M/tools"
rsync -a $B/takes/*.mp4 mini:$M/takes/
ssh mini "export PATH=/opt/homebrew/bin:\$PATH; cd $M && ffmpeg -nostdin -v error -y -ss 13.0 -i takes/swarm.mp4 -frames:v 1 cards/still_frame.png"
mkdir -p $B/cards; rsync -a mini:$M/cards/still_frame.png $B/cards/
python3 tools/short/cards.py $B
$PY tools/short/mix.py $B
rsync -a $B/cards/ mini:$M/cards/; rsync -a $B/mix.wav $B/mix.json mini:$M/; rsync -a tools/short/ mini:$M/tools/
ssh mini "export PATH=/opt/homebrew/bin:\$PATH; cd $M && python3 tools/edit.py . tools/cut.txt mix.json chernobyl2-short.mp4"
rsync -a mini:$M/chernobyl2-short.mp4 mini:$M/contact-sheet.png $B/
# checks: size, length, sound; loudness; clicks at the cuts; no end blips left in the placed voice
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate -show_entries format=duration -of compact $B/chernobyl2-short.mp4
marks=$(python3 -c "import json; print(','.join(str(m) for m in json.load(open('$B/mix.json'))['marks'][1:]))")
$PY $VT/vo_tails.py check $B/vo/trim/*.wav
$PY $VT/check_audio.py $B/chernobyl2-short.mp4 --marks $marks --premix $B/mix.wav --clips $B/vo/trim/*.wav
