#!/usr/bin/env bash
# Nothing a user publishes may credit this plugin or Claude: scaffolds of every type and ending, and the exported MP4's metadata.
# usage: bash tests/test_no_credit.sh   (needs zsh, python3 with numpy and Pillow, ffmpeg; no browser, no network)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; S="$ROOT/engine/scripts"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; bad=0
WORDS='Made with|Video Creation Skills|Claude'
fail(){ echo "FAIL: $1"; bad=$((bad+1)); }
n=0
while read -r type look; do
  d="$T/$type${look:+-$look}"; n=$((n+1))
  zsh "$S/new_video.sh" "$d" --type "$type" ${look:+--look "$look"} --seed 3 --no-brand >"$T/log" 2>&1 || { fail "$type $look: scaffold"; tail -3 "$T/log"; continue; }
  for f in brief.json beats.json stage.html cards.json launch.json; do
    [ -f "$d/$f" ] && grep -nE "$WORDS" "$d/$f" && fail "$type $look: $f"
  done
done < <(python3 - "$ROOT" <<'PY'
import json, sys
d = json.load(open(sys.argv[1] + '/engine/assets/layouts/styles.json'))
for t, s in d['styles'].items():
    if s.get('engine') in ('live', 'story', 'slides+live'): continue
    print(t)
for l in d['looks']:
    if l != '_note': [print(t, l) for t in (['reel'] if l in ('film', 'plugin-launch') else ['concept-explainer', 'tutorial', 'launch'])]
PY
)
python3 - "$S" "$WORDS" <<'PY' || fail "closing cards"
import re, sys
sys.path.insert(0, sys.argv[1]); import cards
hit = [d for d in cards.OUTROS if re.search(sys.argv[2], cards.outro_html(d, 'Start free', example='Do it', items=[{'text': 'a'}])[1])]
print('closing cards with a credit:', hit) if hit else None; sys.exit(bool(hit))
PY
# export: a 2 s file whose own metadata carries a credit must come out clean
V="$T/concept-explainer"; mkdir -p "$V/out"
ffmpeg -nostdin -y -loglevel error -f lavfi -i testsrc=s=640x360:r=25:d=2 -f lavfi -i sine=d=2 -shortest -metadata comment="Made with Video Creation Skills" -metadata artist=Claude -pix_fmt yuv420p "$V/out/final.mp4"
zsh "$S/export.sh" "$V" "$T/exp" >"$T/log" 2>&1 || { fail "export"; tail -3 "$T/log"; }
found=0; for f in "$T"/exp/*; do
  found=$((found+1)); basename "$f" | grep -qiE 'video-creation-skills|claude|made-with' && fail "file name $(basename "$f")"
  case "$f" in *.txt) grep -nE "$WORDS" "$f" && fail "transcript";; *) ffprobe -v error -show_format -show_streams "$f" | grep -E "$WORDS" && fail "$(basename "$f") metadata";; esac
done
[ "$found" = 3 ] || fail "export wrote $found file(s), expected 3"
[ "$bad" = 0 ] && echo "OK: $n scaffolds, every closing card and one export carry no credit" || { echo "$bad problem(s)"; exit 1; }
