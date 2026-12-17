#!/bin/bash
# Copyright 2026 Achmad Fienan Rahardianto
# SPDX-License-Identifier: Apache-2.0
# Installs Kokoro-82M (ONNX build) into a private venv, once. This is the only step that can need the network;
# building videos afterwards uses nothing online.
# usage: setup_tts.sh [dir]   (default ~/.claude/cache/onboarding-video/tts)
# Offline: put kokoro-v1.0.onnx and voices-v1.0.bin in a folder (plus the wheels of kokoro-onnx and soundfile and
# their dependencies, if pip has no index) and run  KOKORO_SRC=<folder> setup_tts.sh
set -euo pipefail
DIR="${1:-${ONBOARDING_TTS_DIR:-$HOME/.claude/cache/onboarding-video/tts}}"
REL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
mkdir -p "$DIR" && cd "$DIR"
# Prefer a venv; where python3-venv/ensurepip is missing, install into ./lib and wrap python with PYTHONPATH.
if [ ! -x venv/bin/python ]; then
  if ! python3 -m venv venv 2>/dev/null || [ ! -x venv/bin/pip ]; then
    rm -rf venv; mkdir -p venv/bin
    pip install -q --target "$DIR/lib" kokoro-onnx soundfile imageio-ffmpeg pillow numpy
    printf '#!/bin/sh\nexport PYTHONPATH=%s/lib${PYTHONPATH:+:$PYTHONPATH}\nexec python3 "$@"\n' "$DIR" > venv/bin/python; chmod +x venv/bin/python
  fi
fi
[ -x venv/bin/pip ] && venv/bin/pip -q install imageio-ffmpeg pillow numpy
if [ -n "${KOKORO_SRC:-}" ]; then
  venv/bin/python -c "import kokoro_onnx, soundfile" 2>/dev/null || venv/bin/pip -q install --no-index --find-links "$KOKORO_SRC" kokoro-onnx soundfile
  for f in kokoro-v1.0.onnx voices-v1.0.bin; do [ -s "$f" ] || cp "$KOKORO_SRC/$f" "$f"; done
else
  venv/bin/python -c "import kokoro_onnx, soundfile" 2>/dev/null || venv/bin/pip -q install kokoro-onnx soundfile
  [ -s kokoro-v1.0.onnx ] || curl -fsSL -o kokoro-v1.0.onnx "$REL/kokoro-v1.0.onnx"
  [ -s voices-v1.0.bin ] || curl -fsSL -o voices-v1.0.bin "$REL/voices-v1.0.bin"
fi
venv/bin/python - <<EOF
from kokoro_onnx import Kokoro
wav, sr = Kokoro("$DIR/kokoro-v1.0.onnx", "$DIR/voices-v1.0.bin").create("Ready.", voice="af_heart", lang="en-us")
assert len(wav) > 0 and sr == 24000
print("kokoro ok: $DIR/venv/bin/python")
EOF
