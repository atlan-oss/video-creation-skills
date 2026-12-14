#!/usr/bin/env python3
"""Synthesise the skill's music beds (~/.cache/video-creation-skills/music/<mood>.m4a, on first use) from code: no samples, no downloads, so they carry no licence
risk (self-generated, released by the authors as CC0). House music mood (a kit picks one with audio.music_mood): clean electronic or
piano-led, 80-120 BPM, builds subtly, never an EDM drop, leaves room for the voice. Each bed is a bar-aligned loop of ~40 s,
mastered to about -20 LUFS so music_bed.py can sit it under narration. Deterministic (fixed RNG seed).
usage: make_music.py [mood ...]     (default: all)        needs numpy + ffmpeg

Arranged beds with sections (reels and music-timed videos; CC0 synthesis, never a download):
  make_music.py --arrange <dir>/music.json [--out <file.m4a>]      bed for that beat map (default <dir>/music/arranged.m4a;
                                                                  writes "bed" into music.json when it had none)
  make_music.py --bpm 120 --sections intro:2,drop:6,breakdown:2,outro:3 [--mood M (default: the brand kit's audio.music_mood, else pulse-drive)] --out x.m4a
Sections (beatmap.kind): intro (pad, bass, light hats from bar 2, a sparse pluck; a soft riser into a drop), build (adds an
eighth-note kick, a riser and a snare roll), drop (an impact on bar 1, four-on-the-floor kick, eighth bass, hats, claps on
2 and 4, a pluck arpeggio), breakdown (pad and piano, no drums, ~8 dB down), outro (a final hit, then the chord rings out).
Restrained by the house mood: no sub-bass wobble, no vocal chops, a short riser. One static gain to ~-18 LUFS; music_bed.py brings
the finished mix to -16."""
import os, subprocess, sys, tempfile, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SR = 44100
# Beds are generated on first use into a cache, not shipped (deterministic, so every machine gets identical bytes).
OUT = os.path.join(os.environ.get('VIDEO_CREATION_SKILLS_CACHE') or os.path.expanduser('~/.cache/video-creation-skills'), 'music')
MOODS = ['calm-pad', 'bright-pluck', 'pulse-drive', 'playful-keys', 'minimal-piano']
rng = np.random.default_rng(7)
N = lambda m: 440.0 * 2 ** ((m - 69) / 12)        # MIDI -> Hz


def env(n, a=0.01, r=0.3, sus=True):
    t = np.arange(n) / SR; e = np.minimum(1, t / max(a, 1e-4))
    return e * (np.exp(-t / r) if not sus else np.minimum(1, np.maximum(0, (n / SR - t) / max(r, 1e-3))))


def tone(f, dur, kind='sine', a=0.01, r=0.3, sus=False, det=0.0):
    n = int(dur * SR); t = np.arange(n) / SR
    if kind == 'pad':
        x = sum(np.sin(2 * np.pi * f * (1 + d) * t + p) for d, p in ((0, 0), (0.004, 1.3), (-0.0035, 2.1))) / 3
        x += 0.18 * np.sin(2 * np.pi * 2 * f * t)
    elif kind == 'pluck':
        x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.08) + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / 0.05)
    elif kind == 'piano':
        x = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.2 + k * 0.9)) / k ** 1.3 for k in range(1, 7))
    elif kind == 'mallet':
        x = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 4.0 * f * t) * np.exp(-t / 0.03)
    elif kind == 'bass':
        x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    else:
        x = np.sin(2 * np.pi * f * t)
    return x * env(n, a, r, sus)


def kick(dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR; f = 50 + 70 * np.exp(-t / 0.04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)


def hat(dur=0.06):
    n = int(dur * SR); x = rng.standard_normal(n); x = np.diff(x, prepend=0)   # crude high-pass
    return x * np.exp(-np.arange(n) / SR / 0.018) * 0.25


def place(buf, x, at, g=1.0):
    i = int(at * SR); j = min(len(buf), i + len(x)); buf[i:j] += g * x[:j - i]


CHORDS = {  # four-bar progressions, MIDI notes
    'maj': [[53, 57, 60, 64], [57, 60, 64, 67], [50, 53, 57, 60], [46, 50, 53, 57]],     # Fmaj7 Am7 Dm7 Bbmaj7
    'lift': [[48, 55, 60, 64], [55, 59, 62, 67], [57, 60, 64, 69], [53, 57, 60, 65]],    # C G Am F (voiced open)
    'cool': [[50, 57, 60, 65], [46, 53, 57, 62], [48, 55, 58, 64], [45, 52, 57, 60]],    # Dm9-ish Bb C7 Am
}


def bed(mood):
    spec = {'calm-pad': (88, 'maj'), 'bright-pluck': (108, 'lift'), 'pulse-drive': (116, 'cool'), 'playful-keys': (104, 'lift'), 'minimal-piano': (80, 'maj')}
    bpm, prog = spec[mood]; beat = 60 / bpm; bar = 4 * beat; bars = int(np.ceil(40 / bar / 4) * 4); L = bars * bar
    buf = np.zeros(int(L * SR) + SR)
    for b in range(bars):
        ch = CHORDS[prog][b % 4]; t0 = b * bar; sect = b // 4          # sections of 4 bars: layers enter gradually
        if mood in ('calm-pad', 'bright-pluck', 'pulse-drive', 'minimal-piano'):
            for m in ch: place(buf, tone(N(m), bar + 0.4, 'pad', a=0.6, r=0.6, sus=True), t0, 0.07 if mood != 'minimal-piano' else 0.035)
        place(buf, tone(N(ch[0] - 12), bar, 'bass', a=0.02, r=0.25, sus=True), t0, 0.10 if mood != 'minimal-piano' else 0.06)
        if mood == 'calm-pad' and sect >= 1:
            for k in (0, 2): place(buf, tone(N(ch[(k + b) % 4] + 12), 1.5, 'piano', a=0.005), t0 + k * 2 * beat, 0.09)
        if mood == 'bright-pluck':
            pat = [0, 2, 1, 3, 2, 1, 3, 2]
            for k, p in enumerate(pat):
                if sect == 0 and k % 2: continue
                place(buf, tone(N(ch[p] + 12), 0.5, 'pluck', a=0.003, r=0.18), t0 + k * beat / 2, 0.11)
            if sect >= 1:
                for k in range(4): place(buf, kick() * 0.6, t0 + k * beat, 0.22 if k % 2 == 0 else 0.0)
        if mood == 'pulse-drive':
            for k in range(8): place(buf, tone(N(ch[0] - 12), beat / 2 * 0.9, 'bass', a=0.004, r=0.08), t0 + k * beat / 2, 0.12)
            for k in range(4): place(buf, kick(), t0 + k * beat, 0.30 if sect >= 1 else 0.0)
            for k in range(8): place(buf, hat(), t0 + k * beat / 2 + beat / 4, 0.5 if sect >= 2 else 0.25)
            if sect >= 1:
                for k, p in enumerate([3, 2, 1, 2]): place(buf, tone(N(ch[p] + 12), 0.4, 'pluck', a=0.003, r=0.15), t0 + k * beat + beat / 2, 0.07)
        if mood == 'playful-keys':
            mel = [0, 2, 3, 2, 1, 3, 2, 0] if b % 2 == 0 else [3, 2, 1, 0, 2, 1, 3, 3]
            for k, p in enumerate(mel):
                if k in (3, 7) and sect == 0: continue
                place(buf, tone(N(ch[p] + 12), 0.35, 'mallet', a=0.002, r=0.09), t0 + k * beat / 2, 0.13)
            for k in (0, 2): place(buf, tone(N(ch[0] - 12), 0.25, 'pluck', a=0.003, r=0.1), t0 + k * beat, 0.16)
            for k in (1, 3): place(buf, hat(0.04), t0 + k * beat, 0.35)
        if mood == 'minimal-piano':
            notes = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12]
            for k, m in enumerate(notes): place(buf, tone(N(m), 2.5, 'piano', a=0.004), t0 + k * beat, 0.12 if k else 0.15)
    x = buf[:int(L * SR)]
    tail = buf[int(L * SR):]; x[:len(tail)] += tail                      # wrap the release into the start: seamless loop
    x /= np.max(np.abs(x)) + 1e-9
    d = int(0.011 * SR); st = np.stack([x, np.concatenate([np.zeros(d), x[:-d]]) * 0.92 + x * 0.08], 1)   # gentle width
    return (st * 0.7 * 32767).astype(np.int16), bpm, L


def crash(dur=1.6):
    n = int(dur * SR); x = np.diff(rng.standard_normal(n + 1)); t = np.arange(n) / SR
    return x * np.exp(-t / 0.45) * 0.22


def clap(dur=0.18):
    n = int(dur * SR); x = np.diff(rng.standard_normal(n + 1)); t = np.arange(n) / SR
    e = np.exp(-t / 0.05) * (1 + 0.6 * np.exp(-((t - 0.012) / 0.004) ** 2))
    return x * e * 0.35


def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR; ramp = (t / dur) ** 2
    nz = np.diff(rng.standard_normal(n + 1)) * 0.12 * ramp
    f = 220 + 660 * (t / dur) ** 2; sw = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.05 * ramp
    return nz + sw


def arrange(M):
    """an arranged bed for a beat map (beatmap.plan): one bar loop per chord, section by section. Returns int16 stereo PCM
    starting at bar 1 (music_bed.py delays it by the map's offset)"""
    import beatmap
    M = beatmap.plan(M); bpm = M['bpm']; beat = 60.0 / bpm; bpb = M['beats_per_bar']; bar = bpb * beat
    mood = M.get('mood', 'pulse-drive'); prog = CHORDS[{'pulse-drive': 'cool', 'bright-pluck': 'lift', 'calm-pad': 'maj', 'playful-keys': 'lift', 'minimal-piano': 'maj'}.get(mood, 'cool')]
    secs = M['sections']; nbars = int(round(sum(s['bars'] for s in secs))); L = nbars * bar
    buf = np.zeros(int((L + 4) * SR)); g = 0
    for si, sc in enumerate(secs):
        k = sc['kind']; nb = int(round(sc['bars'])); nxt = secs[si + 1]['kind'] if si + 1 < len(secs) else None
        for j in range(nb):
            t0 = g * bar; ch = prog[g % 4]; last = j == nb - 1
            if k in ('intro', 'build'):
                for m in ch: place(buf, tone(N(m), bar + 0.4, 'pad', a=0.5, r=0.6, sus=True), t0, 0.04)
                place(buf, tone(N(ch[0] - 12), bar, 'bass', a=0.02, r=0.3, sus=True), t0, 0.06)
                if j >= 1 or k == 'build':
                    for q in range(bpb * 2): place(buf, hat(), t0 + q * beat / 2 + beat / 4, 0.18)
                for q, p in enumerate([3, 2, 1, 2]):
                    if q % 2 == 0: place(buf, tone(N(ch[p] + 12), 0.4, 'pluck', a=0.003, r=0.15), t0 + q * beat + beat / 2, 0.06)
                if k == 'build':
                    for q in range(bpb * 2): place(buf, kick() * 0.7, t0 + q * beat / 2, 0.16 * (0.6 + 0.4 * j / max(1, nb - 1)))
                    if last:
                        for q in range(8): place(buf, clap(0.1), t0 + bar / 2 + q * beat / 4, 0.10 + 0.03 * q)
                if last and nxt in ('drop',) or k == 'build': place(buf, riser(bar if last else bar), t0, 0.9 if last else 0.4)
            elif k == 'drop':
                if j == 0:
                    place(buf, kick(0.6), t0, 0.55); place(buf, crash(), t0, 1.0)
                    place(buf, tone(N(ch[0] - 24), 1.2, 'bass', a=0.005, r=0.5), t0, 0.22)
                for m in ch: place(buf, tone(N(m), bar + 0.4, 'pad', a=0.3, r=0.5, sus=True), t0, 0.05)
                for q in range(bpb): place(buf, kick(), t0 + q * beat, 0.40)
                for q in range(bpb * 2): place(buf, tone(N(ch[0] - 12), beat / 2 * 0.9, 'bass', a=0.004, r=0.08), t0 + q * beat / 2, 0.17)
                for q in range(bpb * 2): place(buf, hat(), t0 + q * beat / 2 + beat / 4, 0.5)
                for q in range(bpb * 4):
                    if q % 4 == 2: continue
                    place(buf, hat(0.03), t0 + q * beat / 4, 0.12)
                for q in (1, 3): place(buf, clap(), t0 + q * beat, 0.24)
                pat = [0, 2, 1, 3, 2, 1, 3, 2]
                for q, p in enumerate(pat): place(buf, tone(N(ch[p] + 12), 0.4, 'pluck', a=0.003, r=0.14), t0 + q * beat / 2, 0.09)
                if last and nxt in ('outro', 'drop', 'breakdown'):
                    for q in range(4): place(buf, clap(0.1), t0 + bar - beat + q * beat / 4, 0.10 + 0.04 * q)
            elif k == 'breakdown':
                for m in ch: place(buf, tone(N(m), bar + 0.6, 'pad', a=0.7, r=0.8, sus=True), t0, 0.03)
                place(buf, tone(N(ch[0] - 12), bar, 'bass', a=0.05, r=0.4, sus=True), t0, 0.04)
                for q, m in enumerate([ch[1] + 12, ch[3] + 12, ch[2] + 12, ch[3] + 12][:bpb]):
                    if q % 2 == 0: place(buf, tone(N(m), 2.2, 'piano', a=0.004), t0 + q * beat, 0.08)
                if last and nxt in ('drop', 'outro'): place(buf, riser(bar), t0, 0.7)
            else:   # outro: a final hit, then the chord rings out
                if j == 0:
                    place(buf, kick(0.6), t0, 0.55); place(buf, crash(2.4), t0, 1.0)
                    for m in ch: place(buf, tone(N(m + 12), 1.2, 'pluck', a=0.003, r=0.6), t0, 0.08)
                    ring = nb * bar + 1.5
                    for m in ch: place(buf, tone(N(m), ring, 'pad', a=0.05, r=nb * bar * 0.6), t0, 0.07)
                    place(buf, tone(N(ch[0] - 12), ring, 'bass', a=0.01, r=nb * bar * 0.4), t0, 0.08)
            g += 1
    x = buf[:int((L + 1.5) * SR)]
    x /= np.max(np.abs(x)) + 1e-9
    d = int(0.011 * SR); st = np.stack([x, np.concatenate([np.zeros(d), x[:-d]]) * 0.92 + x * 0.08], 1)
    return (st * 0.7 * 32767).astype(np.int16), M


def write_arranged(M, out):
    pcm, M = arrange(M); tmp = tempfile.mktemp(suffix='.wav')
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    # one static gain to ~-18 LUFS (measured), never dynamic loudnorm: it would flatten the arc (intro, drop, breakdown) the
    # sections exist for; a true-peak limiter only catches the impacts
    fx = 'lowpass=f=11000,aecho=0.8:0.5:60|130:0.14|0.08'
    o = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-i', tmp, '-af', fx + ',loudnorm=print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    import json as _j; I = float(_j.loads(o[o.rindex('{'):o.rindex('}') + 1])['input_i'])
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', tmp, '-af',
                    fx + f',volume={-18 - I:.2f}dB,alimiter=limit=0.79:attack=2:release=60:level=disabled',
                    '-ar', '44100', '-c:a', 'aac', '-b:a', '192k', out], check=True)
    os.remove(tmp)
    print(f"{out}: {M['bpm']} BPM, " + ', '.join(f"{s['name']} {s['start']:.1f}-{s['end']:.1f}s" for s in M['sections']))
    return out


def main():
    if '--arrange' in sys.argv or '--sections' in sys.argv:
        import argparse, json
        ap = argparse.ArgumentParser(); ap.add_argument('--arrange'); ap.add_argument('--out'); ap.add_argument('--bpm', type=float, default=120)
        ap.add_argument('--sections'); ap.add_argument('--mood', default=None); a = ap.parse_args()
        if not a.mood:   # the active brand kit's mood when one resolves, else the arranged default
            try:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import brand
                a.mood = brand.load(brand.resolve()).get('audio', {}).get('music_mood') if brand.resolve() else None
            except Exception: a.mood = None
            a.mood = a.mood or 'pulse-drive'
        if a.arrange:
            M = json.load(open(a.arrange)); d = os.path.dirname(os.path.abspath(a.arrange))
            out = a.out or os.path.join(d, M.get('bed') or 'music/arranged.m4a')
            write_arranged(M, out)
            if not M.get('bed') and not a.out: M['bed'] = os.path.relpath(out, d); json.dump(M, open(a.arrange, 'w'), indent=1)
        else:
            secs = [{'name': x.split(':')[0], 'bars': float(x.split(':')[1])} for x in a.sections.split(',')]
            write_arranged({'bpm': a.bpm, 'mood': a.mood, 'sections': secs}, a.out or 'arranged.m4a')
        return
    for mood in (sys.argv[1:] or MOODS): make_bed(mood)


def bed_path(mood):
    """Path of the <mood> bed, synthesising it into the cache on first use (a few seconds)."""
    out = os.path.join(OUT, f'{mood}.m4a')
    if not os.path.exists(out): make_bed(mood)
    return out


def make_bed(mood):
    os.makedirs(OUT, exist_ok=True)
    pcm, bpm, L = bed(mood); tmp = tempfile.mktemp(suffix='.wav')
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    out = os.path.join(OUT, f'{mood}.m4a')
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', tmp, '-af',
                    'lowpass=f=9000,aecho=0.8:0.6:60|130:0.18|0.10,loudnorm=I=-20:TP=-3:LRA=11:linear=true',
                    '-ar', '44100', '-c:a', 'aac', '-b:a', '160k', out], check=True)
    os.remove(tmp); print(f'{out}: {bpm} BPM, {L:.1f} s loop')


if __name__ == '__main__':
    main()
