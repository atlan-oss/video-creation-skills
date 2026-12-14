#!/bin/bash
# Locate or build the free Kokoro voice (Video Creation Skills). usage: setup_kokoro.sh [--check | --install] [KOKORO_DIR]
#   --check (default)  find a working Kokoro (KOKORO_DIR, else ~/.video-creation-skills/kokoro) and print the export line
#   --install          build one in KOKORO_DIR: a Python 3.12 venv with the pinned packages below and the two model files.
#                      Installing packages and downloading ~340 MB of models needs the user's OK first; this script
#                      asks before doing either.
# Layout it produces (what voice.py / tts_kokoro.py expect):
#   $KOKORO_DIR/.tts-venv/bin/python        the venv (python 3.12)
#   $KOKORO_DIR/models/kokoro-v1.0.onnx     model (sha256 7d5df8ec...)
#   $KOKORO_DIR/models/voices-v1.0.bin      voices (sha256 bca610b8...)
#   $KOKORO_DIR/models/espeak/              rebuilt from espeakng-loader on first use
#   $KOKORO_DIR/pronunciations.json         optional user-wide map ({"Nginx": "engine X"}); brand kits add voice.pronunciations,
#                                           projects add <dir>/pronunciations.json
# The synthesis script itself ships with the plugin (engine/scripts/tts_kokoro.py); KOKORO_DIR only holds the venv and models.
# Pins: `pip freeze` of a working venv (2026-10-17).
set -e
MODE=--check; [ "$1" = --check ] || [ "$1" = --install ] && { MODE=$1; shift; }
KNOWN="$HOME/.video-creation-skills/kokoro"
KD="${1:-${KOKORO_DIR:-$KNOWN}}"
PINS="attrs==26.1.0 cloudpickle==3.1.2 dlinfo==2.0.0 espeakng-loader==0.2.4 flatbuffers==25.12.19 joblib==1.6.0 kokoro-onnx==0.6.1 numpy==2.5.3 onnxruntime==1.30.0 packaging==26.3 phonemizer==3.4.0 protobuf==7.36.2 typing_extensions==4.16.0"
MODEL_URL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
SHA_ONNX=7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5
SHA_VOICES=bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d

check() {   # 0 when $1 holds a venv that imports kokoro_onnx and both model files
  [ -x "$1/.tts-venv/bin/python" ] && [ -f "$1/models/kokoro-v1.0.onnx" ] && [ -f "$1/models/voices-v1.0.bin" ] &&
    "$1/.tts-venv/bin/python" -c "import kokoro_onnx, espeakng_loader" 2>/dev/null
}
if [ "$MODE" = --check ]; then
  for d in "$KD" "$KNOWN"; do
    if check "$d"; then echo "Kokoro OK: $d"; echo "export KOKORO_DIR=\"$d\""; exit 0; fi
  done
  echo "No working Kokoro found (looked in $KD and $KNOWN)."
  echo "Build one with: $0 --install <dir>   (asks before installing ~13 packages and downloading ~340 MB of models)"
  exit 1
fi

# --install
command -v python3.12 >/dev/null || { echo "python3.12 not found (the pins were frozen on 3.12.13): install it first"; exit 2; }
echo "This will, in $KD:"
echo "  1. create .tts-venv with python3.12 and pip install (approved registry/proxy only): $PINS"
echo "  2. download models/kokoro-v1.0.onnx and models/voices-v1.0.bin from $MODEL_URL and check their sha256"
read -r -p "Proceed? [y/N] " ok; [ "$ok" = y ] || [ "$ok" = Y ] || { echo "nothing installed"; exit 3; }
mkdir -p "$KD/models"
[ -x "$KD/.tts-venv/bin/python" ] || python3.12 -m venv "$KD/.tts-venv"
"$KD/.tts-venv/bin/python" -m pip install --quiet $PINS
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -f "$KD/models/$f" ] || curl -fL --proto '=https' -o "$KD/models/$f.part" "$MODEL_URL/$f" && [ -f "$KD/models/$f.part" ] && mv "$KD/models/$f.part" "$KD/models/$f"
done
echo "$SHA_ONNX  $KD/models/kokoro-v1.0.onnx" | shasum -a 256 -c - && echo "$SHA_VOICES  $KD/models/voices-v1.0.bin" | shasum -a 256 -c - ||
  { echo "model checksum mismatch: delete $KD/models and retry, or ask before using these files"; exit 4; }
check "$KD" && { echo "Kokoro ready"; echo "export KOKORO_DIR=\"$KD\""; } || { echo "venv built but kokoro_onnx does not import"; exit 5; }
