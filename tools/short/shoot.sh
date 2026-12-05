#!/bin/bash
# Film the Short's takes: tools/short/shoot.sh <name-prefix|all> [seed]  ->  build/short/takes/<name>.mp4 (+ .wav, .log, .json)
# Shots are in tools/short/shots.txt. Runs hidden (CHERNOBYL_BACKGROUND=1), one take at a time; the game films itself
# (--record) and its debug log (kills, traps sprung, claymores) is kept beside each take to pick the moments from.
# Film on a quiet machine: --record runs by wall clock, so a slow game repeats frames.
cd "$(dirname "$0")/../.." || exit 1
make -s all >/dev/null || { echo "build failed" >&2; exit 1; }
want=${1:-all}; seed=${2:-1}; out=build/short/takes; mkdir -p $out
while IFS='|' read -r -u 3 name frames flags env; do   # (fd 3: ffmpeg and the game must not eat the list)
  name=$(echo $name); [ -z "$name" ] && continue
  [[ $want == all || $name == $want* ]] || continue
  f=$out/$name.mp4
  envs=(CHERNOBYL_BACKGROUND=1 CHERNOBYL_CLEAN_HUD=1 CHERNOBYL_NO_SCORES=1); for e in $env; do k=${e%%=*}; v=${e#*=}; envs+=("$k=${v//_/ }"); done
  rm -f chernobyl2-debug.log
  env "${envs[@]}" perl -e 'alarm 300; exec @ARGV' ./build/chernobyl2 --no-intro --mute --debug --seed $seed --frames $frames $flags --record $f >$out/$name.log 2>&1 </dev/null
  cp chernobyl2-debug.log $out/$name.json 2>/dev/null
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $f 2>/dev/null)
  echo "$name  ${d:-FAILED}s"
done 3< <(grep -v '^#' tools/short/shots.txt)
