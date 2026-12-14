#!/bin/zsh
# Video Creation Skills health check. usage: doctor.sh [--quiet]
# One line per dependency: OK, MISSING (required) or OPTIONAL, with the command that installs it. Installs nothing.
# Exit 0 when every required tool is present, 1 otherwise.
E="$(cd "$(dirname "$0")" && pwd)"; miss=0
ok()   { [[ "$1" == "--quiet" ]] || print -r -- "OK        $2"; }
need() { print -r -- "MISSING   $1  ->  $2"; miss=1; }
opt()  { print -r -- "OPTIONAL  $1  ->  $2"; }

[[ "$(uname)" == "Darwin" ]] && ok "$1" "macOS $(sw_vers -productVersion)" || opt "macOS" "rendering works on Linux with Chrome at \$CHROME; desktop-app demos need macOS"
command -v brew >/dev/null && ok "$1" "Homebrew" || opt "Homebrew" "see https://brew.sh (or install the tools below another way)"

if command -v node >/dev/null; then
  v=$(node -p 'process.versions.node.split(".")[0]'); (( v >= 22 )) && ok "$1" "Node $(node --version)" || need "Node 22+ (have $(node --version))" "brew upgrade node"
else need "Node 22+" "brew install node"; fi

if command -v python3 >/dev/null; then
  ok "$1" "$(python3 --version)"
  python3 -c "import numpy" 2>/dev/null && ok "$1" "numpy" || need "numpy" "python3 -m pip install --user numpy"
  python3 -c "import PIL" 2>/dev/null && ok "$1" "Pillow" || need "Pillow" "python3 -m pip install --user Pillow"
else need "Python 3" "brew install python"; fi

command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null && ok "$1" "ffmpeg $(ffmpeg -version 2>/dev/null | head -1 | awk '{print $3}')" || need "ffmpeg + ffprobe" "brew install ffmpeg"

CH="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
[[ -x "$CH" ]] && ok "$1" "Google Chrome (headless rendering)" || need "Google Chrome" "install from google.com/chrome, or set CHROME=<path to a Chrome/Chromium binary>"

if [[ -n "$KOKORO_DIR" && -d "$KOKORO_DIR" ]]; then ok "$1" "Kokoro voice at \$KOKORO_DIR"
else
  k=$(zsh "$E/setup_kokoro.sh" --check 2>/dev/null | grep -m1 'export KOKORO_DIR' )
  [[ -n "$k" ]] && opt "Kokoro found but not exported" "add to ~/.zshrc: $k" || need "Kokoro (free local voice)" "zsh $E/setup_kokoro.sh --install ~/.video-creation-skills/kokoro   (about 340 MB, asks first)"
fi

xcrun swiftc --version >/dev/null 2>&1 && ok "$1" "Xcode command line tools (desktop demos, OCR checks)" || opt "Xcode command line tools" "xcode-select --install   (desktop-app demos and text-cut OCR only)"
if [[ -n "$ELEVENLABS_API_KEY" || -s "$HOME/.config/elevenlabs/api_key" ]]; then ok "$1" "ElevenLabs key present (value not read)"
else opt "ElevenLabs (paid voices)" "only for paid voices: put the key in ~/.config/elevenlabs/api_key (chmod 600) or ELEVENLABS_API_KEY"; fi

python3 "$E/brand.py" resolve >/dev/null 2>&1 && ok "$1" "brand kit: $(python3 "$E/brand.py" resolve)" || opt "brand kit" "none yet: run the brand-kit skill (/video-creation-skills:brand-kit)"
exit $miss
