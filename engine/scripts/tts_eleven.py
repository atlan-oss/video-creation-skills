#!/usr/bin/env python3
"""Narration with ElevenLabs (text-to-speech/with-timestamps): one request per beat, so intonation carries across a beat's
lines, plus exact character timings for the captions. Writes <videoDir>/clips/<beat>.mp3 + <beat>.align.json.
The key comes from $ELEVENLABS_API_KEY or ~/.config/elevenlabs/api_key and is never printed or written anywhere.
usage: tts_eleven.py <videoDir> [--voice ID] [--model eleven_v3] [--only b1,b2] [--approve HASH]
Spend gate: without --approve it prints exactly what would be billed (beats,
characters, a hash of the batch) and stops. Show that to the user; re-run with --approve <hash> once they agree. The hash
covers beat ids, text, voice and model, so any edit after approval needs a new approval. Beats with "locked": true are
never re-voiced: a changed locked beat is an error, so an accepted take can't be replaced by accident.
Pronunciation maps (assets/pronunciations.json, the kit's voice.pronunciations) are Kokoro-only: ElevenLabs gets the written
text so its character timings match the captions word for word; fix a mispronounced brand word in the say text itself.
       tts_eleven.py --sample "text" --voice ID --name label --out DIR"""
import json, os, sys, base64, argparse, urllib.request, urllib.error
ap = argparse.ArgumentParser(); ap.add_argument('dir', nargs='?'); ap.add_argument('--voice', default='8nrCzpcW3j4By5SgCxTv')  # Emma
ap.add_argument('--model', default='eleven_v4'); ap.add_argument('--only', default=''); ap.add_argument('--sample', default='')
ap.add_argument('--approve', default=''); ap.add_argument('--name', default='sample'); ap.add_argument('--out', default='.'); ap.add_argument('--stability', type=float, default=0.40); ap.add_argument('--force', action='store_true')
a = ap.parse_args()
KEY = os.environ.get('ELEVENLABS_API_KEY') or open(os.path.expanduser('~/.config/elevenlabs/api_key')).read().strip()

def synth(text, prev="", nxt="", voice=None):
    voice = voice or a.voice
    vs = {"stability": a.stability, "similarity_boost": 0.75}
    if not a.model.startswith("eleven_v4"): vs.update(style=0.0, use_speaker_boost=True)   # v4 takes stability and similarity only
    body = {"text": text, "model_id": a.model, "voice_settings": vs, "apply_text_normalization": "auto"}
    if a.model != "eleven_v3":   # v3 rejects request stitching; v2 uses the neighbours for intonation only
        if prev: body["previous_text"] = prev
        if nxt: body["next_text"] = nxt
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                                 data=json.dumps(body).encode(), headers={"xi-api-key": KEY, "Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=180))
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs HTTP {e.code}: {e.read().decode()[:400]}")
    al = r.get("alignment") or r.get("normalized_alignment")
    return base64.b64decode(r["audio_base64"]), al

if a.sample:
    os.makedirs(a.out, exist_ok=True); audio, al = synth(a.sample)
    open(os.path.join(a.out, f"{a.name}.mp3"), "wb").write(audio)
    print(a.name, f"{al['character_end_times_seconds'][-1]:.1f}s", len(a.sample), "chars"); sys.exit()
b = json.load(open(os.path.join(a.dir, 'beats.json'))); clips = os.path.join(a.dir, 'clips'); os.makedirs(clips, exist_ok=True)
only = set(a.only.split(',')) if a.only else None; total = 0
texts = [" ".join(l['say'] for l in x['lines']) for x in b['beats']]
todo = []
for i, x in enumerate(b['beats']):
    if only and x['id'] not in only: continue
    text = texts[i]; ap_ = os.path.join(clips, f"{x['id']}.align.json")
    v = x.get('voice', a.voice)   # a beat may name its own voice (two-voice dialogue: one beat per speaker turn)
    if not a.force and os.path.exists(ap_) and os.path.exists(ap_[:-11] + '.mp3'):
        A = json.load(open(ap_))
        if (A.get('text'), A.get('voice'), A.get('model')) == (text, v, a.model): continue   # paid clip still valid: reuse it
    if x.get('locked'): sys.exit(f"{x['id']} is locked but its text, voice or model changed: unlock it in beats.json or revert the edit")
    todo.append((i, x, text, v))
import hashlib
plan = hashlib.sha256(json.dumps([[x['id'], t, v, a.model] for _, x, t, v in todo]).encode()).hexdigest()[:12]
if not todo: print("nothing to voice: every clip matches beats.json"); sys.exit()
if a.approve != plan:
    for _, x, t, v in todo: print(f"  {x['id']}: {len(t)} chars")
    print(f"spend: {len(todo)} beat(s), {sum(len(t) for *_, t, _v in todo)} characters on {a.model} -> approve with --approve {plan} (APPROVE={plan} for build_video.sh)")
    sys.exit(2)
for i, x, text, v in todo:
    # neighbours condition intonation; across a speaker change they would bleed the other voice's cadence, so drop them
    pv = texts[i - 1] if i and b['beats'][i - 1].get('voice', a.voice) == v else ""
    nx = texts[i + 1] if i + 1 < len(texts) and b['beats'][i + 1].get('voice', a.voice) == v else ""
    audio, al = synth(text, pv, nx, v); total += len(text)
    open(os.path.join(clips, f"{x['id']}.mp3"), "wb").write(audio)
    json.dump({"text": text, "voice": v, "model": a.model, "alignment": al}, open(os.path.join(clips, f"{x['id']}.align.json"), "w"))
    print(x['id'], f"{al['character_end_times_seconds'][-1]:.1f}s")
print("characters sent:", total)
