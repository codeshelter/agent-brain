#!/bin/bash
# Copyright 2026 Achmad Fienan Rahardianto
# SPDX-License-Identifier: Apache-2.0
# Review aid: one frame from the middle of every clip, tiled into sheets of 9, plus a background-colour sample (right edge, upper third) per frame.
# usage: contact_sheet.sh <video.mp4> <video.timeline.json> <out-dir>
set -euo pipefail
V="$1"; T="$2"; OUT="$3"; mkdir -p "$OUT"
python3 -c "
import json,sys
for c in json.load(open(sys.argv[1])): print(c['clip'], round(c['start']+c['seconds']/2,1))" "$T" | while read n t; do
  ffmpeg -v error -y -ss "$t" -i "$V" -frames:v 1 -vf scale=640:-1 "$OUT/f$(printf %02d "$n").png" </dev/null
  printf 'clip %s at %ss background rgb:' "$n" "$t"
  ffmpeg -v error -ss "$t" -i "$V" -frames:v 1 -vf "crop=4:4:1800:300,scale=1:1" -f rawvideo -pix_fmt rgb24 - </dev/null | od -An -tu1
done
ffmpeg -v error -y -pattern_type glob -i "$OUT/f*.png" -vf "tile=3x3" "$OUT/sheet%02d.png"
ls "$OUT"/sheet*.png
