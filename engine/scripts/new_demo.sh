#!/bin/bash
# Scaffold a live demo project with the current best defaults.
# usage: new_demo.sh <dir> --surface web|desktop|cli|story [--url URL] [--app NAME|BUNDLE_ID] [--cmd "COMMAND"]
#                    [--no-intro] [--brief <path to brief.json>] [--slug <slug>] [--brand <kitDir> | --no-brand]
#   --url        web: the user's own product to record (a demo/sandbox account with synthetic data). Its origin becomes the
#                demo's scope (<dir>/scope.json): takes refuse to start elsewhere and block navigation off it.
#   --app        desktop: the user's own macOS app, by name or bundle id; the only app deskdrive will drive for this demo
#   --cmd        cli: the user's product CLI to record (default: claude); the only program term_record will run
#   --brand      the brand kit (default: brand.py resolve from the demo's parent folder, then the cwd). No kit: exit 3
#                (run the brand-kit skill first). --no-brand: neutral defaults (tests only). The kit is bundled into
#                <dir>/engine/ (brand.json: frame colour, fonts, logo, name, cta for the intro / outro cards).
#   --no-intro   no intro/ folder and no intro card (slides-then-demo: the slides ARE the intro), "music": null
#   --brief      the brief to use (slides-then-demo: ../brief.json); its variant.voice becomes the demo's kokoro_voice so
#                the narrator never changes at the handoff. Without it a brief.json is written here (every surface).
#   web      beats.json, intro/beats.json, choreo.py (top + optional iframe script), live.json
#   desktop  beats.json, intro/beats.json, steps.py (deskdrive plan), live.json (cursor drawn in post, crop)
#   cli      beats.json, scenario.json (term_record; for Claude Code an allowlist of read-only tools), edl.json (narration-anchored), live.json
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
[ -e "$D/beats.json" ] || [ -e "$D/story.json" ] && { echo "$D already holds a project; not overwriting"; exit 3; }
SK="$(cd "$(dirname "$0")" && pwd)"
# the brand kit, before anything is written: none found -> exit 3 with the NO_BRAND message (brief.py find_kit)
KIT=$(python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import brief; print(brief.find_kit(sys.argv[2], sys.argv[3] or None, sys.argv[4] == '1'))" "$SK" "$D" "$KIT" "${NOBRAND:-0}") || { echo "$KIT"; exit 3; }
mkdir -p "$D/raw" "$D/out"
# the demo's scope: the one product this demo may record (record_headless/explore/rehearse, term_record, deskdrive enforce it)
python3 - "$D" "$URL" "$APP" "${CMD:-$([ "$SURF" = cli ] && echo claude)}" <<'PY'
import json, os, sys, urllib.parse
d, url, app, cmd = sys.argv[1:5]
o = urllib.parse.urlsplit(url) if url else None
sc = {'_note': "What this demo may record. Only the user edits this file (add their product's other origins here).",
      'origins': [f'{o.scheme}://{o.netloc}'] if o and o.scheme in ('http', 'https') and o.netloc else [],
      'app': app or '', 'cmd': os.path.basename(cmd.split()[0]) if cmd else ''}
json.dump(sc, open(os.path.join(d, 'scope.json'), 'w'), indent=1)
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
  cat > "$D/choreo.py" <<'EOF'
#!/usr/bin/env python3
"""timeline.json -> choreo.js (top document) [+ choreo_frame.js (an iframe app, record with --frame <url-substring>)].
Steps are keyed to spoken words: at('t2_0@formula') is that word's start; at('t2_0', -1.5) is 1.5 s before the line.
Rules (live-demo.md): page changes (tab, nav, row) go in the gap BEFORE the line; inside a line only move/click what
the voice names, on its word. Helpers (choreo_lib.js): move, click(el, {then, dwell, scroll}), btn, roleTab, leaf, row,
navItem, typeInto, clickWhen/moveWhen (wait up to 6 s for the target: lists that filter after typing, tabs that load),
scrollSmooth, scrollToText, selectText, hideCur/placeCur/show, settled. Run: python3 choreo.py"""
import json, os, re
t = json.load(open('timeline.json')); L = {l['id']: l for l in t['lines']}
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
def at(ref, d=0.0, nth=0):
    i, _, w = ref.partition('@'); l = L[i]
    if not w: return l['start'] + d
    hits = [x for x in l['words'] if norm(x['w']).startswith(norm(w))]
    assert hits, f'no word {ref}'
    return hits[nth]['s'] + d
def end(i, d=0.0): return L[i]['start'] + L[i]['dur'] + d
# never redact or hide unless the user asked (a blurred screen reads as broken): then add "user_asked_redaction": true and
# say what is hidden. Record synthetic data instead of hiding real data (G6).
CFG = {'mainSelector': 'main', 'prewarm': [],           # prewarm: tab/button names opened once before the flash
       'accent': json.load(open('engine/brand.json'))['colors']['primary'] if os.path.exists('engine/brand.json') else None}   # click pulse
TOP = [
 (0.0, "show()"),
 (at('t2_0', -1.6), "click(btn('<tab or nav label>'))"),            # in the gap before the line that describes the page
 (at('t2_0@name', -0.5), "move(leaf('<exact text on screen>'), 1.05, 0.5)"),   # fx 1.05: the arrow rests just right of the label, never on it
 # anything that appears after a search, a load or a tab switch: wait for it (never a bare click on the clock)
 # (at('t3_0', -2.0), "clickWhen(() => row('<row title>'), {dwell: 0.45})"), (at('t3_0@x', -0.3), "moveWhen(() => leaf('<text>'), 1.05, 0.5)"),
]
FRAME = []   # steps inside an embedded app (an iframe, e.g. a dashboard inside a portal): e.g. (at('t3_0', -1.5), "click(roleTab('Settings'))")
# choreo_lib.js: $VIDEO_CREATION_SKILLS_SCRIPTS, then $SK (the plugin's engine/scripts), then this demo's engine/ copy, then the scaffold-time path
_libp = next(p for p in [os.path.join(d, 'choreo_lib.js') for d in (os.environ.get('VIDEO_CREATION_SKILLS_SCRIPTS'), os.environ.get('SK')) if d]
             + ['engine/choreo_lib.js', os.path.join('__SK__', 'choreo_lib.js')] if os.path.isfile(p))
lib = open(_libp).read()
def emit(S, go):
    steps = ',\n'.join(f'  [{int(round(s * 1000))}, () => {{ {js}; }}]' for s, js in sorted(S))
    return 'window.__demoCfg = ' + json.dumps(CFG) + ';\n' + lib + f"\nwindow.__choreo = [\n{steps}\n];\n" + ('window.__go();' if go else '')
open('choreo.js', 'w').write(emit(TOP, True))
if FRAME: open('choreo_frame.js', 'w').write(emit(FRAME, False))
print('top', len(TOP), 'steps' + (f', frame {len(FRAME)}' if FRAME else ''))
EOF
  python3 -c "import sys; p=sys.argv[1]; t=open(p).read(); open(p,'w').write(t.replace('__SK__', sys.argv[2]))" "$D/choreo.py" "$SK"
  cp "$SK/choreo_lib.js" "$D/engine/"     # a private copy, like the stage engine (choreo.py falls back to it)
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
  NEXT="node $SK/explore.mjs $U $D/explore/p --w 1280 --h 660 [--frame <sub>]; python3 $SK/voice.py $D && (cd $D && python3 choreo.py) && node $SK/rehearse.mjs $U $D/choreo.js --w 1280 --h 660 [--frame <sub>] && node $SK/record_headless.mjs $U $D/choreo.js $D/raw/take1.mp4 --w 1280 --h 660 --scale 2 --delay 9000 [--prewarm $U] [--frame <sub>] && python3 $SK/assemble_live.py $D && python3 $SK/review.py $D" ;;
desktop)
  beats "$D/beats.json" t; intro; brief_json tutorial
  # --app: a bundle id as given, or an app name resolved to its bundle id (local lookup, no network)
  BUNDLE="$APP"
  if [ -n "$APP" ] && ! printf '%s' "$APP" | grep -qE '^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$'; then
    BUNDLE=$(osascript -e "id of app \"$APP\"" 2>/dev/null || true)
    [ -n "$BUNDLE" ] || { echo "app \"$APP\" not found on this Mac: steps.py keeps the name (deskdrive resolves it when the app is installed)"; BUNDLE="$APP"; }
  fi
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
  NEXT="python3 $SK/voice.py $D && (cd $D && python3 steps.py > steps.json) && $SK/deskdrive.sh rehearse $D/steps.json --press && $SK/deskdrive.sh take $D/steps.json $D/raw/take1.mp4 | tee $D/raw/take1.stdout && python3 $SK/assemble_live.py $D && python3 $SK/review.py $D" ;;
cli)
  beats "$D/beats.json" b; intro; mkdir -p "$D/src"
  brief_json tutorial
  # the take folder: a short scratch path OUTSIDE any repo (no parent CLAUDE.md loads; the header shows ~/demo/<slug>)
  WORK="$HOME/demo/$SLUG"; mkdir -p "$WORK"
  CMD="${CMD:-claude}"; CASTP="$(cd "$D" && pwd)/src"
  if [ "${CMD%% *}" = claude ]; then
    # Claude Code (a good example, not a requirement): the take folder's CLAUDE.md says what the session may use
    [ -e "$WORK/CLAUDE.md" ] || cat > "$WORK/CLAUDE.md" <<'EOM'
# <Project>

<What the assistant needs for this demo: where the sample data lives, which read-only tools to use, the exact item to open.>
Use the synthetic sample data only. Never print secrets, tokens, credentials or real people's or customers' names.
Never change anything from here: read and explain only.
Keep answers short: at most 12 lines of about 80 characters, no tables (the terminal is 110 columns).
EOM
    cat > "$D/scenario.json" <<EOM
{
 "_note": "Recorded in $WORK (outside any repo; its CLAUDE.md scopes the session). permissions allowlist: Claude Code runs with --permission-mode dontAsk and only allow_tools (full Claude Code ids of READ-ONLY tools, e.g. mcp__<server>__<read_tool>), so no permission prompt is ever on screen and nothing else can run. A reusable allow/deny list can live in a policy_file next to this scenario (term_record.py docs). 110x32 so the text reads with no push.",
 "cmd": ["claude", "--setting-sources", "project,local", "--strict-mcp-config", "--mcp-config", "<mcp.json with only the read-only server>", "--settings", "{\"disableAllHooks\": true, \"promptSuggestionEnabled\": false}"],
 "cwd": "$WORK",
 "cols": 110, "rows": 32,
 "permissions": "allowlist",
 "cast": "$CASTP/terminal.cast", "events": "$CASTP/events.jsonl",
 "max_seconds": 900, "cps": 40,
 "allow_tools": ["<mcp__server__read_only_tool>"],
 "policy": [],
 "steps": [
  {"do": "wait_quiet", "secs": 3, "limit": 40},
  {"do": "dialog", "match": "trust\\\\s*this\\\\s*folder", "choose": "Yes, I trust"},
  {"do": "wait_quiet", "secs": 3, "limit": 30},
  {"do": "type", "text": "<the prompt, naming the exact item>", "paste": true, "event": "prompt_sent"},
  {"do": "key", "keys": "\\\\r"},
  {"do": "wait_idle", "quiet": 8, "limit": 600, "event": "turn_done"},
  {"do": "exit"}
 ]
}
EOM
    TITLE=claude
  else
    # any other command: a clean shell ($ prompt, no rc files) in the take folder; the command is typed like a person would
    CMDJ=$(python3 -c "import json,sys; print(json.dumps(sys.argv[1]))" "$CMD")
    cat > "$D/scenario.json" <<EOM
{
 "_note": "Recorded in $WORK (outside any repo) in a clean bash with a plain prompt. Use sample data and a throwaway config: no secrets, tokens or real customer names on screen (G6). Add type/key/wait_idle steps for an interactive tool.",
 "cmd": ["bash", "--norc", "--noprofile"],
 "env": {"PS1": "\$ "},
 "cwd": "$WORK",
 "cols": 110, "rows": 32,
 "cast": "$CASTP/terminal.cast", "events": "$CASTP/events.jsonl",
 "max_seconds": 900, "cps": 40,
 "policy": [],
 "steps": [
  {"do": "wait_quiet", "secs": 1, "limit": 20},
  {"do": "type", "text": $CMDJ, "event": "prompt_sent"},
  {"do": "key", "keys": "\\\\r"},
  {"do": "wait_idle", "quiet": 4, "limit": 600, "event": "turn_done"},
  {"do": "exit"}
 ]
}
EOM
    TITLE=$(printf '%s' "${CMD%% *}" | tr -cd 'A-Za-z0-9._-')
  fi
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
  printf 'window.__choreo=[[<last cast ms + 1500>, () => {}]]; window.__go(9000);\n' > "$D/src/term_choreo.js"
  cp "$SK/term_replay.html" "$D/src/"
  NEXT="python3 $SK/term_record.py $D/scenario.json | tee $D/src/record.log; node $SK/record_headless.mjs 'term_replay.html?cast=terminal.cast&title=$TITLE%20%C2%B7%20$SLUG' $D/src/term_choreo.js $D/src/terminal.mp4 --serve $D/src --profile \$(mktemp -d) --w 1280 --h 660 --scale 2; then write the narration to events.jsonl, python3 $SK/voice.py $D, python3 $SK/edl_cut.py $D/edl.json, python3 $SK/assemble_live.py $D, python3 $SK/review.py $D" ;;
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
