#!/bin/zsh
# Render every scene in its finished state and tile them for an overlap / collision review. Samples 0.6 s before each beat
# ends: after the 1.6 s settle, before the next scene's transition starts (end - 0.3), so no frame is a double exposure.
# FMT defaults to brief.json "aspect"; vertical / square formats tile 4 across. usage: final_sheet.sh <videoDir>
setopt null_glob; set -e; E="$(cd "$(dirname "$0")" && pwd)"; D="$(cd "$1" && pwd)"
FMT=${FMT:-$(python3 -c "import json,os; p='$D/brief.json'; print(json.load(open(p)).get('aspect','16x9') if os.path.exists(p) else '16x9')")}
AT=$(python3 -c "import json; t=json.load(open('$D/timeline.json')); print(','.join(f\"{b['end']-0.6:.2f}\" for b in t['beats']))")
rm -rf "$D/out/final" "$D/out/final_sheet_"*.png; node "$E/render.mjs" "$D/stage.html" $FMT "$D/out/final" --at "$AT" >/dev/null
if [ "$FMT" = 16x9 ]; then T=${TILE:-2x4}; W=${SW:-960}; else T=${TILE:-4x2}; W=${SW:-480}; fi
PER=$(( ${T%x*} * ${T#*x} ))
cd "$D/out/final"; i=0; set -- still_*.png
while [ $# -gt 0 ]; do i=$((i+1)); mkdir -p "../fs$i"; for f in "${@[1,$PER]}"; do cp "$f" "../fs$i/"; done; shift $(( $# < PER ? $# : PER ))
  ffmpeg -nostdin -y -loglevel error -pattern_type glob -i "../fs$i/*.png" -vf "scale=$W:-1,tile=$T" -frames:v 1 "../final_sheet_$i.png"; rm -rf "../fs$i"; done
ls "$D"/out/final_sheet_*.png
