#!/usr/bin/env python3
"""Beat map for music-timed builds (voice-free reels, or a voiced video whose music sections land on its beats).

<dir>/music.json:
  {"bpm": 120, "offset": 0.0, "beats_per_bar": 4, "mood": "pulse-drive",
   "sections": [{"name": "intro", "bars": 2}, {"name": "drop", "bars": 6, "at": "b2"}, {"name": "breakdown", "bars": 2},
                {"name": "outro", "bars": 3}],
   "bed": "music/arranged.m4a"}
Section kinds (make_music.py --arrange): intro, build, drop, breakdown, outro (names may carry a suffix: drop2, outro-hit).
"at" (optional, voiced videos) anchors a section's start to a timeline ref (a beat id, a line ref, seconds); `align`
picks the tempo within +-5% and the bars between anchors so every anchored section lands on its ref.

Refs (engine.js musicRef is the JS twin): "bar:5" start of bar 5 (1-based, fractions allowed), "beat:9" beat 9 (1-based),
"sec:drop" start of a section, "sec:drop$" its end.

usage: beatmap.py show <dir>              print bars, sections and their times
       beatmap.py align <dir>             fit the sections with "at" anchors to timeline.json (writes music.json)
Python: load(dir), plan(M), resolve(ref, M), voice_free(beats_json, M), align(M, tl)"""
import json, math, os, re, sys

KINDS = ('intro', 'build', 'drop', 'breakdown', 'outro')


def kind(name):
    n = re.sub(r'[^a-z]', '', name.lower())
    for k in KINDS:
        if n.startswith(k): return k
    return {'hit': 'outro', 'end': 'outro', 'verse': 'intro', 'dip': 'breakdown', 'riser': 'build', 'chorus': 'drop'}.get(n, 'drop')


def load(d):
    p = os.path.join(d, 'music.json')
    return plan(json.load(open(p))) if os.path.exists(p) else None


def plan(M):
    """fill bar length, each section's start / end (seconds) and first bar; the bed starts at bar 1 = M offset"""
    M = dict(M); M.setdefault('beats_per_bar', 4); M.setdefault('offset', 0.0)
    bar = 60.0 / M['bpm'] * M['beats_per_bar']; M['bar'] = round(bar, 6); t = M['offset']; b = 1.0; out = []
    for s in M.get('sections', []):
        s = dict(s); s['kind'] = kind(s['name']); s['start'] = round(t, 4); s['bar1'] = b
        t += s['bars'] * bar; b += s['bars']; s['end'] = round(t, 4); out.append(s)
    M['sections'] = out; M['end'] = round(t, 4); M['bars_total'] = b - 1
    return M


def resolve(r, M):
    k, _, v = str(r).partition(':')
    if not M: raise ValueError(f'{r}: no beat map (music.json)')
    spb = 60.0 / M['bpm']
    if k == 'bar': return M['offset'] + (float(v) - 1) * M['beats_per_bar'] * spb
    if k == 'beat': return M['offset'] + (float(v) - 1) * spb
    if k == 'sec':
        end = v.endswith('$'); s = next((x for x in M['sections'] if x['name'] == v.rstrip('$')), None)
        if not s: raise ValueError(f'{r}: no section {v} (have {", ".join(x["name"] for x in M["sections"])})')
        return s['end'] if end else s['start']
    raise ValueError(f'{r}: not a music ref')


def is_music_ref(r): return bool(re.match(r'^(bar|beat|sec):', str(r)))


def voice_free(b, M):
    """timeline.json for a build with no narration: each beat lasts its "bars" (beat map) or "dur" (seconds), starting at the
    map's offset. No lines, no clips; the engine resolves a card's "<beat>_0" ref to the beat's start."""
    t = M['offset'] if M else 0.0; beats = []; bar = M['bar'] if M else None
    for x in b['beats']:
        if 'bars' in x:
            if not M: raise SystemExit(f"beat {x['id']}: 'bars' needs a beat map (music.json)")
            L = float(x['bars']) * bar
        elif 'dur' in x: L = float(x['dur'])
        else: raise SystemExit(f"beat {x['id']}: a voice-free beat needs 'bars' (or 'dur' in seconds)")
        beats.append({'id': x['id'], 'start': round(t, 3), 'end': round(t + L, 3)}); t += L
    tl = {'beats': beats, 'lines': [], 'clips': [], 'voice': False, 'total': round(t + float(b.get('tail', 0)), 3)}
    if M:
        tl['music'] = M
        if abs(M['end'] - t) > 0.05: print(f"beatmap: the beats end at {t:.2f}s but the music sections end at {M['end']:.2f}s: give them the same bars")
    return tl


def _tl_ref(r, tl):
    r = str(r)
    if re.fullmatch(r'-?\d+(\.\d+)?', r): return float(r)
    B = {b['id']: b for b in tl['beats']}; L = {l['id']: l for l in tl['lines']}
    lid, _, w = r.partition('@')
    if lid in B and not w: return B[lid]['start']
    l = L[lid]
    if not w: return l['start']
    nn = lambda q: re.sub(r'[^a-z0-9$.%]', '', q.lower())
    return next(x['s'] for x in l['words'] if nn(x['w']).startswith(nn(w)))


def align(M, tl):
    """sections with "at" land on their refs: try tempos within +-5% (0.05 BPM steps); between two anchors the bars are
    round(gap / bar), shared by the sections there in proportion to what they asked for; the offset puts the first anchor
    exactly. Returns the new map with "residuals" (s) per anchor."""
    secs = M['sections']; anchors = [(i, _tl_ref(s['at'], tl)) for i, s in enumerate(secs) if s.get('at')]
    if not anchors: return M
    best = None; bpb = M.get('beats_per_bar', 4)
    for k in range(-100, 101):
        bpm = round(M['bpm'] * (1 + k * 0.0005), 2); bar = 60.0 / bpm * bpb; bars = [s['bars'] for s in secs]
        for (i, ta), (j, tb) in zip(anchors, anchors[1:]):
            n = max(j - i, round((tb - ta) / bar)); want = sum(bars[i:j]) or 1
            share = [max(1, round(n * bars[q] / want)) for q in range(i, j)]; share[-1] += n - sum(share)
            if share[-1] < 1: share = [1] * (j - i); share[-1] = n - (j - i - 1)
            bars[i:j] = share
        i0, t0 = anchors[0]; off = t0 - sum(bars[:i0]) * bar
        while off < -1e-6 and i0 and any(b_ > 1 for b_ in bars[:i0]):
            q = max(range(i0), key=lambda z: bars[z]); bars[q] -= 1; off = t0 - sum(bars[:i0]) * bar
        if off < -1e-6: continue
        tail = tl.get('total', 0) - (off + sum(bars[:-1]) * bar)
        if tail > 0: bars[-1] = max(bars[-1], math.ceil(tail / bar))
        res = [abs(off + sum(bars[:i]) * bar - t) for i, t in anchors]
        sc = (round(max(res), 3), abs(bpm - M['bpm']))
        if not best or sc < best[0]: best = (sc, bpm, off, bars, res)
    if not best: raise SystemExit('beatmap align: no tempo within +-5% fits the anchors (an anchor before the first sections can start?)')
    _, bpm, off, bars, res = best
    N = dict(M, bpm=bpm, offset=round(off, 4), sections=[dict(s, bars=b_) for s, b_ in zip(secs, bars)], aligned=True,
             residuals={secs[i]['name']: round(r_, 3) for (i, _), r_ in zip(anchors, res)})
    return plan(N)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('show', 'align'): sys.exit(__doc__)
    d = sys.argv[2]; p = os.path.join(d, 'music.json'); M = load(d)
    if not M: sys.exit(f'{p}: none')
    if sys.argv[1] == 'align':
        tl = json.load(open(os.path.join(d, 'timeline.json'))); M = align(M, tl)
        raw = json.load(open(p)); raw.update({k: M[k] for k in ('bpm', 'offset')}); raw['sections'] = [{k: v for k, v in s.items() if k in ('name', 'bars', 'at')} for s in M['sections']]
        raw['aligned'] = True; raw['residuals'] = M.get('residuals', {}); json.dump(raw, open(p, 'w'), indent=1)
    print(f"{M['bpm']} BPM, bar {M['bar']:.3f}s, offset {M['offset']:.2f}s, {M['bars_total']:g} bars, ends {M['end']:.2f}s" + (f"  residuals {M.get('residuals')}" if M.get('residuals') else ''))
    for s in M['sections']: print(f"  {s['name']:<12} {s['kind']:<9} bars {s['bar1']:g}-{s['bar1'] + s['bars'] - 1:g}  {s['start']:6.2f}-{s['end']:6.2f}s" + (f"  at {s['at']}" if s.get('at') else ''))


if __name__ == '__main__':
    main()
