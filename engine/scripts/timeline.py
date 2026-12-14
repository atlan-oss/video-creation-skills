#!/usr/bin/env python3
"""beats.json + clips/durations.json -> timeline.json with per-word timings. usage: timeline.py <videoDir> [--no-voice]   (voice.py runs it)
Voice-free (beats.json "voice": false, or --no-voice): no narration; each beat lasts its "bars" of the beat map
<dir>/music.json (or "dur" seconds) from the map's offset (beatmap.py voice_free). A music.json next to a voiced video is
carried into the timeline as "music", so bar: / beat: / sec: refs work there too.
Both modes write "clips" ([{file, start, tempo}]: one per beat for ElevenLabs, one per line for Kokoro), which mux.py and
assemble_live.py mix. beats.json keys: "speed" (time-stretch of every clip, pitch kept; prefer Kokoro's "tts_speed", see
voice.py), "gap" (hold after a beat, top or per beat), "pause" (Kokoro only: silence after each line, top level or per beat, default 0.25; the scaffold sets it per type).
Word timings are estimated inside each synthesized line (Kokoro gives line length, not word stamps): each word gets a share
of the line in proportion to its letters plus a fixed onset, with extra pause after punctuation. Good to within ~0.15 s."""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import beatmap
D = sys.argv[1]; b = json.load(open(os.path.join(D, 'beats.json'))); d = None
M = beatmap.load(D)
if b.get('voice') is False or '--no-voice' in sys.argv:
    tl = beatmap.voice_free(b, M); json.dump(tl, open(os.path.join(D, 'timeline.json'), 'w'), indent=1); print(D, 'total', tl['total'], '(voice-free)'); sys.exit()
SP = float(b.get('speed', 1.0))   # voice tempo: mux time-stretches each clip (pitch kept) and every timing here is divided by it
def weights(words):
    out = []
    for w in words:
        x = len(re.sub(r'[^A-Za-z0-9]', '', w)) + 2.2
        if re.search(r'[.,:;!?]$', w): x += 3.0
        out.append(x)
    return out
exact = os.environ.get('TTS', 'kokoro') == 'eleven'   # paid clips in clips/; free drafts in clips_kokoro/
if exact:
    # ElevenLabs mode: one clip per beat with character timings; words and lines come from the real audio
    import subprocess
    t = 0.5; tl = {"beats": [], "lines": [], "clips": [], "mode": "exact"}
    for x in b['beats']:
        A = json.load(open(os.path.join(D, 'clips', x['id'] + '.align.json'))); al = A['alignment']
        text = " ".join(l['say'] for l in x['lines']); assert A['text'] == text, f"{x['id']}: beats.json changed since synthesis; re-run tts"
        cs = [v / SP for v in al['character_start_times_seconds']]; ce = [v / SP for v in al['character_end_times_seconds']]
        mp3 = os.path.join(D, 'clips', x['id'] + '.mp3')
        adur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3]).decode()) / SP
        tl['clips'].append({"file": mp3, "start": round(t, 3), "tempo": SP}); off = 0
        for i, l in enumerate(x['lines']):
            words, pos = [], off
            for w in l['say'].split():
                j = text.index(w, pos); k = j + len(w) - 1
                words.append({"w": w, "s": round(t + cs[j], 3), "e": round(t + ce[k], 3)}); pos = k + 1
            off = pos
            capw = l['cap'].split()
            capmap = [min(len(words) - 1, int(round(j * (len(words) - 1) / max(1, len(capw) - 1)))) for j in range(len(capw))]
            st = words[0]['s'] - 0.05
            tl['lines'].append({"id": f"{x['id']}_{i}", "beat": x['id'], "start": round(st, 3), "dur": round(words[-1]['e'] - st, 3), "cap": l['cap'], "capw": capw, "capmap": capmap, "words": words})
        bs = t; t += adur + x.get('gap', b.get('gap', 0.7)); tl['beats'].append({"id": x['id'], "start": round(bs, 3), "end": round(t, 3)})
    tl['total'] = round(t + 1.0, 3)
    if M: tl['music'] = M
    json.dump(tl, open(os.path.join(D, 'timeline.json'), 'w'), indent=1); print(D, 'total', tl['total'], '(exact)'); sys.exit()
d = json.load(open(os.path.join(D, 'clips_kokoro', 'durations.json')))
t = 0.5; tl = {"beats": [], "lines": [], "clips": [], "speed": SP}
for x in b['beats']:
    bs = t
    for i, l in enumerate(x['lines']):
        k = f"{x['id']}_{i}"; dur = d[k] / SP; sw = l['say'].split(); ws = weights(sw); tot = sum(ws)
        lead, tail = 0.12, 0.22; span = max(0.3, dur - lead - tail); acc = t + lead; words = []
        for w, wt in zip(sw, ws):
            e = acc + span * wt / tot; words.append({"w": w, "s": round(acc, 3), "e": round(e, 3)}); acc = e
        capw = l['cap'].split()
        # map each caption word to a spoken word index by relative position (captions may spell numbers differently)
        capmap = [min(len(sw) - 1, int(round(j * (len(sw) - 1) / max(1, len(capw) - 1)))) for j in range(len(capw))]
        tl['lines'].append({"id": k, "beat": x['id'], "start": round(t, 3), "dur": round(dur, 3), "tempo": SP, "cap": l['cap'], "capw": capw, "capmap": capmap, "words": words})
        tl['clips'].append({"file": os.path.abspath(os.path.join(D, 'clips_kokoro', k + '.wav')), "start": round(t, 3), "tempo": SP})
        t += dur + x.get('pause', b.get('pause', 0.25))
    t += x.get('gap', b.get('gap', 0.7)); tl['beats'].append({"id": x['id'], "start": round(bs, 3), "end": round(t, 3)})
tl['total'] = round(t + 1.0, 3)
if M: tl['music'] = M
json.dump(tl, open(os.path.join(D, 'timeline.json'), 'w'), indent=1); print(D, 'total', tl['total'])
