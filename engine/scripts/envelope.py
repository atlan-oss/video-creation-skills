#!/usr/bin/env python3
"""Narration loudness envelope for the character's speech glow. usage: envelope.py <videoDir>

Reads timeline.json and the same clips mux.py uses (ElevenLabs clips/ or Kokoro clips_kokoro/), places each at its
start, and writes <videoDir>/envelope.js: window.MASCOT_ENV = {fps, key, v}. v is loudness per 10 ms mapped to 0..1
(dB between a noise floor and the 97th percentile). The character script (engine/character.js) smooths it (fast attack, slow release) and refuses an
envelope whose key no longer matches the timeline, so re-run this after any re-voice or re-time.
"""
import array, json, math, os, subprocess, sys

FPS, SR = 100, 16000
D = sys.argv[1]
tl = json.load(open(os.path.join(D, 'timeline.json')))
src = tl['clips'] if tl.get('clips') else [
    {'file': os.path.join(D, 'clips_kokoro', l['id'] + '.wav'), 'start': l['start'], 'tempo': l.get('tempo', 1.0)}
    for l in tl['lines']]

n = int(math.ceil(tl['total'] * FPS)) + 1
db = [-90.0] * n
hop = SR // FPS
for c in src:
    tp = float(c.get('tempo', 1.0))
    af = ['-af', f'atempo={tp:.4f}'] if abs(tp - 1) > 1e-3 else []
    f = c['file'] if os.path.isabs(c['file']) else os.path.join(D, c['file'])
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', f, *af, '-ac', '1', '-ar', str(SR),
                          '-f', 's16le', '-'], capture_output=True, check=True).stdout
    a = array.array('h', raw)
    off = int(round(c['start'] * FPS))
    for k in range(0, len(a) // hop):
        seg = a[k * hop:(k + 1) * hop]
        rms = math.sqrt(sum(x * x for x in seg) / hop) / 32768
        i = off + k
        if 0 <= i < n:
            db[i] = max(db[i], 20 * math.log10(rms + 1e-9))

voiced = sorted(x for x in db if x > -60)
if not voiced:
    sys.exit('envelope: no speech found in clips')
top = voiced[int(.97 * (len(voiced) - 1))]
floor = max(-60.0, top - 30)
v = [round(min(1.0, max(0.0, (x - floor) / (top - floor))) ** 1.4, 3) for x in db]  # ^1.4: quiet tails stay low

key = f"{tl['total']:.3f}|" + ",".join(f"{l['start']:.3f}" for l in tl['lines'])
out = os.path.join(D, 'envelope.js')
with open(out, 'w') as f:
    f.write('window.MASCOT_ENV=' + json.dumps({'fps': FPS, 'key': key, 'v': v}, separators=(',', ':')) + ';\n')
print(f'envelope: {out} ({len(v)} samples, speech range {floor:.0f}..{top:.0f} dBFS)')
