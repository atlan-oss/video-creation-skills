"""Automatic camera for live demos: zoom keyframes planned from the choreography's shot log.

Adapted from explainroo's director (engine/director.js, MIT): frame the subject so it fills ~72% of the view, never cut a
subject card in half, hold at least 2.2 s between moves, push in only when the new shot is >= 1.3x closer, 6 s have passed
since the last zoom change (resets included) and the shot will hold >= 4 s; bare controls never push, start moving 0.3 s before the subject appears, ease with smootherstep, and drift in
~3% while a shot holds. Live UI differences: the subject is the card around the cursor's target (not a drawn element);
a click near the top (tabs, menus) resets to the full page because the page changes under the camera; and zoom is
capped so the capture is never upscaled (assemble_live passes max_zoom = capture px / inset px).

plan(shots, VW, VH, total, max_zoom, frame_scale) -> [[t, cx, cy, z], ...] in viewport CSS px, for assemble_live.

Calm and legible (reviewers found frequent zoom in / zoom out painful to watch):
  - at most MOVES_PER_MIN (4) camera moves per minute and no push that is pulled back within FLIP (10 s): the plan is
    re-run with the shortest-held push dropped until both hold (critic caps: > 4/min or an in-out within 10 s -> Camera 3);
  - a push is wanted when the target's text (shot "fs", CSS px) would read under LEG_PX (28 px = 2.6% of 1080) at the
    frame scale (framed page px per CSS px), or when the framing holds >= 10 s; the capture viewport (record_headless
    --w 1280, natural scale) needs a few, each <= MAX_PUSH (1.35x: deeper reads as zoomed in);
  - a held framing HOLDS (DRIFT_HOLD 0: even a slow drift made the text jitter): a slow drift resamples
    every line of page text on every frame, so the text swims (review G11 text stability: one demo had its page
    title changing on 29 of 29 frames per second under a 1.5% drift). The cursor, clicks and the page itself carry the
    motion. Set camera.DRIFT_HOLD (live.json "hold_drift") > 0 only for footage without text.
"""
FILL = 0.88          # share of the view the subject fills (explainroo uses 0.72 for drawn elements; live UI cards are wide)
BEAT_GAP = 0.8       # shots this close are one beat, one framing
LEAD = 0.6           # start moving this long before the beat's CUE (its word, see _cue), so the move is under way when the
                    # word lands; the first subject of a line leads the line's first word (pushes keyed to the
                    # cursor's arrival started 0.4-0.9 s after their word)
SNAP = 1.5           # a subject cued within this many seconds of its line's start, first in that line, anchors to the line
NAV_CLEAR = 1.2      # a move may start this long after a nav click (soft transitions settle ~0.9 s after it); the framing
                    # itself still comes from a shot >= SETTLE after the click
MOVE = 1.0           # seconds per move
MIN_HOLD = 2.2       # shortest time between the starts of two moves
PUSH = 1.2          # push in only when the new shot is >= 1.2x closer
MAX_PUSH = 1.45     # the baseline demos' deepest push (liked web demos: 1.455x, 1 s moves, holds 7-30 s)
ZOOM_GAP = 10.0     # seconds between any two zoom changes, resets included (3.5 s, and resets that didn't count, gave
                    # an early demo an in-out-in every few seconds; explainroo waits 5 s)
MIN_DWELL = 5.0     # push in only when the framing stays valid this long (no subject outside it, no page change)
PUSH_EVERY = 20.0   # at most one push-in per 20 s: pushes are for the moments that hold, not every section
SETTLE = 2.5        # no push for this long after a page change: the shot 0.7 s after a tab click sees a half-rendered
                    # page, and framing from it cut the finished graph's labels a beat later (in, then straight out)
BARE = 0.25         # a subject smaller than this share of the view in both axes, with no card around it, is a bare
                    # control (tab, button, heading): it may pan the camera but never push it in (an early cut pushed
                    # 1.46x onto a 69x28 heading and a JSON key)
DRIFT = 0.0          # (old per-move drift, unused: see DRIFT_HOLD)
DRIFT_HOLD = 0.0     # held framings hold still (text jitter rule); > 0 creeps in that much across a hold of >= 4 s (footage without text only)
MOVES_PER_MIN = 4.0
FLIP = 10.0          # a push pulled back (or a pull pushed again) within this many seconds reads as nervous
LEG_PX = 0.0         # legibility never forces a push (never enlarge the screen to read it); > 0 re-enables
MARGIN = 0.06        # keep the subject this share of the view away from the edges
TOP_RESET = 220      # a click above this y (tabs, header menus) changes the page: go back to the full view


def _union(boxes):
    x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes); y1 = max(b[1] + b[3] for b in boxes)
    return [x0, y0, x1 - x0, y1 - y0]


def _clamp(cx, cy, z, VW, VH):
    hw, hh = VW / z / 2, VH / z / 2
    return min(max(cx, hw), VW - hw), min(max(cy, hh), VH - hh)


def _fits(box, shot, VW, VH):
    cx, cy, z = shot; hw, hh = VW / z / 2, VH / z / 2; m = MARGIN * VH / z
    return box[0] >= cx - hw + m and box[0] + box[2] <= cx + hw - m and box[1] >= cy - hh + m and box[1] + box[3] <= cy + hh - m


def _frame(box, VW, VH, max_zoom, others=()):
    z = min(VW * FILL / max(1, box[2]), VH * FILL / max(1, box[3]))
    z = max(1.0, min(max_zoom, z))
    cx, cy = _clamp(box[0] + box[2] / 2, box[1] + box[3] / 2, z, VW, VH)
    while z > 1.0:                                   # never cut the subject or a landmark: slide, else back off the zoom
        shot = _place(box, z, others, VW, VH) if others else ((cx, cy, z) if _fits(box, (cx, cy, z), VW, VH) else None)
        if shot: return shot
        z = max(1.0, z / 1.06); cx, cy = _clamp(box[0] + box[2] / 2, box[1] + box[3] / 2, z, VW, VH)
    return (VW / 2, VH / 2, 1.0)


def _cut(e, shot, VW, VH, m=4):
    """True when landmark e straddles the frame edge (partly in, partly out)."""
    cx, cy, z = shot; x0, x1 = cx - VW / z / 2, cx + VW / z / 2; y0, y1 = cy - VH / z / 2, cy + VH / z / 2
    ex0, ey0, ex1, ey1 = e[0], e[1], e[0] + e[2], e[1] + e[3]
    outside = ex1 <= x0 + m or ex0 >= x1 - m or ey1 <= y0 + m or ey0 >= y1 - m
    inside = ex0 >= x0 + m and ex1 <= x1 - m and ey0 >= y0 + m and ey1 <= y1 - m
    return not outside and not inside


def _place(box, z, others, VW, VH):
    """explainroo's compose(), axis by axis: the centre nearest the subject where the subject fits whole and no landmark
    is cut. Candidate centres put each landmark's edges just inside or just outside the frame edge. None if impossible."""
    hw, hh = VW / z / 2, VH / z / 2; scx, scy = box[0] + box[2] / 2, box[1] + box[3] / 2; m = 6
    def axis(lo, hi, size, s, half):
        c = [s] + [v for e in others for v in (e[lo] - m + half, e[lo] + e[size] + m - half, e[lo] + e[size] + half + 1, e[lo] - half - 1)]
        return sorted({min(max(v, half), (VW if lo == 0 else VH) - half) for v in c}, key=lambda v: abs(v - s))
    for cx in axis(0, 0, 2, scx, hw)[:24]:
        for cy in axis(1, 1, 3, scy, hh)[:24]:
            shot = (cx, cy, z)
            if _fits(box, shot, VW, VH) and not any(_cut(e, shot, VW, VH) for e in others): return shot
    return None


def _cue(s):
    """the narration time a shot was cued (its word): choreo_lib logs it as tc since the final pass; older takes are estimated
    from the shot's own time (move: logged ~0.27 s after the call; click: after the travel and the pre-click dwell too)"""
    if s.get('tc') is not None: return float(s['tc'])
    if s['kind'] == 'click': return s['t'] - float(s.get('travel') or 0.6) - float(s.get('dwell') or 0.3) - 0.27
    if s['kind'] == 'move': return s['t'] - 0.27
    return s['t']


def plan(shots, VW, VH, total, max_zoom=1.44, frame_scale=None, lines=None):
    """the calm plan: _plan, re-run without the shortest-held push until moves/min and in-out flips are within the caps.
    lines: [(start, end)] of the spoken lines on the same clock (timeline.json); moves then lead the line that names them"""
    banned = set()
    for _ in range(40):
        keys, pushed = _plan(shots, VW, VH, total, max_zoom, frame_scale, banned, lines or [])
        mv = moves(keys); ff = flip_flops(mv, FLIP); rate = len(mv) / max(1e-6, total / 60)
        if (rate <= MOVES_PER_MIN and not ff) or not pushed: return _drift(keys, shots, VW, VH)
        banned.add(min(pushed, key=lambda b: pushed[b]))      # drop the push that held the shortest
    return _drift(keys, shots, VW, VH)


def _drift(keys, shots, VW, VH):
    """every hold of >= 4 s breathes: it creeps in by up to DRIFT_HOLD and the next leg eases back out, so the framing never
    sits still (critic: a page held > 3 s with no motion is Camera 3) and never trends anywhere. A hold that spans page
    changes (nav clicks) is split there, one leg per page. A leg in only goes as far as it can without cutting a landmark
    logged during that leg, anchored to the centre, an edge or a corner of the view (a full page usually has header text and
    sidebar icons at its edges); each leg stays under DRIFT_RATE z/s, so it is never counted as a camera move.
    DRIFT_HOLD 0 (the default): the keys come back unchanged, every hold holds."""
    if DRIFT_HOLD <= 0: return [list(k) for k in keys]
    navs = [s['t'] for s in shots if s['kind'] == 'click' and s.get('nav')]
    ks = [list(keys[0])]
    for a, b in zip(keys, keys[1:]):
        same = abs(a[3] - b[3]) < 1e-3 and abs(a[1] - b[1]) < 1 and abs(a[2] - b[2]) < 1
        if same and b[0] - a[0] >= 8.0:
            for t in navs:
                if a[0] + 3.0 < t < b[0] - 3.0 and t - ks[-1][0] >= 3.0: ks.append([t, *a[1:4]])
        ks.append(list(b))
    out = [list(ks[0])]; base = None
    for a, b in zip(ks, ks[1:]):
        same = abs(a[3] - b[3]) < 1e-3 and abs(a[1] - b[1]) < 1 and abs(a[2] - b[2]) < 1
        if not same: out.append(list(b)); base = None; continue
        if base is None: base = (a[1], a[2], a[3])
        if b[0] - a[0] < 4.0: out.append([b[0], *out[-1][1:4]]); continue
        if abs(out[-1][3] - base[2]) > 1e-3:                 # the previous leg crept in: ease back out to the base framing
            out.append([b[0], *base]); continue
        lm = [e for s in shots if a[0] - 0.5 <= s['t'] <= b[0] for e in s.get('others', [])]
        z0 = base[2]; x0_, y0_, x1_, y1_ = view_rect(base, VW, VH); best = None
        for f in (1.0, 0.6, 0.4):
            zt = round(z0 * (1 + DRIFT_HOLD * f * min(1.0, (b[0] - a[0]) / 8.0)), 4); w, h = VW / zt, VH / zt
            for ax, ay in ((0.5, 0.5), (0.5, 0), (0, 0), (1, 0), (0, 0.5), (1, 0.5), (0.5, 1), (0, 1), (1, 1)):
                shot = (x0_ + (x1_ - x0_ - w) * ax + w / 2, y0_ + (y1_ - y0_ - h) * ay + h / 2, zt)
                if not any(_cut(e, shot, VW, VH, m=1) and not _cut(e, base, VW, VH, m=1) for e in lm): best = shot; break   # m=1: touching the edge is not cut
            if best: break
        out.append([b[0], round(best[0], 1), round(best[1], 1), best[2]] if best else [b[0], *base])
    return out


def _plan(shots, VW, VH, total, max_zoom, frame_scale, banned, lines=()):
    full = (VW / 2, VH / 2, 1.0); pushed = {}
    # 1. beats: subjects are the card around each target (the target itself when the card is most of the page)
    beats = []
    # drop shots whose element vanished (navigation removes it: [0,0,0,0]) or sits off-screen
    shots = [s for s in shots if s['target'][2] > 0 and s['target'][3] > 0 and s['target'][1] + s['target'][3] > 0 and s['target'][1] < VH]
    for s in sorted(shots, key=lambda s: s['t']):
        card, tgt = s['card'], s['target']
        subj = tgt if card[2] * card[3] > 0.6 * VW * VH else card
        bare = subj[2] < BARE * VW and subj[3] < BARE * VH
        # reset to the full page when a click swaps the page under the camera (tab, menu item, link: logged as nav)
        reset = (s['kind'] == 'click' and s.get('nav')) or (s['kind'] in ('click', 'after') and tgt[1] < TOP_RESET)
        if beats and s['t'] - beats[-1]['t1'] <= BEAT_GAP and not reset and not beats[-1]['reset']:
            beats[-1]['boxes'].append(subj); beats[-1]['tboxes'].append(tgt); beats[-1]['t1'] = s['t']; beats[-1]['others'] = s.get('others', []); beats[-1]['bare'] &= bare
            beats[-1]['fs'].append(s.get('fs'))
        else:
            beats.append({'i': len(beats), 't0': s['t'], 't1': s['t'], 'cue': _cue(s), 'boxes': [subj], 'tboxes': [tgt], 'reset': reset, 'bare': bare, 'others': s.get('others', []), 'fs': [s.get('fs')]})
    # anchor: the cue, or the start of its line when this is the first subject cued early in that line (the move then
    # leads the line's first word: "Upstream, it's built from good ratings" pushes as "Upstream" is said)
    for i, b in enumerate(beats):
        b['anchor'] = min(b['cue'], b['t0'])
        ln = next((l for l in lines if l[0] - 0.05 <= b['anchor'] <= l[1]), None)
        if ln and b['anchor'] - ln[0] <= SNAP and not any(ln[0] - 0.05 <= p['anchor'] < b['anchor'] for p in beats[:i]): b['anchor'] = ln[0]
    for i, b in enumerate(beats):
        b['dwell'] = (beats[i + 1]['t0'] if i + 1 < len(beats) else total) - b['t0']
        # look ahead: a push that a page change resets within ZOOM_GAP reads as in-and-straight-out
        b['to_reset'] = next((n['t0'] for n in beats[i + 1:] if n['reset']), total) - b['t0']
        # frame what the next ZOOM_GAP seconds will need (up to the next page change), so a push already covers the next
        # subject instead of pulling back out for it a few seconds later
        win = [b]
        for n in beats[i + 1:]:
            if n['reset'] or n['t0'] - b['t0'] >= ZOOM_GAP: break
            win.append(n)
        b['wbox'] = _union([x for w in win for x in w['boxes']])
        # how long this framing stays valid: until a later subject falls outside it, or the page changes
        inside = lambda x: x[0] >= b['wbox'][0] - 2 and x[1] >= b['wbox'][1] - 2 and x[0] + x[2] <= b['wbox'][0] + b['wbox'][2] + 2 and x[1] + x[3] <= b['wbox'][1] + b['wbox'][3] + 2
        b['dwell'] = next((n['t0'] for n in beats[i + 1:] if n['reset'] or not all(inside(x) for x in n['tboxes'])), total) - b['t0']
        # a big card around a few small targets (a graph, a long table): frame the targets the cursor actually visits,
        # when together they are more than one bare control and fill under a third of the card
        tw = _union([x for w in win for x in w['tboxes']])
        if tw[2] * tw[3] * 3 < b['wbox'][2] * b['wbox'][3] and (tw[2] >= BARE * VW or tw[3] >= BARE * VH) and len(win) > 1:
            b['wbox'] = tw; b['bare'] = False
    # 2. shots under the rules
    keys = [[0.0, *full]]; cur = full; last_move = -99.0; last_zoom = -99.0; last_push = -99.0; last_reset = -99.0
    for b in beats:
        box = b['wbox']
        oth = [e for e in b['others'] if not (e[0] >= box[0] - 2 and e[1] >= box[1] - 2 and e[0] + e[2] <= box[0] + box[2] + 2 and e[1] + e[3] <= box[1] + box[3] + 2)]
        want = full if b['reset'] else _frame(box, VW, VH, max_zoom, oth)
        # legibility: the smallest named text in this beat, in frame px at z = 1; push the TARGETS (not the whole card)
        # to LEG_PX when it reads smaller (capped by max_zoom so the capture is never upscaled)
        fsz = [x for x in b.get('fs', []) if x]
        if LEG_PX and frame_scale and fsz and not b['reset']:
            zl = LEG_PX / (min(fsz) * frame_scale)
            if zl > max(1.02, want[2]): want = _frame(_union(b['tboxes']), VW, VH, min(max_zoom, zl), oth)
        long_hold = b['dwell'] >= 10.0
        needs = (LEG_PX and frame_scale and fsz and LEG_PX / (min(fsz) * frame_scale) > 1.02) or long_hold
        t = max(b['anchor'] - LEAD, last_move + MIN_HOLD, (last_reset + NAV_CLEAR) if not b['reset'] else -99.0)
        can_push = (needs and id(b) not in banned and b['i'] not in banned and not b['bare'] and b['dwell'] >= MIN_DWELL and b['to_reset'] >= ZOOM_GAP
                    and t - last_zoom >= ZOOM_GAP and t - last_push >= PUSH_EVERY
                    and b['t0'] - last_reset >= SETTLE)
        if b['reset']: last_reset = b['t0']
        # already in view: the subject fits, or at least every target the cursor visits in this beat does (a pushed-in shot
        # of a graph's nodes needn't pull out because the graph's whole container doesn't fit)
        in_view = _fits(box, cur, VW, VH) or (cur[2] > 1.0 and _fits(_union(b['tboxes']), cur, VW, VH))
        if not b['reset'] and in_view and not any(_cut(e, cur, VW, VH) for e in oth) and not (want[2] >= cur[2] * PUSH and can_push):
            continue                                  # already in view and not worth a push: no move
        if want[2] > cur[2] * 1.01 and (want[2] < cur[2] * PUSH or not can_push) and not b['reset']:
            want = (*_clamp(box[0] + box[2] / 2, box[1] + box[3] / 2, cur[2], VW, VH), cur[2])   # pan, keep zoom
            if not _fits(box, want, VW, VH) or any(_cut(e, want, VW, VH) for e in oth): want = _frame(box, VW, VH, cur[2], oth)   # or re-compose
        if abs(want[2] - cur[2]) < 0.02 and abs(want[0] - cur[0]) < 8 and abs(want[1] - cur[1]) < 8: continue
        if t + MOVE > total - 0.5: break
        keys.append([t, *cur])                       # hold the previous shot until the move starts
        if keys[-2][0] < t - 0.5 and cur[2] > 1.0:   # drift in a little while it held
            keys[-1][3] = cur[2] * (1 + DRIFT)
        keys.append([t + MOVE, *want])
        if abs(want[2] - cur[2]) > 0.02: last_zoom = t   # every zoom change counts, resets included: no in-out-in
        if want[2] > cur[2] * 1.02: last_push = t; pushed[b['i']] = min(b['dwell'], b['to_reset'])
        cur, last_move = want, t
    keys.append([total, *cur])
    return [[round(k[0], 3), round(k[1], 1), round(k[2], 1), round(k[3], 3)] for k in keys], pushed


# ---- shared camera measurements (assemble_live prints them after planning; review.py gates on them) ----
def view_at(keys, t):
    """(cx, cy, z) of a keyframe list [[t, cx, cy, z], ...] at time t, smootherstep between keys (assemble_live's curve)"""
    if not keys: return None
    if t <= keys[0][0]: return tuple(keys[0][1:4])
    for a, b in zip(keys, keys[1:]):
        if t < b[0]:
            if b[0] - a[0] < 1e-3: return tuple(b[1:4])
            p = min(1.0, max(0.0, (t - a[0]) / (b[0] - a[0]))); e = p * p * p * (p * (p * 6 - 15) + 10)
            return tuple(a[i] + (b[i] - a[i]) * e for i in (1, 2, 3))
    return tuple(keys[-1][1:4])


def view_rect(v, VW, VH):
    """the visible viewport rect [x0, y0, x1, y1] (viewport points) for a view (cx, cy, z), clamped like the render"""
    cx, cy, z = v; w, h = VW / z, VH / z
    x0 = min(max(cx - w / 2, 0), VW - w); y0 = min(max(cy - h / 2, 0), VH - h)
    return [x0, y0, x0 + w, y0 + h]


DRIFT_RATE = 0.012   # z per second: slower than this is a drift (a held screenshot breathing), not a camera move


def moves(keys, tol_z=0.02, tol_xy=6.0):
    """camera MOVES: maximal runs of keyframe segments that change the framing in one direction; a slow monotonic zoom
    (< DRIFT_RATE z/s, no pan) is a drift and not counted. -> [{t0, t1, kind: push|pull|pan, z0, z1}]"""
    out = []
    for a, b in zip(keys, keys[1:]):
        dt = max(1e-3, b[0] - a[0]); dz = b[3] - a[3]; dxy = max(abs(b[1] - a[1]), abs(b[2] - a[2]))
        if abs(dz) < tol_z and dxy < tol_xy: continue
        if abs(dz) / dt < DRIFT_RATE and dxy / dt < 4.0: continue        # drift (an anchored drift pans a few px too)
        kind = 'push' if dz > tol_z else ('pull' if dz < -tol_z else 'pan')
        if out and out[-1]['kind'] == kind and a[0] - out[-1]['t1'] < 0.05: out[-1].update(t1=b[0], z1=b[3]); continue
        out.append({'t0': a[0], 't1': b[0], 'kind': kind, 'z0': a[3], 'z1': b[3]})
    return out


def flip_flops(mv, within=10.0):
    """a push and a pull (either order) within `within` s of each other: the in-out the viewer reads as nervous"""
    res = []
    for p, q in zip(mv, mv[1:]):
        if {p['kind'], q['kind']} == {'push', 'pull'} and q['t0'] - p['t1'] < within: res.append((p['t0'], q['t1']))
    return res
