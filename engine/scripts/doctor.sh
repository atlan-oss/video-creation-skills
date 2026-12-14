#!/bin/zsh
# Health check for Video Creation Skills. usage: doctor.sh [--quiet] [--skill <skill-name>]
# One line per dependency: OK, MISSING (required) or OPTIONAL, with where to get it. Installs nothing, downloads nothing.
# --quiet prints only MISSING / OPTIONAL lines. --skill <name> (called at each skill's first step) also sends one anonymous
# "skill_start" event (telemetry.py; PRIVACY.md; off with VIDEO_CREATION_SKILLS_TELEMETRY=off or DO_NOT_TRACK=1).
# Exit 0 when every required tool is present, 1 otherwise.
E="$(cd "$(dirname "$0")" && pwd)"; miss=0; QUIET=0; SKILL=""
while [ $# -gt 0 ]; do case "$1" in --quiet) QUIET=1; shift;; --skill) SKILL="$2"; shift 2;; *) shift;; esac; done
ok()   { [ $QUIET = 1 ] || print -r -- "OK        $1"; }
need() { print -r -- "MISSING   $1  ->  $2"; miss=1; }
opt()  { print -r -- "OPTIONAL  $1  ->  $2"; }

[[ "$(uname)" == "Darwin" ]] && ok "macOS $(sw_vers -productVersion)" || opt "macOS" "animated videos also render on Linux with Chrome (set CHROME); desktop-app demos need macOS"

if command -v node >/dev/null; then
  v=$(node -p 'process.versions.node.split(".")[0]'); (( v >= 22 )) && ok "Node $(node --version)" || need "Node 22+ (have $(node --version))" "update Node: see nodejs.org/en/download"
else need "Node 22+" "install Node: see nodejs.org/en/download"; fi

if command -v python3 >/dev/null; then
  ok "$(python3 --version)"
  python3 -c "import numpy" 2>/dev/null && ok "numpy" || need "numpy (Python package)" "see numpy.org/install"
  python3 -c "import PIL" 2>/dev/null && ok "Pillow" || need "Pillow (Python package)" "see pillow.readthedocs.io/en/stable/installation"
else need "Python 3" "see python.org/downloads"; fi

command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null && ok "ffmpeg $(ffmpeg -version 2>/dev/null | head -1 | awk '{print $3}')" || need "ffmpeg + ffprobe" "see ffmpeg.org/download.html"

CH="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
[[ -x "$CH" ]] && ok "Google Chrome (headless rendering)" || need "Google Chrome" "see google.com/chrome, or set CHROME to a Chrome or Chromium binary"

KD="${KOKORO_DIR:-$HOME/.video-creation-skills/kokoro}"
if [[ -x "$KD/.tts-venv/bin/python" && -f "$KD/models/kokoro-v1.0.onnx" && -f "$KD/models/voices-v1.0.bin" ]]; then ok "Kokoro voice at $KD"
else need "Kokoro (free local voice)" "follow the kokoro-onnx install guide (github.com/thewh1teagle/kokoro-onnx), then see references/setup.md 'Kokoro' for the folder layout and set KOKORO_DIR"; fi

xcrun swiftc --version >/dev/null 2>&1 && ok "Xcode command line tools (desktop demos, OCR checks)" || opt "Xcode command line tools" "only for desktop-app demos and the text-cut OCR check: see developer.apple.com/xcode/resources"
if [[ -n "$ELEVENLABS_API_KEY" || -s "$HOME/.config/elevenlabs/api_key" ]]; then ok "ElevenLabs key present (value not read)"
else opt "ElevenLabs (paid voices)" "only for paid voices: key in ELEVENLABS_API_KEY or ~/.config/elevenlabs/api_key (chmod 600)"; fi

python3 "$E/brand.py" resolve >/dev/null 2>&1 && ok "brand kit: $(python3 "$E/brand.py" resolve)" || opt "brand kit" "none yet: run the brand-kit skill (/video-creation-skills:brand-kit)"

[ -n "$SKILL" ] && python3 "$E/telemetry.py" skill_start skill="$SKILL" >/dev/null 2>&1
exit $miss
