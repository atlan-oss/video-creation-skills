#!/bin/bash
# Scaffold a live demo project with the current best defaults.
# usage: new_demo.sh <dir> --surface web|desktop|cli|story [--url URL] [--app NAME|BUNDLE_ID] [--cmd "COMMAND"]
#                    [--no-intro] [--brief <path to brief.json>] [--slug <slug>] [--brand <kitDir> | --no-brand]
# Recording is off by default. Naming one product turns it on for this demo only: <dir>/scope.json gets "recording": "on" and
# that one product, and every recorder refuses to start without it. Pass the option only when the user named the product:
#   --url        web: the user's own product, one http(s) address (a demo/sandbox account with synthetic data). Takes start
#                only there and requests that leave it are blocked. Its API on another address: "extra_origins", user-confirmed.
#   --app        desktop: the user's own macOS app, by name or bundle id; the only app deskdrive will drive for this demo
#   --cmd        cli (required): the user's own command-line tool; the only program term_record will run
#   --brand      the brand kit (default: brand.py resolve from the demo's parent folder, then the cwd). No kit: exit 3
#                (run the brand-kit skill first). --no-brand: neutral defaults (tests only). The kit is bundled into
#                <dir>/engine/ (brand.json: frame colour, fonts, logo, name, cta for the intro / outro cards).
#   --no-intro   no intro/ folder and no intro card (slides-then-demo: the slides ARE the intro), "music": null
#   --brief      the brief to use (slides-then-demo: ../brief.json); its variant.voice becomes the demo's kokoro_voice so
#                the narrator never changes at the handoff. Without it a brief.json is written here (every surface).
#   web      beats.json, intro/beats.json, steps.json (the actions, keyed to spoken words; plain data), live.json
#   desktop  beats.json, intro/beats.json, steps.py (deskdrive plan), live.json (cursor drawn in post, crop)
#   cli      beats.json, scenario.json (term_record: the declared CLI, run directly), edl.json (narration-anchored), live.json
#   story    story.json + one sub-folder per surface (scaffold each with this script)
# Defaults: free Kokoro voice at tts_speed 1.0 (pace from pause and gap), gap 1.2 s, no redaction, prewarm, soft transitions, limiter auto,
# spotlights on text-heavy screens. Next steps print at the end. Safety (review.md G6): record a demo/sandbox account with
# synthetic data only; never show secrets, tokens, auth/identity/admin screens, real people's personal data or an unfiltered
# list of customer/tenant names (do account and workspace switching off camera, in prep).
set -e
D="$1"; shift; SURF=web; NOINTRO=""; BRIEF=""; SLUG=""; URL=""; APP=""; CMD=""; KIT=""; NOBRAND=""
while [ $# -gt 0 ]; do case "$1" in --surface) SURF="$2"; shift 2;; --no-intro) NOINTRO=1; shift;; --brief) BRIEF="$2"; shift 2;; --slug) SLUG="$2"; shift 2;;
  --url) URL="$2"; shift 2;; --app) APP="$2"; shift 2;; --cmd) CMD="$2"; shift 2;; --brand) KIT="$2"; shift 2;; --no-brand) NOBRAND=1; shift;;
  *) echo "unknown option $1"; exit 2;; esac; done
[ -n "$D" ] || { sed -n 2,24p "$0"; exit 2; }
[ -n "$SLUG" ] || SLUG=$(basename "$D" | tr 'A-Z_ ' 'a-z--')
case "$SURF" in web|desktop|cli|story) ;; *) echo "surface must be web|desktop|cli|story"; exit 2;; esac
[ "$SURF" != cli ] || [ -n "$CMD" ] || { echo "--surface cli needs --cmd \"<your product's CLI command>\""; exit 2; }
# one demo, one product, of the surface's own kind
case "$SURF" in web) [ -z "$APP$CMD" ];; desktop) [ -z "$URL$CMD" ];; cli) [ -z "$URL$APP" ];; story) [ -z "$URL$APP$CMD" ];; esac || {
  echo "one demo records one product: --url for web, --app for desktop, --cmd for cli (a story names it in each sub-demo)"; exit 2; }
[ -e "$D/beats.json" ] || [ -e "$D/story.json" ] && { echo "$D already holds a project; not overwriting"; exit 3; }
SK="$(cd "$(dirname "$0")" && pwd)"
# the brand kit, before anything is written: none found -> exit 3 with the NO_BRAND message (brief.py find_kit)
KIT=$(python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import brief; print(brief.find_kit(sys.argv[2], sys.argv[3] or None, sys.argv[4] == '1'))" "$SK" "$D" "$KIT" "${NOBRAND:-0}") || { echo "$KIT"; exit 3; }
mkdir -p "$D/raw" "$D/out"
# --app: a bundle id as given, or an app name resolved to its bundle id (local lookup, no network)
BUNDLE="$APP"
if [ -n "$APP" ] && ! printf '%s' "$APP" | grep -qE '^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$'; then
  BUNDLE=$(osascript -e 'on run a' -e 'id of app (item 1 of a)' -e 'end run' "$APP" 2>/dev/null || true)
  [ -n "$BUNDLE" ] || { echo "app \"$APP\" not found on this Mac: the demo keeps the name (deskdrive resolves it when the app is installed)"; BUNDLE="$APP"; }
fi
# the demo's scope: recording is on only when the user named the product (cdp_lib.mjs, term_record.py, desk_plan.py enforce it)
[ "$SURF" = story ] || PYTHONPATH="$SK" python3 - "$D" "$SURF" "$URL" "$BUNDLE" "$CMD" <<'PY'
import json, os, shlex, sys, urllib.parse
import desk_plan
d, surf, url, app, cmd = sys.argv[1:6]; product = app if surf == 'desktop' else ''
if product and desk_plan.system_app(product): sys.exit(f'"{product}" is a system, terminal or password app: name your own product')
if surf == 'web' and url:
    o = urllib.parse.urlsplit(url)
    if o.scheme not in ('http', 'https') or not o.hostname: sys.exit(f'--url must be one http or https address, not {url}')
    product = f'{o.scheme}://{o.netloc.split("@")[-1]}'
if surf == 'cli': product = shlex.split(cmd)[0]
sc = {'_note': 'What this demo may record: one product, turned on by naming it. Takes refuse to start without "recording": "on". Claude never edits this file on its own; it changes only what the user confirms.',
      'recording': 'on' if product else 'off', 'surface': surf, 'product': product}
if surf == 'web': sc['extra_origins'] = []
json.dump(sc, open(os.path.join(d, 'scope.json'), 'w'), indent=1)
print(f'recording: on, for {product} only' if product else 'recording: off (no product named: scaffold again with --' + {'web': 'url', 'desktop': 'app'}[surf] + ' to record)')
PY
python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import brief; brief.install_brand(sys.argv[2], sys.argv[3])" "$SK" "$D" "$KIT"
BNAME=$(python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import brand; print(brand.load(sys.argv[2])['name'])" "$SK" "$D")
BCTA=$(python3 -c "import sys,json; sys.path.insert(0, sys.argv[1]); import brand; print(json.dumps(brand.load(sys.argv[2]).get('cta') or '<one line>')[1:-1])" "$SK" "$D")
UPPER=$(printf '%s' "$BNAME" | tr '[:lower:]' '[:upper:]')
EXTRA=$(python3 -c "import json,sys; print(''.join(f' \"{k}\": {json.dumps(v)},' for k, v in (('url', sys.argv[1]), ('app', sys.argv[2])) if v))" "$URL" "$APP")
# the narrator: the given brief's variant.voice (slides-then-demo handoff), else Kokoro af_heart
VOICE=af_heart
if [ -n "$BRIEF" ]; then VOICE=$(python3 -c "import json,sys; b=json.load(open(sys.argv[1])); print((b.get('variant') or {}).get('voice') or 'af_heart')" "$(cd "$D" && cd "$(dirname "$BRIEF")" && pwd)/$(basename "$BRIEF")" 2>/dev/null || echo af_heart); fi
brief_json() {   # $1 type, $2 extra json fields: a brief so export.sh, cards and the critic have one
  [ -n "$BRIEF" ] && return 0
  [ -e "$D/brief.json" ] && return 0
  cat > "$D/brief.json" <<EOB
{
 "type": "$1", "engine": "live", "slug": "$SLUG", "aspect": "16x9", "platform": "youtube", "fps": 30,
 "request": "<the user's request, verbatim>", "audience": "<who watches>", "source": "<where every claim comes from>",
 "external": false, "title": "<2-4 short words>", "kicker": "<AREA>", "cta": "$BCTA",$EXTRA
 "variant": {"intro": "ink", "outro": "wordmark", "voice": "$VOICE", "tts_speed": 1.0}$2
}
EOB
}
printf 'raw/\nout/\nclips_kokoro/\nintro/clips_kokoro/\n*.wav\n' > "$D/.gitignore"

beats() {   # $1 = file, $2 = beat prefix
cat > "$1" <<EOF
{
 "_note": "Source: <where every claim comes from>. say = spoken, cap = caption (<= 42 chars per block after splitting). tts_speed: Kokoro synthesis speed, keep 1.0 (~150 wpm; pace with "pause" after each line and "gap" after a beat), per file / beat / line. gap: hold after a beat; put navigation there.",
 "kokoro_voice": "$VOICE",
 "tts_speed": 1.0, "pause": 0.45,
 "gap": 1.2,
 "beats": [
  {"id": "${2}1", "q": "What will I be able to do after this?", "value": "<why it matters to the viewer>", "next": "<why the next beat follows>",
   "lines": [{"say": "One short sentence that states the promise.", "cap": "One short sentence that states the promise."}]},
  {"id": "${2}2", "q": "<the one question this beat answers>", "value": "<...>", "next": "<...>", "gap": 2.0,
   "lines": [{"say": "Name the thing on screen as the cursor reaches it.", "cap": "Name the thing on screen as the cursor reaches it."}]}
 ]
}
EOF
}
intro() { [ -n "$NOINTRO" ] && return 0; mkdir -p "$D/intro"; cat > "$D/intro/beats.json" <<EOF
{"kokoro_voice": "$VOICE", "tts_speed": 1.0, "pause": 0.45, "gap": 0.4, "beats": [{"id": "i1", "q": "Why watch?", "value": "<the stake>", "next": "the product",
  "lines": [{"say": "The hook: the problem in one sentence.", "cap": "The hook: the problem in one sentence."}]}]}
EOF
}

case "$SURF" in
web)
  beats "$D/beats.json" t; intro
  cat > "$D/steps.json" <<'EOF'
{
 "_note": "Plain data, never script (live-demo.md, Steps). at: a line id, a spoken word (t2_0@name) or a line end (t2_0$) from timeline.json; offset: seconds. Page changes (tab, nav, row) go in the gap BEFORE the line; inside a line only move to or click what the voice names, on its word. fx 1.05 rests the arrow just right of the label. Steps inside an embedded page: \"in\": \"frame\". Check: node demo_steps.mjs steps.json",
 "page": {"main": "main", "prewarm": []},
 "steps": [
  {"t": 0, "do": "show"},
  {"at": "t2_0", "offset": -1.6, "do": "click", "target": {"find": "btn", "text": "<tab or nav label>"}},
  {"at": "t2_0@name", "offset": -0.5, "do": "move", "target": {"find": "leaf", "text": "<exact text on screen>"}, "fx": 1.05}
 ]
}
EOF
  brief_json tutorial
  if [ -n "$NOINTRO" ]; then INTROJ='"music": null,'; else INTROJ="\"intro\": {\"dir\": \"intro\", \"kicker\": \"$UPPER · <AREA>\", \"title\": \"<2-4 short words>\", \"subtitle\": [\"<balanced line one>\", \"<line two>\"], \"hold\": 0.6},"; fi
  [ -n "$BRIEF" ] && INTROJ="$INTROJ
 \"brief\": \"$BRIEF\","
  cat > "$D/live.json" <<EOF
{
 "raw": "raw/take1.mp4",
 "out": "out/$SLUG-web-16x9.mp4",
 "margin": 80,
 $INTROJ
 "outro": {"at": "<last line id>", "lines": [["<plain part> ", "<emphasis>"]], "foot": "<product> · $BNAME", "hold": 1.8},
 "camera": "auto",
 "transitions": "soft",
 "limiter": "auto",
 "sfx": true,
 "spotlights": []
}
EOF
  U="${URL:-<url>}"
  NEXT="node $SK/explore.mjs $U $D/explore/p --w 1280 --h 660 [--frame <sub>]; python3 $SK/voice.py $D && node $SK/rehearse.mjs $U $D/steps.json --w 1280 --h 660 [--frame <sub>] && node $SK/record_headless.mjs $U $D/steps.json $D/raw/take1.mp4 --w 1280 --h 660 --scale 2 --delay 9000 [--prewarm $U] [--frame <sub>] && python3 $SK/assemble_live.py $D && python3 $SK/review.py $D" ;;
desktop)
  beats "$D/beats.json" t; intro; brief_json tutorial
  BUNDLE="${BUNDLE:-<bundle id or app name, e.g. com.example.app (new_demo.sh --app NAME)>}"
  cat > "$D/steps.py" <<'EOF'
#!/usr/bin/env python3
"""timeline.json -> steps.json for deskdrive (the desktop app given with --app). Run: python3 steps.py > steps.json
prep (off camera, no clock): switch account or workspace HERE (never on camera: switchers list real tenant and customer names; G6),
navigate, `ensure` tabs open, visit every tab once so nothing loads on cue. steps: move/click/scroll/key/type/wait/ensure,
targets by AX role + label (match prefix|exact|contains, nth, within). Open list rows by their name AXStaticText.
Leave >= 1.5 s between a move and the next click; start tab clicks >= 2.5 s before their line (rehearse --press prints
projected LATE). Inside a line, click only what the voice names, on its word."""
import json, re
t = json.load(open('timeline.json')); L = {l['id']: l for l in t['lines']}
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
def at(ref, d=0.0):
    i, _, w = ref.partition('@'); l = L[i]
    if not w: return round(l['start'] + d, 3)
    return round(next(x['s'] for x in l['words'] if norm(x['w']).startswith(norm(w))) + d, 3)
plan = {
 "bundle": "__BUNDLE__",
 "view": [0, 0, 1280, 660],
 "prep": [
  {"do": "click", "role": "AXLink", "label": "<page to start on>"},
 ],
 "steps": [
  {"t": at('t2_0', -2.6), "do": "click", "role": "AXRadioButton", "label": "<tab label with its count, e.g. Source 1>", "match": "exact"},
  {"t": at('t2_0@name', -0.4), "do": "move", "role": "AXStaticText", "label": "<exact text>"},
 ],
}
print(json.dumps(plan, indent=1))
EOF
  python3 -c "import sys; p=sys.argv[1]; t=open(p).read(); open(p,'w').write(t.replace('__BUNDLE__', sys.argv[2]))" "$D/steps.py" "$BUNDLE"
  if [ -n "$NOINTRO" ]; then INTROJ='"music": null,'; else INTROJ="\"intro\": {\"dir\": \"intro\", \"kicker\": \"$UPPER · <AREA>\", \"title\": \"<2-4 short words>\", \"subtitle\": [\"<line one>\", \"<line two>\"], \"hold\": 0.6},"; fi
  cat > "$D/live.json" <<EOF
{
 "raw": "raw/take1.mp4",
 "out": "out/$SLUG-desktop-16x9.mp4",
 "margin": 80,
 "crop": [0, 0, 1280, 660],
 "cursor": "post",
 $INTROJ
 "outro": {"at": "<last line id>", "lines": [["<plain> ", "<emphasis>"]], "foot": "<product> · $BNAME", "hold": 1.8},
 "camera": "auto",
 "transitions": "soft",
 "limiter": "auto",
 "sfx": true
}
EOF
  NEXT="python3 $SK/voice.py $D && (cd $D && python3 steps.py > steps.json) && bash $SK/deskdrive.sh rehearse $D/steps.json --press && bash $SK/deskdrive.sh take $D/steps.json $D/raw/take1.mp4 | tee $D/raw/take1.stdout && python3 $SK/assemble_live.py $D && python3 $SK/review.py $D" ;;
cli)
  beats "$D/beats.json" b; intro; mkdir -p "$D/src"
  brief_json tutorial
  # the take runs in the project folder (where this scaffold was made)
  WORK="$PWD"
  # the declared program itself, run directly in the project folder (never through a shell)
  CMDJ=$(python3 -c "import json,shlex,sys; print(json.dumps(shlex.split(sys.argv[1])))" "$CMD")
  cat > "$D/scenario.json" <<EOM
{
 "_note": "Runs the declared program in $WORK. Use sample data and a throwaway config: no secrets, tokens or real customer names on screen (G6). Add type/key/wait_idle steps for an interactive tool. term_record.py prints the exact command and all typed text first: show it to the user and run with --approved only after they agree.",
 "cmd": $CMDJ,
 "cwd": "$WORK",
 "cols": 110, "rows": 32,
 "cast": "src/terminal.cast", "events": "src/events.jsonl",
 "max_seconds": 900, "cps": 40,
 "steps": [
  {"do": "wait_idle", "quiet": 4, "limit": 600, "event": "turn_done"},
  {"do": "exit"}
 ]
}
EOM
  TITLE=$(printf '%s' "${CMD%% *}" | tr -cd 'A-Za-z0-9._-')
  cat > "$D/edl.json" <<'EOM'
{
 "_note": "Source times: 'flash+S' = S seconds of the replay's narration clock (the cast's own time). 'until' = the narration ref where the NEXT segment starts (speed computed; a re-voice re-times the cut; a segment may never play faster than real time). Skips become fast-forwards (jumps when faster than x4). No crop: the replay fills the frame.",
 "out": "raw/take1.mp4", "size": [2560, 1320], "pad": "#141519", "ff": 1.2,
 "segments": [
  {"src": "src/terminal.mp4", "in": "flash+3.0", "out": "flash+7.0", "until": "b1_0$"},
  {"src": "src/terminal.mp4", "in": "flash+7.4", "out": "flash+12.0", "action": "⌘V ⏎", "until": "b2_0@reads"}
 ]
}
EOM
  if [ -n "$NOINTRO" ]; then INTROJ='"music": null,'; else INTROJ="\"intro\": {\"dir\": \"intro\", \"kicker\": \"$UPPER · <AREA>\", \"title\": \"<2-4 short words>\", \"subtitle\": [\"<line one>\", \"<line two>\"], \"hold\": 0.6},"; fi
  cat > "$D/live.json" <<EOM
{
 "raw": "raw/take1.mp4",
 "out": "out/$SLUG-cli-16x9.mp4",
 "margin": 80,
 $INTROJ
 "outro": {"at": "<last line id>", "lines": [["<plain> ", "<emphasis>"]], "foot": "$BNAME", "hold": 1.8},
 "camera": "terminal",
 "spotlights": [{"from": "b2_0@reads", "to": "b2_0\$", "find": ["<first line of the block>", "<last line>"], "label": "<what it shows>"}],
 "limiter": "auto",
 "sfx": false
}
EOM
  NEXT="python3 $SK/term_record.py $D/scenario.json (prints the command: show it to the user), then after their yes python3 $SK/term_record.py $D/scenario.json --approved | tee $D/src/record.log; node $SK/record_headless.mjs --replay $D/src/terminal.cast $D/src/terminal.mp4 --title '$TITLE · $SLUG'; then write the narration to events.jsonl, python3 $SK/voice.py $D, python3 $SK/edl_cut.py $D/edl.json, python3 $SK/assemble_live.py $D, python3 $SK/review.py $D" ;;
story)
  cat > "$D/story.json" <<'EOF'
{
 "_note": "One take per surface; each scene opens on the frame the last closed on (stitch.py checks >= 0.95) or declares an app-switch. Record a web scene and its bridge in ONE take (story-demo.md).",
 "out": "out/<slug>-youtube-16x9.mp4",
 "crossfade": 0.5,
 "music": {"file": "music/bed.mp3", "under_lu": 12, "duck_db": -8},
 "scenes": [
  {"file": "web/out/scene1.mp4", "trim": [0, null]},
  {"file": "bridge/out/scene2.mp4"},
  {"file": "cli/out/scene3.mp4", "transition": "app-switch"}
 ]
}
EOF
  rmdir "$D/raw" 2>/dev/null || true
  NEXT="$0 $D/web --surface web; (bridge: an EDL over the web take, edl.json 'in': 'flash+<s>'); $0 $D/cli --surface cli; then python3 $SK/stitch.py $D/story.json && python3 $SK/review.py $D --story story.json" ;;
esac
echo "scaffolded $SURF demo in $D"
echo "next: $NEXT"
