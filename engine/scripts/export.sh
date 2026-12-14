#!/bin/zsh
# Web copy of a FINISHED video, named <slug>-<platform>-<aspect>.mp4 (one stable name per platform and aspect; no version suffix,
# overwrite in place), plus <slug>-<platform>-<aspect>-poster.jpg and <slug>.transcript.txt.
# usage: export.sh <videoDir> <outDir> [--video out/final.mp4] [--platform linkedin] [--poster-at 0.0]
# - Source: --video, else brief.json "final", else the newest out/*.mp4 (so a post-mux fix, music bed or assembled/stitched cut
#   is what ships, not a stale render). The file it used is printed.
# - Aspect comes from the file itself (ffprobe), never assumed; slug/platform from brief.json (<dir>, <dir>/slides or <dir>/..;
#   default: folder name / web). Transcript: <dir>/beats.json, or each story.json scene's beats.json (slides-then-demo, stories).
# - Poster is a frame of the final video: 0.0 s for shorts and cold opens (frame 0 carries the hook), else the end of the first
#   beat (a reel: 0.0, its intro card). Encoded crf ${CRF:-28}, H.264 yuv420p, AAC 128k, faststart.
set -e; D="$(cd "$1" && pwd)"; O="$2"; shift 2; mkdir -p "$O"; V=""; PLAT=""; PAT=""
while [ $# -gt 0 ]; do case "$1" in --video) V="$2"; shift 2;; --platform) PLAT="$2"; shift 2;; --poster-at) PAT="$2"; shift 2;; *) echo "unknown $1"; exit 2;; esac; done
# the brief: <dir>/brief.json, else <dir>/slides/brief.json, else <dir>/../brief.json (slides-then-demo halves)
read SLUG BPLAT FINAL TYPE INTRO <<< $(python3 -c "
import json,os; D='$D'
p=next((x for x in (D+'/brief.json', D+'/slides/brief.json', os.path.dirname(D)+'/brief.json') if os.path.exists(x)), None); b=json.load(open(p)) if p else {}
print(b.get('slug') or os.path.basename(D), b.get('platform') or 'web', b.get('final') or '-', b.get('type') or '-', b.get('variant',{}).get('intro') or '-')")
PLAT=${PLAT:-$BPLAT}
[ -n "$V" ] && [ ! -f "$V" ] && [ -f "$D/$V" ] && V="$D/$V"     # --video is relative to <videoDir> (as documented) or the cwd
[ -n "$V" ] || { [ "$FINAL" != - ] && V="$D/$FINAL"; }
[ -n "$V" ] || V=$(ls -t "$D"/out/*.mp4 2>/dev/null | grep -v -e '\.music\.mp4$' -e '/review' | head -1)
[ -f "$V" ] || { echo "no finished video in $D/out (pass --video)"; exit 1; }
WH=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$V" | head -1 | cut -d, -f1,2)
ASP=$(python3 -c "
w,h=map(int,'$WH'.split(',')[:2]); r=w/h
print(min({'16x9':16/9,'9x16':9/16,'1x1':1.0,'4x5':0.8}.items(), key=lambda kv: abs(kv[1]-r))[0])")
N="$SLUG-$PLAT-$ASP"
ffmpeg -nostdin -y -loglevel error -i "$V" -c:v libx264 -preset slower -crf ${CRF:-28} -tune animation -g 250 -pix_fmt yuv420p -c:a aac -b:a 128k -ar 44100 -metadata comment="Made with Video Creation Skills. Narration: AI-generated voice; visuals: generated or screen-recorded." -metadata description="AI-generated narration" -movflags +faststart "$O/$N.mp4"
if [ -z "$PAT" ]; then
  PAT=$(python3 -c "
import json,os
if '$TYPE' in ('short-vertical', 'reel') or '$INTRO'=='cold' or not os.path.exists('$D/timeline.json'): print('0.0')
else:
    t=json.load(open('$D/timeline.json')); b0=t['beats'][0]['id']; L=[l for l in t['lines'] if l['beat']==b0]
    print('%.2f'%(L[-1]['start']+L[-1]['dur']+0.15) if L else '0.0')")
fi
ffmpeg -nostdin -y -loglevel error -ss "$PAT" -i "$V" -frames:v 1 -q:v 3 "$O/$N-poster.jpg"
# transcript: <dir>/beats.json (+ intro/beats.json first for a live demo), or every story.json scene's beats.json in order
python3 - "$D" > "$O/$SLUG.transcript.txt" <<'PY'
import json, os, sys
D = sys.argv[1]; out = []
def add(d):
    for f in (os.path.join(d, 'intro', 'beats.json'), os.path.join(d, 'beats.json')):
        if os.path.exists(f):
            bj = json.load(open(f))
            if bj.get('voice') is False: out.append('(music only, no narration)'); continue   # a reel
            out.extend(' '.join(l['cap'] for l in x['lines']) for x in bj['beats'])
if os.path.exists(os.path.join(D, 'beats.json')): add(D)
elif os.path.exists(os.path.join(D, 'story.json')):
    for sc in json.load(open(os.path.join(D, 'story.json')))['scenes']:
        p = os.path.join(D, sc['file']); d = os.path.dirname(p)
        while d.startswith(D) and not os.path.exists(os.path.join(d, 'beats.json')) and d != D: d = os.path.dirname(d)
        if os.path.exists(os.path.join(d, 'beats.json')) and d != D: add(d)
print('\n\n'.join(out))
PY
[ -s "$O/$SLUG.transcript.txt" ] || echo "export: no beats.json found for a transcript (wrote an empty file)"
echo "$(basename "$V") -> $O/$N.mp4 ($WH, $(du -h "$O/$N.mp4" | cut -f1)), poster at ${PAT}s"
# anonymous enum-only event (PRIVACY.md): type, aspect, length bucket, voice engine, platform; no-op when opted out
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$O/$N.mp4" 2>/dev/null)
VOICE=$(python3 -c "
import json,os; D='$D'; b=next((json.load(open(x)) for x in (D+'/beats.json', D+'/slides/beats.json') if os.path.exists(x)), {})
print('none' if b.get('voice') is False else ('eleven' if 'eleven' in json.dumps(b.get('engine','')).lower() or os.path.isdir(D+'/clips_eleven') else 'kokoro'))" 2>/dev/null)
python3 "$(dirname "$0")/telemetry.py" video_exported type="$TYPE" aspect="$ASP" length_bucket="$(python3 -c "import sys; sys.path.insert(0,'$(dirname "$0")'); import telemetry; print(telemetry.length_bucket('${DUR:-x}'))")" voice="${VOICE:-unknown}" platform="$PLAT" >/dev/null 2>&1 || true
