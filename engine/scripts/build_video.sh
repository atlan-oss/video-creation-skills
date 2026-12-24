#!/bin/zsh
# usage: build_video.sh <videoDir> [stills|video|lint|all] [--no-voice]
#   --no-voice (or beats.json "voice": false, the reel type): no narration and no captions; each beat lasts its "bars" of the
#   beat map <dir>/music.json (or "dur" seconds); the arranged bed (make_music.py --arrange, built on demand by
#   music_bed.py) is the only soundtrack. bar: / beat: / sec: refs work in the stage (engine.md "Music-timed builds").
#   A voiced video with a music.json whose sections carry "at" anchors gets them fitted to its beats (beatmap.py align).
#   TTS=eleven VOICE_ID=<id>  -> ElevenLabs (one request per beat, exact word timings; paid clips are reused if beats.json is unchanged)
#   FMT (16x9|9x16|1x1|4x5) defaults to brief.json "aspect"; FPS defaults to 30. A beat may carry its own "voice" id.
#   TTS=kokoro (default)      -> local Kokoro through voice.py (free; word timings estimated; only changed lines re-voiced).
#                                Voice: beats.json "kokoro_voice" (top, beat or line), else $VOICE, else af_heart; speed:
#                                "tts_speed" (top, beat or line; Kokoro's own, pitch-safe).
#   Video mode waits while a screen recording runs (another agent's take drops frames under render load).
#   STILLS=lines              -> stills at 75% of every line instead of 80% of each beat's last line
#   Music: brief.json variant.music (~/.cache/video-creation-skills/music/<mood>.m4a, made on first use) is mixed under the voice after mux (music_bed.py); MUSIC=none skips.
set -e; E="$(cd "$(dirname "$0")" && pwd)"; D="$(cd "$1" && pwd)"; MODE=${2:-all}
[ "$MODE" = --no-voice ] && { MODE=all; NOVOICE=1; }; [ "${3:-}" = --no-voice ] && NOVOICE=1
NOVOICE=${NOVOICE:-$(python3 -c "import json; print(1 if json.load(open('$D/beats.json')).get('voice') is False else 0)")}
BRIEF=$D/brief.json; [ -f "$BRIEF" ] || BRIEF=$(dirname "$D")/brief.json     # slides-then-demo: slides/ reads the project brief
FMT=${FMT:-$(python3 -c "import json,os; p='$BRIEF'; print(json.load(open(p)).get('aspect','16x9') if os.path.exists(p) else '16x9')")}
export FPS=${FPS:-30}
# settle time before a scene leaves: 1.6 s for explainers, 1.0 s for shorts (fast cuts are the format); brief.json "hold" overrides
export HOLD=${HOLD:-$(python3 -c "import json,os; p='$BRIEF'; b=json.load(open(p)) if os.path.exists(p) else {}; print(b.get('hold', 1.0 if b.get('type')=='short-vertical' else 1.6))")}
# a video voiced with ElevenLabs stays ElevenLabs: without TTS set, a later lint / stills / video run re-voiced it with Kokoro and
# rewrote timeline.json over the paid clips (2026-10-30). The voice comes from the clips' own align files.
if [ -z "${TTS:-}" ] && [ -n "$(python3 -c "import json,os; print(1 if any(os.path.exists('$D/clips/'+x['id']+'.align.json') for x in json.load(open('$D/beats.json'))['beats']) else '')")" ]; then
  export TTS=eleven VOICE_ID=${VOICE_ID:-$(python3 -c "import json,os; b=json.load(open('$D/beats.json'))['beats']; a=[json.load(open(p)) for p in ('$D/clips/'+x['id']+'.align.json' for x in b) if os.path.exists(p)]; print(a[0].get('voice','') if a else '')")}
  MODEL=${MODEL:-$(python3 -c "import json,os; b=json.load(open('$D/beats.json'))['beats']; a=[json.load(open(p)) for p in ('$D/clips/'+x['id']+'.align.json' for x in b) if os.path.exists(p)]; print(a[0].get('model','') if a else '')")}; [ -n "$MODEL" ] && export MODEL || unset MODEL
  echo "voice: ElevenLabs clips found ($VOICE_ID): keeping them (TTS=kokoro to switch)"
fi
# the stage loads <dir>/engine/ (copied at scaffold): refresh it from the plugin so new lints and fixes apply to old videos
# (a stale copy hid the CONTRAST lint, 2026-10-30). Pin a video to its copy with an empty <dir>/engine/.pin.
# Brand: when engine/brand.json names a kit folder that still exists and any kit file is newer than the bundle, re-bundle
# (brand.py bundle: bundle.css, brand.css, brand.json, fonts) and refresh character.js, so a kit edit reaches the next build.
if [ -d "$D/engine" ] && [ ! -f "$D/engine/.pin" ]; then
  for f in engine.js base.css ui-kit.css reel-kit.css reel-kit.js launch-kit.css launch-kit.js; do [ -f "$E/$f" ] && [ -f "$D/engine/$f" ] && cp -p "$E/$f" "$D/engine/$f"; done
  python3 - "$E" "$D" <<'PY' || echo "brand: refresh failed (the video keeps its bundled copy)"
import json, os, shutil, sys
E, D = sys.argv[1], sys.argv[2]; sys.path.insert(0, E); import brand
p = os.path.join(D, 'engine', 'brand.json')
kit = (json.load(open(p)).get('kit') or '') if os.path.isfile(p) else ''
if kit and os.path.isfile(os.path.join(kit, 'brand.json')):
    newest = max(os.path.getmtime(os.path.join(dp, f)) for dp, _, fs in os.walk(kit) for f in fs if not dp.startswith(os.path.join(kit, '.preview')))
    if newest > os.path.getmtime(p): brand.bundle(kit, D)
b = brand.load(D); ch = (b.get('character') or {}).get('script') if kit else None
src = os.path.join(kit, ch) if ch and os.path.isfile(os.path.join(kit, ch)) else os.path.join(E, '..', 'assets', 'characters', 'buddy', 'buddy.js')
dst = os.path.join(D, 'engine', 'character.js')
if os.path.isfile(src) and os.path.isfile(dst): shutil.copy2(src, dst)
PY
fi
export KOKORO_DIR=${KOKORO_DIR:-$HOME/.video-creation-skills/kokoro}
if [ "$NOVOICE" = 1 ]; then
  echo "voice: none (voice-free build: beats timed by the beat map)"
elif [ "${TTS:-kokoro}" = eleven ]; then
  # re-voice only when the spoken text, voice or model changed (speed, captions and notes are free to edit)
  STALE=$(python3 -c "
import json,os
b=json.load(open('$D/beats.json')); v='${VOICE_ID}'; m='${MODEL:-eleven_v4}'
def bad(x):
    p=os.path.join('$D','clips',x['id']+'.align.json')
    if not os.path.exists(p): return True
    a=json.load(open(p)); return a['text']!=' '.join(l['say'] for l in x['lines']) or a.get('voice')!=x.get('voice',v) or a.get('model')!=m
print(1 if any(bad(x) for x in b['beats']) else 0)")
  if [ "$STALE" = 1 ]; then
    # spend gate: prints the billable batch and stops unless APPROVE=<hash> matches it (tts_eleven.py)
    python3 "$E/tts_eleven.py" "$D" --voice "${VOICE_ID:?set VOICE_ID}" ${MODEL:+--model} ${MODEL:+$MODEL} ${APPROVE:+--approve} ${APPROVE:+$APPROVE} || { echo "voice not generated: review the spend above, then re-run with APPROVE=<hash>"; exit 2; }
  fi
else
  # one Kokoro path for every type (voice.py): per-line tts_speed / kokoro_voice, re-voices only what changed
  python3 "$E/voice.py" "$D" --no-story || { echo "voice failed (voice.py above)"; exit 2; }
fi
TTS=${TTS:-kokoro} python3 "$E/timeline.py" "$D" $([ "$NOVOICE" = 1 ] && echo --no-voice || true); mkdir -p "$D/out"
# music sections anchored to beats ("at" in music.json) land on them: fit the tempo and bars, then re-time with the new map
[ "$NOVOICE" != 1 ] && [ -f "$D/music.json" ] && grep -q '"at"' "$D/music.json" && { python3 "$E/beatmap.py" align "$D" && TTS=${TTS:-kokoro} python3 "$E/timeline.py" "$D"; }
# plugin-launch look: stage.html is written from the shot file and the new timing (launch_stage.py; references/launch-film.md)
[ -f "$D/launch.json" ] && { python3 "$E/launch_stage.py" "$D" || { echo "launch_stage failed (the reason is above)"; exit 3; }; }
# the character's speech glow reads envelope.js (narration loudness, keyed to this timeline); rewrite it after every re-time
# (voice-free builds skip it: no speech, no glow envelope)
[ "$NOVOICE" != 1 ] && grep -qE 'data-char=|id="mascot"' "$D/stage.html" 2>/dev/null && { python3 "$E/envelope.py" "$D" || { echo "envelope failed (the character glow needs it)"; exit 2; }; }
python3 "$E/check_refs.py" "$D" || { echo "broken triggers: fix stage.html (refs must match spoken words)"; exit 3; }
python3 "$E/check_brand.py" "$D" || true          # brand copy + look: banned words, em dashes, one highlight focal, one gradient, logo on intro/outro
python3 "$E/check_story.py" "$D" > "$D/.story.log" || true; tail -12 "$D/.story.log"   # story contract (|| true: under set -e a hard story line must print, not exit silently)
# THREAD (hard): the hook names the same example the product scenes show (brief "subject"); a video render refuses without it
if grep -q '^story: THREAD the\|^story: THREAD no' "$D/.story.log" && [ "$MODE" = video ]; then echo "story THREAD failed: the hook and the demo must follow one example (brief \"subject\")"; exit 3; fi
[ -f "$D/feedback.json" ] && { python3 "$E/ledger.py" "$D" | tail -3 || true; }
node "$E/render.mjs" "$D/stage.html" $FMT "$D/out" --lint --lint-summary || { [ "$MODE" = lint ] && exit 3; echo "pacing lint failed: fix before rendering video (see above)"; [ "$MODE" = video ] && exit 3; }
[ "$MODE" = lint ] && exit 0
if [ "$MODE" != video ]; then
  AT=$(python3 -c "
import json; t=json.load(open('$D/timeline.json')); L={}
if '${STILLS:-beats}' == 'lines': print(','.join(f\"{l['start']+l['dur']*0.75:.2f}\" for l in t['lines'])); raise SystemExit
for l in t['lines']: L[l['beat']]=l
print(','.join(f\"{L[b['id']]['start']+L[b['id']]['dur']*0.8:.2f}\" if b['id'] in L else f\"{b['start']+(b['end']-b['start'])*0.8:.2f}\" for b in t['beats']))")
  # a failed render must never leave the previous sheet looking current
  rm -rf "$D/out/stills" "$D/out/sheet.png"
  node "$E/render.mjs" "$D/stage.html" $FMT "$D/out/stills" --at "$AT" > "$D/out/.stills.log" 2>&1 || { echo "stills FAILED:"; grep -m3 -E "Error|error|at " "$D/out/.stills.log"; exit 4; }
  N=$(ls "$D/out/stills" | wc -l | tr -d ' '); C=3; SW=640; [ "$FMT" = 16x9 ] || { C=5; SW=360; }
  ffmpeg -nostdin -y -loglevel error -pattern_type glob -i "$D/out/stills/still_*.png" -vf "scale=$SW:-1,tile=${C}x$(( (N + C - 1) / C ))" -frames:v 1 "$D/out/sheet.png"
  echo "stills: $D/out/sheet.png"
fi
if [ "$MODE" != stills ]; then
  # never render under a screen recording (it drops the take's frames): wait while a take holds the recording lock
  # (wait_idle.sh: executable-name based, never a command-line pattern; VIDEO_CREATION_SKILLS_NO_WAIT=1 skips)
  [ -f "$E/wait_idle.sh" ] && { bash "$E/wait_idle.sh" --for render || echo "wait_idle: gave up waiting; rendering anyway"; }
  rm -rf "$D/out/frames"; node "$E/render.mjs" "$D/stage.html" $FMT "$D/out/frames" | tail -1
  python3 "$E/mux.py" "$D" "$D/out/frames" "$D/out/$(basename $D).mp4" $FPS
  [ "${MUSIC:-}" = none ] || python3 "$E/music_bed.py" "$D" "$D/out/$(basename $D).mp4"
fi
