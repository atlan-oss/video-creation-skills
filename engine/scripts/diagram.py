#!/usr/bin/env python3
"""Diagram look: helpers for building a concept explainer as one SVG diagram per scene (the house look;
references/engine.md "Diagram look"), so every diagram explainer is built exactly the same way. Pair with engine/diagram.css and <html data-look="diagram">.

Usage (in a project's gen_stage.py; the scaffold copies this file to <dir>/engine/):
    import sys; sys.path.insert(0, 'engine'); from diagram import *
    C, c = node(300, 330, 280, 96, 'Customer', 'c', at='b2_1@customer')        # (Box, svg)  enters on "customer"
    O, o = node(900, 330, 300, 96, 'Opportunity', 'c', at='b2_1@opportunity')
    b = c + o + edge(C, O, 'b2_1@has', 'has', 'acc')                             # draws on "has", label pill after
    S.append(scene('b2', 'push', '1 · Ontology', svg(b), eq(('Ontology', 'k', dict(at='b2_0')), ...)))
    write_page(S, title='...', header=('Series', 'Video title'))                 # writes stage.html

Coordinates are SVG user units = px: the canvas is W x H (1728 x 640: the 16:9 safe width between 96 px margins, above the
caption band). Every helper takes the engine's data-* timing: at (entrance ref, "b2_1@word"), d (delay s), fx
(pop|fade|up|left), on (lit-on-word: sets --on 0..1, which diagram.css maps to stroke / fill), od, dim, dd, until.
Lit as named: give each element the ref of the word that names it, so the diagram builds with the voice.

Classes (diagram.css): node  c (concept, tint) · dat (data, green) · ghost (dashed, not yet) · g (grey) · tbl (mono) ·
big · sm · hot (lit stroke on data-on) · stopn (red)      cyl  gr (red store)
edge  acc · ok · stop · ink · ghost (dashed) · hot; route auto|bus|elbow|straight (engine.md "Arrows", lint EDGE)      pill  acc · ok · stop · warn · ink · lbl (edge label, t-acc/t-ok/...)
tag  trip (primary eyebrow) · big · ok · stop      panel (dashed group box, .ptitle)  frame (dashed accent outline)

Design system (engine.md "Diagram look > Design system"; lints DIAGRAM-FILL, NODE-SIZE, ORPHAN-CHIP):
    w, h = fitw(['Claude', 'ChatGPT', 'Slack agent'], 'm')        # one size for the set: widest label + padding
    R = place(Box(0, 0, 460, 124), 'Win rate', 'focus', size='l')    # place(Box, ...) = node() on a Box
    K = fan(R[0], 3, w, h, side='b')                                # children one rank below, siblings close
    b = R[1] + ''.join(place(k, n, 'quiet')[1] for k, n in zip(K, names)) + chip(K[0], '36.1%', 'ok')
    svg(b, fit='center')                                            # centred in the canvas, never scaled up
Sizes s / m / l (SIZE) set height, label size, padding, sibling gap (sib) and rank gap (rank: the clear gap an arrow
crosses, so arrows come out short by construction). row / column / grid / chain / fan / beside / span lay boxes out;
group() draws a zone / panel / frame round boxes and returns its Box (an edge to a group = one arrow, not five);
chip() attaches a small pill to a node's side (10 px off it). Node classes focus (the one main idea) and quiet (support).

Diagram looks (engine.md "Diagram looks" / "Choosing a diagram look"; end of this file): one look per scene, scene(look=):
    annotated  annotate_question, bracket, leader, annotation, bignum_step, annotated_chain, ruled_list
    product    pcard_ask / list / answer / metric / history / agent / result / empty / note / stat (diagram-product.css)
    shapes     tree, disc, tile, slot, doc_page, scale_dots, unit_stack, unit_field, cylinder, ring (diagram-shapes.css)
    boxes      everything above (the default)
    shared     bignum (the big-number treatment), T on the TYPE scale, check_badge, tick, dgroup
"""
import html as _html, math, pathlib, re

W, H = 1728, 640


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


_BB = re.compile(r'<!--bb ([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)-->')


def _bb(x, y, w, h):
    """Extent token for svg(fit=...): stripped from the output, so a page without fit is unchanged."""
    return f'<!--bb {x:.1f},{y:.1f},{w:.1f},{h:.1f}-->'


_KEYS = ('at', 'd', 'fx', 'on', 'od', 'dim', 'dd', 'until')


def A(at=None, d=None, fx=None, on=None, od=None, dim=None, dd=None, until=None, **more):
    """data-* attribute string (more: any other engine attribute, e.g. ud=0.2, dur=0.3, lead=0)."""
    p = []
    for k, v in (('at', at), ('d', d), ('fx', fx), ('on', on), ('od', od), ('dim', dim), ('dd', dd), ('until', until)) + tuple(more.items()):
        if v is not None:
            p.append(f'data-{k}="{v}"')
    return ' '.join(p)


class Box:
    def __init__(s, cx, cy, w, h):
        s.cx, s.cy, s.w, s.h = cx, cy, w, h

    def clip(s, tx, ty):
        """Point on this box's border on the line from its centre toward (tx, ty)."""
        dx, dy = tx - s.cx, ty - s.cy
        if dx == 0 and dy == 0:
            return s.cx, s.cy
        k = min((s.w / 2) / abs(dx) if dx else 1e9, (s.h / 2) / abs(dy) if dy else 1e9)
        return s.cx + dx * k, s.cy + dy * k


def node(cx, cy, w, h, label, cls='', sub=None, fs=None, **a):
    """Rounded box, label centred (Brand Display 600 30 px; .big 38, .sm 24), optional Brand Mono sub-label. -> (Box, svg)"""
    b = Box(cx, cy, w, h)
    ty = cy - (13 if sub else 0)
    st = f' style="font-size:{fs}px"' if fs else ''
    s = f'<g class="node {cls}" {A(fx=a.pop("fx", "pop"), **a)}><rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="18"/>'
    s += f'<text x="{cx}" y="{ty}"{st}>{esc(label)}</text>'
    if sub:
        s += f'<text class="sub" x="{cx}" y="{cy+22}">{esc(sub)}</text>'
    return b, s + '</g>' + _bb(cx - w / 2, cy - h / 2, w, h)


def cyl(cx, cy, w, h, label, cls='', sub=None, **a):
    """Database / store cylinder. -> (Box, svg)"""
    b = Box(cx, cy, w, h)
    rx, ry = w / 2, 18
    top, bot = cy - h / 2 + ry, cy + h / 2 - ry
    s = f'<g class="cyl {cls}" {A(fx=a.pop("fx", "pop"), **a)}>'
    s += f'<path d="M{cx-rx},{top} V{bot} A{rx},{ry} 0 0 0 {cx+rx},{bot} V{top}"/>'
    s += f'<ellipse cx="{cx}" cy="{top}" rx="{rx}" ry="{ry}"/>'
    s += f'<text x="{cx}" y="{cy + 6 - (12 if sub else 0)}">{esc(label)}</text>'
    if sub:
        s += f'<text class="sub" x="{cx}" y="{cy+30}">{esc(sub)}</text>'
    return b, s + '</g>' + _bb(cx - w / 2, cy - h / 2, w, h)


# ---------------------------------------------------------------------------------------------------------------- edges
# The arrow spec (references/engine.md "Diagram look > Arrows"; lint EDGE). Units = px at 1080p (the canvas is 1:1).
EDGE_SW = {'': 3.0, 'ghost': 2.5}   # stroke by class; everything else 3 px (thin, refined: box strokes are 2-2.5)
EDGE_GAP = 12                       # air at BOTH ends: the line starts 12 px off the source, the head tip stops 12 px short
HEAD_K, HEAD_W, HEAD_N = 6.0, 0.9, 0.28   # head length = 6 x stroke (18 px at 3), width 0.9 x length, notch 0.28 x length
PORT_INSET = 26                     # anchors stay this far from a box corner (the 18 px radius + air)
PORT_STEP = 200                     # max spacing between spread anchors on one side (wider = gentler curves; a fan stays one family)
_EDGES = {}                         # eid -> edge record, resolved by svg() / page() (fan-out spreading needs every edge)


def _sw(cls):
    return EDGE_SW['ghost'] if 'ghost' in cls.split() else EDGE_SW['']


def _head_pts(sw):
    """Notched (stealth) head in local coords: origin = where the line ends, +x = direction of travel. The line runs
    0.55 L into the head body so its round cap never shows past the tip."""
    L = HEAD_K * sw; W = HEAD_W * L; a = 0.55 * L
    return L, f'{a:.1f},0 {a-L:.1f},{-W/2:.1f} {a-L+HEAD_N*L:.1f},0 {a-L:.1f},{W/2:.1f}'


def arrowhead(x, y, ang, size=None, sw=3.0):
    """A head whose line ends at (x, y), pointing along ang (radians). Kept for hand-built diagrams."""
    _, pts = _head_pts(sw)
    return f'<polygon class="ah" points="{pts}" transform="translate({x:.1f} {y:.1f}) rotate({math.degrees(ang):.2f})"/>'


def _side(a, bx, by, bw=0, bh=0):
    """Side of box a that faces a box (bx, by, bw, bh): the axis with more clearance wins (aligned boxes face each other)."""
    dx, dy = bx - a.cx, by - a.cy
    hx = abs(dx) - (a.w + bw) / 2
    vy = abs(dy) - (a.h + bh) / 2
    if hx >= vy:
        return 'r' if dx > 0 else 'l'
    return 'b' if dy > 0 else 't'


_NORM = {'r': (1, 0), 'l': (-1, 0), 'b': (0, 1), 't': (0, -1)}


def _range(box, side):
    """Usable span of a side (corners excluded) as (lo, hi) along its axis."""
    if side in 'tb':
        lo, hi = box.cx - box.w / 2, box.cx + box.w / 2
    else:
        lo, hi = box.cy - box.h / 2, box.cy + box.h / 2
    ins = min(PORT_INSET, (hi - lo) / 2 - 1)
    return lo + ins, hi - ins


def _port(box, side, u):
    """Point on `side` at axis coordinate u."""
    if side == 'r': return box.cx + box.w / 2, u
    if side == 'l': return box.cx - box.w / 2, u
    if side == 'b': return u, box.cy + box.h / 2
    return u, box.cy - box.h / 2


def _ends(r):
    """Box/point endpoints -> centre + size for side picking."""
    def c(e):
        return (e.cx, e.cy, e.w, e.h) if isinstance(e, Box) else (e[0], e[1], 0, 0)
    return c(r['a']), c(r['b'])


def _resolve(ids):
    """Assign anchors for the given edges together: every (box, side) spreads its distinct partners along the side, in
    the partners' order (no crossings), a single partner aligned with it when their spans overlap (straight edge)."""
    recs = [_EDGES[i] for i in ids if i in _EDGES]
    ports = {}
    for r in recs:
        (ax, ay, aw, ah), (bx, by, bw, bh) = _ends(r)
        r['sa'] = _side(r['a'], bx, by, bw, bh) if isinstance(r['a'], Box) else None
        r['sb'] = _side(r['b'], ax, ay, aw, ah) if isinstance(r['b'], Box) else None
    # a bus leaves one side of its source toward ALL its branches: the side every branch box lies wholly beyond (most
    # clearance wins), and each branch enters square on the opposite side
    groups = {}
    for r in recs:
        if r['route'] == 'bus' and isinstance(r['a'], Box) and isinstance(r['b'], Box):
            groups.setdefault(id(r['a']), []).append(r)
    for g in groups.values():
        a = g[0]['a']; best = None
        for s in 'brlt':
            cl = []
            for r in g:
                o = r['b']
                cl.append({'b': (o.cy - o.h / 2) - (a.cy + a.h / 2), 't': (a.cy - a.h / 2) - (o.cy + o.h / 2),
                           'r': (o.cx - o.w / 2) - (a.cx + a.w / 2), 'l': (a.cx - a.w / 2) - (o.cx + o.w / 2)}[s])
            if min(cl) > 0 and (best is None or min(cl) > best[1]):
                best = (s, min(cl))
        if best:
            for r in g:
                r['sa'], r['sb'] = best[0], {'t': 'b', 'b': 't', 'l': 'r', 'r': 'l'}[best[0]]
    for r in recs:
        for end, other, s in (('a', 'b', r['sa']), ('b', 'a', r['sb'])):
            if s:
                o = r[other]
                key = (id(r[end]), s)
                pk = id(o) if isinstance(o, Box) else tuple(o)
                ports.setdefault(key, {'box': r[end], 'side': s, 'partners': {}})['partners'].setdefault(pk, (o, []))[1].append((r, end))
    # a fan too wide for its side (>= 3 boxes spread over more than 4x the side) becomes a bus: one trunk that branches
    for p in ports.values():
        parts = list(p['partners'].values())
        if len(parts) >= 3:
            lo, hi = _range(p['box'], p['side'])
            ax = (lambda e: e.cx if isinstance(e, Box) else e[0]) if p['side'] in 'tb' else (lambda e: e.cy if isinstance(e, Box) else e[1])
            cs = [ax(o) for o, _ in parts]
            if max(cs) - min(cs) > 4 * (hi - lo) + 40:
                for _, users in parts:
                    for r, _e in users:
                        if r['route'] == 'auto':
                            r['route'] = 'bus'
    for p in ports.values():
        box, s, parts = p['box'], p['side'], list(p['partners'].values())
        lo, hi = _range(box, s)
        ax = (lambda e: e.cx if isinstance(e, Box) else e[0]) if s in 'tb' else (lambda e: e.cy if isinstance(e, Box) else e[1])
        parts.sort(key=lambda q: ax(q[0]))
        n = len(parts)
        if all(r['route'] == 'bus' for _, us_ in parts for r, _e in us_):   # a bus shares one trunk: the side's middle
            c = box.cx if s in 'tb' else box.cy
            us = [c] * n
        elif n == 1:
            o = parts[0][0]
            c = box.cx if s in 'tb' else box.cy
            opp = {'t': 'b', 'b': 't', 'l': 'r', 'r': 'l'}[s]
            mate = ports.get((id(o), opp)) if isinstance(o, Box) else None
            if mate and len(mate['partners']) == 1:   # one-to-one, spans overlap -> both ends take the overlap's middle (straight)
                olo, ohi = _range(o, opp)
                olo, ohi = max(lo, olo), min(hi, ohi)
                us = [(olo + ohi) / 2 if olo <= ohi else c]
            elif isinstance(o, Box):   # the other end is a fan: land square on this side's middle
                us = [c]
            else:
                us = [min(hi, max(lo, ax(o)))]
        elif all(lo <= ax(o) <= hi for o, _ in parts) and min(ax(parts[i + 1][0]) - ax(parts[i][0]) for i in range(n - 1)) >= 24:
            us = [ax(o) for o, _ in parts]   # every partner faces this side: each edge drops straight (a spanning root)
        else:
            step = min((hi - lo) / (n - 1), PORT_STEP)
            mid = (box.cx if s in 'tb' else box.cy)
            mid = min(max(mid, lo + step * (n - 1) / 2), hi - step * (n - 1) / 2)
            us = [mid + (i - (n - 1) / 2) * step for i in range(n)]
        for (o, users), u in zip(parts, us):
            for r, end in users:
                r['p' + end] = _port(box, s, u)
    for r in recs:
        _geom(r)


def _cubic(p0, p1, p2, p3, t):
    m = 1 - t
    return tuple(m**3 * p0[i] + 3 * m * m * t * p1[i] + 3 * m * t * t * p2[i] + t**3 * p3[i] for i in range(2))


def _geom(r):
    """Path, head transform and label point for one edge record (after its anchors are known)."""
    gap, sw = r['gap'], r['sw']
    L = HEAD_K * sw if r['head'] else 0
    A_, B_ = r['a'], r['b']
    pa = r.get('pa') or (A_ if not isinstance(A_, Box) else (A_.cx, A_.cy))
    pb = r.get('pb') or (B_ if not isinstance(B_, Box) else (B_.cx, B_.cy))
    if r['curve']:   # legacy bow: quadratic through a perpendicular control point, clipped to the boxes
        ax, ay = (A_.cx, A_.cy) if isinstance(A_, Box) else A_
        bx, by = (B_.cx, B_.cy) if isinstance(B_, Box) else B_
        Lr = math.hypot(bx - ax, by - ay) or 1
        cx, cy = (ax + bx) / 2 - (by - ay) / Lr * r['curve'], (ay + by) / 2 + (bx - ax) / Lr * r['curve']
        sx, sy = A_.clip(cx, cy) if isinstance(A_, Box) else (ax, ay)
        ex, ey = B_.clip(cx, cy) if isinstance(B_, Box) else (bx, by)
        a0 = math.atan2(cy - sy, cx - sx); a1 = math.atan2(ey - cy, ex - cx)
        S = (sx + gap * math.cos(a0), sy + gap * math.sin(a0)); T = (ex - gap * math.cos(a1), ey - gap * math.sin(a1))
        E = (T[0] - 0.55 * L * math.cos(a1), T[1] - 0.55 * L * math.sin(a1)) if L else T
        r['d'] = f'M{S[0]:.1f},{S[1]:.1f} Q{cx:.1f},{cy:.1f} {E[0]:.1f},{E[1]:.1f}'
        r['ang'], r['E'], r['S'], r['T'], r['route_used'] = a1, E, S, T, 'bow'
        t = r['lpos']; m = 1 - t
        r['lbl'] = (m * m * S[0] + 2 * m * t * cx + t * t * E[0], m * m * S[1] + 2 * m * t * cy + t * t * E[1])
        return
    ns = _NORM[r['sa']] if r.get('sa') else None
    nt = _NORM[r['sb']] if r.get('sb') else None
    if ns is None or nt is None:   # a free point end: aim along the straight line
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]; D = math.hypot(dx, dy) or 1
        ns = ns or (dx / D, dy / D)
        nt = nt or (-dx / D, -dy / D)
    S = (pa[0] + ns[0] * gap, pa[1] + ns[1] * gap)
    T = (pb[0] + nt[0] * gap, pb[1] + nt[1] * gap)
    u = (-nt[0], -nt[1])                       # direction the head points
    E = (T[0] - u[0] * 0.55 * L, T[1] - u[1] * 0.55 * L) if L else T
    route = r['route']
    straight = abs((E[0] - S[0]) * u[1] - (E[1] - S[1]) * u[0]) < 1.5 and (E[0] - S[0]) * u[0] + (E[1] - S[1]) * u[1] > 0
    if route == 'auto':
        route = 'straight' if straight else 'curve'
    r['route_used'] = route
    if route == 'straight' or (not r.get('sa') and not r.get('sb')):
        if not straight:   # two free points (or a forced straight diagonal): the head follows the line itself
            dx, dy = T[0] - S[0], T[1] - S[1]; D = math.hypot(dx, dy) or 1; u = (dx / D, dy / D)
            E = (T[0] - u[0] * 0.55 * L, T[1] - u[1] * 0.55 * L) if L else T
        r['d'] = f'M{S[0]:.1f},{S[1]:.1f} L{E[0]:.1f},{E[1]:.1f}'
        t = r['lpos']; r['lbl'] = (S[0] + (E[0] - S[0]) * t, S[1] + (E[1] - S[1]) * t)
    elif route in ('elbow', 'bus'):   # orthogonal, rounded corners: out along ns, across at r['mid'] of the way, in along u
        rad = 14
        if ns[0] != 0 and u[0] != 0:      # horizontal - vertical - horizontal
            mx = S[0] + (E[0] - S[0]) * r['mid']; pts = [S, (mx, S[1]), (mx, E[1]), E]
        elif ns[1] != 0 and u[1] != 0:    # vertical - horizontal - vertical
            my = S[1] + (E[1] - S[1]) * r['mid']; pts = [S, (S[0], my), (E[0], my), E]
        else:                              # one corner
            pts = [S, (E[0], S[1]) if ns[0] != 0 else (S[0], E[1]), E]
        d = f'M{S[0]:.1f},{S[1]:.1f}'
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            l0 = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); l1 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            k = min(rad, l0 / 2, l1 / 2)
            if l0 < 0.5 or l1 < 0.5:
                continue
            q0 = (p1[0] - (p1[0] - p0[0]) / l0 * k, p1[1] - (p1[1] - p0[1]) / l0 * k)
            q1 = (p1[0] + (p2[0] - p1[0]) / l1 * k, p1[1] + (p2[1] - p1[1]) / l1 * k)
            d += f' L{q0[0]:.1f},{q0[1]:.1f} Q{p1[0]:.1f},{p1[1]:.1f} {q1[0]:.1f},{q1[1]:.1f}'
        r['d'] = d + f' L{E[0]:.1f},{E[1]:.1f}'
        mi = len(pts) // 2; r['lbl'] = ((pts[mi - 1][0] + pts[mi][0]) / 2, (pts[mi - 1][1] + pts[mi][1]) / 2)
    else:   # 'curve': a gentle S, leaving and entering square to the box sides
        along = abs((E[0] - S[0]) * ns[0] + (E[1] - S[1]) * ns[1])
        k = max(28, 0.5 * along)
        k2 = max(28, 0.5 * abs((E[0] - S[0]) * u[0] + (E[1] - S[1]) * u[1]))
        c1 = (S[0] + ns[0] * k, S[1] + ns[1] * k); c2 = (E[0] - u[0] * k2, E[1] - u[1] * k2)
        r['d'] = f'M{S[0]:.1f},{S[1]:.1f} C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {E[0]:.1f},{E[1]:.1f}'
        r['lbl'] = _cubic(S, c1, c2, E, r['lpos'])
    r['ang'], r['E'], r['S'], r['T'] = math.atan2(u[1], u[0]), E, S, T


def edge(a, b, at, label=None, cls='', d=0, head=True, dash=False, curve=0, lpos=0.5, gap=EDGE_GAP, on=None, route='auto', mid=0.5, **more):
    """Arrow from box/point a to box/point b (references/engine.md "Diagram look > Arrows").
    Anchors sit on the facing sides; edges that share a box side spread along it (a fan never leaves one point); a box
    pair whose spans overlap gets a straight edge, otherwise a gentle S-curve square to both sides (route='elbow' for an
    orthogonal connector, 'bus' for a shared trunk from the side's middle that branches square into each box: a fork to
    far boxes; mid = where the cross-bar sits, 0..1 of the way; 'straight' forces a line). 12 px of air at both ends; a notched head sized to the stroke
    rides the tip of the line as it draws on at `at` (engine.js), so it arrives with the line. ghost = dashed, static.
    curve=: legacy perpendicular bow (px). on=: a ref that thickens it (lit). more: engine attributes (lead=0, ...)."""
    eid = len(_EDGES) + 1
    ghost = 'ghost' in cls.split()
    dash = dash or ghost
    sw = _sw(cls)
    _EDGES[eid] = dict(a=a, b=b, gap=gap, sw=sw, head=head, curve=curve, lpos=lpos, route=route, mid=mid)
    ex = A(**more)
    ex = ' ' + ex if ex else ''
    s = f'<g class="edge {cls}" data-e="@@E{eid}e@@" data-route="@@E{eid}r@@" {A(at=at, d=d or None, fx="fade")}{ex}>'
    if dash:
        s += f'<path d="@@E{eid}d@@" class="dash"/>'
    else:
        s += f'<path d="@@E{eid}d@@" pathLength="1" class="draw" {A(on=at, od=d or None)}{ex}/>'
    if head:
        _, pts = _head_pts(sw)
        s += f'<polygon class="ah" points="{pts}" transform="@@E{eid}h@@"{"" if dash else " data-tip"}/>'
    s += '</g>'
    if on:
        s = s.replace('class="edge', f'data-on="{on}" class="hot edge', 1)
    if label:
        s += f'<g transform="@@E{eid}l@@">' + pill(0, 0, label, 'lbl ' + ' '.join('t-' + c for c in cls.split()), at=at, d=round(d + 0.25, 2), _bb_on=False) + '</g>'
    return s


_TOK = re.compile(r'@@E(\d+)([edhlr])@@')


def resolve_edges(body):
    """Fill every edge token in `body` (svg() and page() call this; call it yourself if you wrap your own <svg>)."""
    ids = sorted({int(m.group(1)) for m in _TOK.finditer(body)})
    if not ids:
        return body
    _resolve(ids)

    def sub(m):
        r = _EDGES[int(m.group(1))]; k = m.group(2)
        if k == 'd': return r['d']
        if k == 'h': return f'translate({r["E"][0]:.1f} {r["E"][1]:.1f}) rotate({math.degrees(r["ang"]):.2f})'
        if k == 'l': return f'translate({r["lbl"][0]:.1f} {r["lbl"][1]:.1f})'
        if k == 'r': return r['route_used']
        return f'{r["S"][0]:.1f},{r["S"][1]:.1f},{r["T"][0]:.1f},{r["T"][1]:.1f}'
    return _TOK.sub(sub, body)


def pill(cx, cy, label, cls='', fs=22, h=40, free=False, _bb_on=True, **a):
    """Brand Mono pill (22 px), width from the label. cls: acc | ok | stop | warn | ink | tint | line | lbl.
    A pill belongs to a node: place it with chip() (lint ORPHAN-CHIP). free=True marks a deliberate free annotation."""
    w = max(60, len(label) * fs * 0.62 + 34 * h / 40)
    cls = (cls + ' free').strip() if free else cls
    return (f'<g class="pill {cls}" {A(fx=a.pop("fx", "pop"), **a)}><rect x="{cx-w/2:.1f}" y="{cy-h//2}" width="{w:.1f}" height="{h}" rx="{h//2}"/>'
            f'<text x="{cx:.1f}" y="{cy}" style="font-size:{fs}px">{esc(label)}</text></g>' + (_bb(cx - w / 2, cy - h / 2, w, h) if _bb_on else ''))


def tag(x, y, label, cls='', anchor='start', **a):
    """Small Brand Mono label (18 px, muted; .trip 20 px primary): SUBJECT / PREDICATE, column heads, axis notes."""
    tw = len(label) * (64 * 0.55 if 'big' in cls.split() else 18 * 0.72)
    x0 = x - (tw / 2 if anchor == 'middle' else tw if anchor == 'end' else 0)
    return f'<text class="tag {cls}" x="{x}" y="{y}" style="text-anchor:{anchor}" {A(fx=a.pop("fx", "fade"), **a)}>{esc(label)}</text>' + _bb(x0, y - 12, tw, 24)


def panel(x, y, w, h, title='', **a):
    """Dashed group box with a Brand Mono title (a server, 'your devices')."""
    t = f'<text class="ptitle" x="{x+30}" y="{y+40}">{esc(title)}</text>' if title else ''
    return f'<g class="panel" {A(fx=a.pop("fx", "fade"), **a)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24"/>{t}</g>' + _bb(x, y, w, h)


def frame(x, y, w, h, **a):
    """Dashed primary outline that groups what the voice just named ('the checkout flow')."""
    return f'<rect class="frame" x="{x}" y="{y}" width="{w}" height="{h}" rx="22" {A(fx=a.pop("fx", "fade"), **a)}/>' + _bb(x, y, w, h)



# ------------------------------------------------------------------------------------------------------ design system
# references/engine.md "Diagram look > Design system". Sizes are a family, spacing comes from the size, so related boxes
# sit close by default and an arrow only ever crosses one rank gap (short by construction). px at 1080p.
SIZE = {   # h: node height (no sub-label) · fs: label px · pad: label to side · sib: gap between siblings · rank: the gap an arrow crosses
    's': dict(h=64, fs=24, pad=28, sib=20, rank=112),
    'm': dict(h=96, fs=30, pad=36, sib=28, rank=136),
    'l': dict(h=124, fs=38, pad=44, sib=36, rank=160),
}
SUB_H = 24          # a sub-label adds this much height
CHIP_GAP = 10       # a chip sits this far off its node's side (lint ORPHAN-CHIP: > 20 px reads as floating)
GROUP_PAD = 28      # air inside a group / zone round its boxes (a title adds 34 on top)


def text_w(label, fs=30, mono=False):
    """Rough rendered width: Brand Display ~0.54 em a glyph, Brand Mono 0.6 em (+ its .06 em sub-label tracking)."""
    return len(label) * fs * (0.66 if mono else 0.54)


def fitw(labels, size='m', subs=(), fs=None, minw=None):
    """One (w, h) for a set of nodes: the widest label (or sub-label) plus padding, rounded up to 20; the size's height
    (+ SUB_H when any carries a sub). Siblings share it (lint NODE-SIZE)."""
    z = SIZE[size]; f = fs or z['fs']
    tw = max([text_w(l, f) for l in labels] + [text_w(x, 18, True) for x in subs if x] + [0])
    w = max(minw or 0, math.ceil((tw + 2 * z['pad']) / 20) * 20)
    return w, z['h'] + (SUB_H if any(subs) else 0)


def row(n, w, h, cx=W / 2, cy=H / 2, gap=None, size='m'):
    """n boxes side by side, centred on (cx, cy), `gap` apart (default: the size's sibling gap)."""
    g = SIZE[size]['sib'] if gap is None else gap
    x0 = cx - (n * w + (n - 1) * g) / 2 + w / 2
    return [Box(x0 + i * (w + g), cy, w, h) for i in range(n)]


def column(n, w, h, cx=W / 2, cy=H / 2, gap=None, size='m'):
    """n boxes stacked, centred on (cx, cy)."""
    g = SIZE[size]['sib'] if gap is None else gap
    y0 = cy - (n * h + (n - 1) * g) / 2 + h / 2
    return [Box(cx, y0 + i * (h + g), w, h) for i in range(n)]


def grid(nr, nc, w, h, cx=W / 2, cy=H / 2, gx=None, gy=None, size='m'):
    """nr x nc boxes -> list of rows."""
    g = SIZE[size]['sib']
    gx = g if gx is None else gx; gy = g if gy is None else gy
    return [row(nc, w, h, cx, y.cy, gx) for y in column(nr, w, h, cx, cy, gy)]


def chain(n, w, h, cx=W / 2, cy=H / 2, gap=None, size='m', axis='x'):
    """A sequence joined by arrows: boxes one rank gap apart (an arrow crosses each gap)."""
    g = SIZE[size]['rank'] if gap is None else gap
    return row(n, w, h, cx, cy, g) if axis == 'x' else column(n, w, h, cx, cy, g)


def beside(box, w, h, side='r', gap=None, size='m', align='c'):
    """One box a rank gap off `box`'s side (r | l | b | t), centred on it (align='c') or sharing its top/left edge ('s')."""
    g = SIZE[size]['rank'] if gap is None else gap
    if side in 'rl':
        cx = box.cx + (1 if side == 'r' else -1) * (box.w / 2 + g + w / 2)
        cy = box.cy if align == 'c' else box.cy - box.h / 2 + h / 2
    else:
        cy = box.cy + (1 if side == 'b' else -1) * (box.h / 2 + g + h / 2)
        cx = box.cx if align == 'c' else box.cx - box.w / 2 + w / 2
    return Box(cx, cy, w, h)


def fan(root, n, w, h, side='b', gap=None, sib=None, size='m'):
    """n children one rank gap off root's side, siblings close and centred on the root: a short fan. A root at least as
    wide as the children's row gets straight drops (edge() aligns them); otherwise route='bus' reads best."""
    c = beside(root, w, h, side, gap, size)
    return (row if side in 'tb' else column)(n, w, h, c.cx, c.cy, sib, size)


def span(boxes, pad=0, top=0):
    """The box enclosing `boxes` (+ pad, + extra top room for a title)."""
    x0 = min(b.cx - b.w / 2 for b in boxes) - pad; x1 = max(b.cx + b.w / 2 for b in boxes) + pad
    y0 = min(b.cy - b.h / 2 for b in boxes) - pad - top; y1 = max(b.cy + b.h / 2 for b in boxes) + pad
    return Box((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)


def place(B, label, cls='', sub=None, size='m', fs=None, **a):
    """node() on a Box from the layout helpers; size sets the label size (s 24 · m 30 · l 38). -> (Box, svg)"""
    return node(B.cx, B.cy, B.w, B.h, label, cls, sub=sub, fs=fs or (SIZE[size]['fs'] if size != 'm' else None), **a)


def group(boxes, title='', style='zone', pad=GROUP_PAD, cls='', talign='l', **a):
    """A container round related boxes -> (Box, svg). Use it when the group is itself a thing the voice names (an arrow
    can then go to the group: one arrow, not one per member); otherwise proximity alone groups them.
    style: zone (soft tint, no outline: the default) · panel (dashed grey, the 'where it lives' box) · frame (dashed
    primary: what the voice just named). cls adds a tone: warn (amber zone + title: an open decision) · ok. A title is a
    Brand Mono label inside the top edge: talign l (default) | c | r (keep it clear of the drops of a bus into the group)."""
    G = span(boxes, pad, 34 if title else 0)
    x, y = G.cx - G.w / 2, G.cy - G.h / 2
    tx, an = {'l': (x + 24, 'start'), 'c': (G.cx, 'middle'), 'r': (x + G.w - 24, 'end')}[talign]
    t = f'<text class="ptitle" x="{tx:.1f}" y="{y+30}" style="text-anchor:{an}">{esc(title)}</text>' if title else ''
    cls = ({'zone': 'panel zone', 'panel': 'panel', 'frame': 'panel framed'}[style] + ' ' + cls).strip()
    return G, (f'<g class="{cls}" {A(fx=a.pop("fx", "fade"), **a)}><rect x="{x:.1f}" y="{y:.1f}" width="{G.w:.1f}" height="{G.h:.1f}" rx="24"/>{t}</g>'
               + _bb(x, y, G.w, G.h))


def chip(B, label, cls='tint', side='b', fs=20, gap=CHIP_GAP, align='c', off=0, **a):
    """A small pill attached to a node's side (b | t | r | l), CHIP_GAP off it: the node's value, rule or evidence.
    align='s' starts it at the node's left edge (b/t) or top (r/l); off shifts it along the side (two chips on one
    side: off=-24 / +24). cls as pill(); 'tint' is the quiet default."""
    w = max(60, len(label) * fs * 0.62 + 30); hh = 36
    if side in 'bt':
        cy = B.cy + (1 if side == 'b' else -1) * (B.h / 2 + gap + hh / 2)
        cx = (B.cx if align == 'c' else B.cx - B.w / 2 + w / 2) + off
    else:
        cx = B.cx + (1 if side == 'r' else -1) * (B.w / 2 + gap + w / 2)
        cy = (B.cy if align == 'c' else B.cy - B.h / 2 + hh / 2) + off
    return pill(cx, cy, label, cls, fs=fs, h=hh, **a)


def table(x, y, title, cols, rows, cw, hi=None, hi_at=None, at=None):
    """A data table in Brand Mono: title above, header row, 48 px rows; row `hi` lights on `hi_at`, the others fade."""
    w = sum(cw)
    s = f'<g class="tbl2" {A(at=at, fx="fade")}><text class="tt" x="{x}" y="{y-22}">{esc(title)}</text>'
    s += f'<rect class="tb" x="{x}" y="{y}" width="{w}" height="{48*(len(rows)+1)}" rx="12"/>'
    cx = x
    for c, wd in zip(cols, cw):
        s += f'<text class="th" x="{cx+18}" y="{y+24}">{esc(c)}</text>'; cx += wd
    for i, r in enumerate(rows):
        ry = y + 48 * (i + 1)
        if i == hi:
            s += f'<rect class="hirow" x="{x+4}" y="{ry+3}" width="{w-8}" height="42" rx="8" {A(on=hi_at)}/>'
        s += f'<line class="tl" x1="{x}" y1="{ry}" x2="{x+w}" y2="{ry}"/>'
        cx = x
        for v, wd in zip(r, cw):
            s += f'<text class="td{" fa" if hi is not None and i != hi else ""}" x="{cx+18}" y="{ry+24}">{esc(v)}</text>'; cx += wd
    return s + '</g>' + _bb(x, y - 40, w, 48 * (len(rows) + 1) + 40)


tbl = table   # an older generator's name for it


def claim(x, y=None, w=None, h=None):
    """Declare the extent of hand-built SVG (a card, a bar) so svg(fit=...) composes it too: claim(x, y, w, h) or claim(Box)."""
    if isinstance(x, Box):
        x, y, w, h = x.cx - x.w / 2, x.cy - x.h / 2, x.w, x.h
    return _bb(x, y, w, h)


def extent(body):
    """Union of the extent tokens in body -> (x, y, w, h) or None."""
    bs = [tuple(map(float, m.groups())) for m in _BB.finditer(body)]
    if not bs:
        return None
    x0 = min(b[0] for b in bs); y0 = min(b[1] for b in bs)
    return x0, y0, max(b[0] + b[2] for b in bs) - x0, max(b[1] + b[3] for b in bs) - y0


def svg(body, h=H, fit=None, area=None, pad=8):
    """One diagram canvas, W x h units. fit= composes the drawing in the canvas (or in area=(x, y, w, h)) from the extent
    of its parts: 'center' (both axes), 'left' (left edge, centred vertically), 'top' (centred across, at the top),
    'topleft'. The drawing moves, and shrinks only if it would not fit; it is never scaled up (the house type scale holds:
    a small drawing wants closer, larger nodes, not bigger type). Lint DIAGRAM-FILL checks the result."""
    body = resolve_edges(body)
    if fit:
        e = extent(body)
        if e:
            ax, ay, aw, ah = area or (0, 0, W, h)
            ax, ay, aw, ah = ax + pad, ay + pad, aw - 2 * pad, ah - 2 * pad
            x, y, w, hh = e
            k = min(1.0, aw / w, ah / hh)
            tx = ax - x * k if fit in ('left', 'topleft') else ax + (aw - w * k) / 2 - x * k
            ty = ay - y * k if fit in ('top', 'topleft') else ay + (ah - hh * k) / 2 - y * k
            sc = f' scale({k:.4f})' if k < 0.999 else ''
            body = f'<g class="fit" transform="translate({tx:.1f} {ty:.1f}){sc}">{body}</g>'
    return f'<svg class="d" viewBox="0 0 {W} {h}" role="img">{_BB.sub("", body)}</svg>'


def scene(beats, tr, kicker, body, top='', look=None):
    """One scene: eyebrow (enters with the first line) + optional formula / chips row (`top`) + the diagram. tr: fade|push,
    alternate them. look: the scene's diagram look, annotated | product | shapes | boxes (or 'shapes+product' for the
    payoff switch), written as data-dlook (references/engine.md "Choosing a diagram look"; lint DLOOK). None = unchanged."""
    dl = f' data-dlook="{look}"' if look else ''
    return (f'<section class="scene" data-beats="{beats}" data-tr="{tr}"{dl}><div class="kb">'
            f'<div class="kicker mono" data-at="{beats.split(",")[0]}_0">{kicker}</div>{top}{body}</div></section>\n')


def eq(*parts):
    """Formula row above the diagram: (html, cls, attrs) parts. cls: k (ink) · c (tint/primary) · g (green) · op · note."""
    return '<div class="eq">' + ''.join(f'<span class="{c}" {A(**a)}>{t}</span>' for t, c, a in parts) + '</div>'


def chips(*parts, gap=18):
    """A chips row: (label, cls, attrs) with cls '', acc, t, ok, w, s or 'arr' for an arrow."""
    out = []
    for t, c, a in parts:
        out.append(f'<span class="arr" {A(**a)}>{esc(t)}</span>' if c == 'arr' else f'<span class="chip {c}" {A(**{"fx": "pop", **a})}>{esc(t)}</span>')
    return f'<div class="chips" style="gap:{gap}px">' + ''.join(out) + '</div>'


def page(scenes, title, header=('', ''), css='', intro='', outro='', html_attrs='data-look="diagram" data-theme="light" data-bgx="plain" data-layout="left" data-caps="box" data-fmt="16x9"', engine='engine'):
    """The whole stage.html: bundled fonts, base.css, diagram.css, the project's own css, header band, scenes, captions."""
    hl, hr = header
    scenes = [_BB.sub('', resolve_edges(s)) for s in scenes]
    body_ = ''.join(scenes)   # the product / shapes looks link their own sheet, only when a scene uses them (old pages unchanged)
    xcss = ''.join(f'<link rel="stylesheet" href="{engine}/{f}">' for k, f in (('product', 'diagram-product.css'), ('shapes', 'diagram-shapes.css'))
                   if f'data-dk="{k}"' in body_ or re.search(r'data-dlook="[^"]*' + k, body_))
    hdr = f'<header class="mono"><b>{esc(hl)}</b><span>{esc(hr)}</span></header>\n' if (hl or hr) else ''
    return f'''<!doctype html>
<html lang="en" {html_attrs}><head><meta charset="utf-8"><title>{esc(title)}</title>
<link rel="stylesheet" href="{engine}/bundle.css"><link rel="stylesheet" href="{engine}/base.css"><link rel="stylesheet" href="{engine}/diagram.css">{xcss}<link rel="stylesheet" href="{engine}/brand.css">
<style>
{css}
</style></head><body>
<div id="stage"><div id="prog"></div>
{hdr}{intro}
{''.join(scenes)}{outro}
<div id="cap"></div>
</div>
<script src="{engine}/engine.js"></script>
</body></html>
'''


def write_page(scenes, title, out='stage.html', cards='cards.json', **k):
    """page() + the scaffold's intro / outro cards and <html> attributes (cards.json, written by new_video.sh)."""
    import json, os
    if os.path.exists(cards):
        c = json.load(open(cards)); k.setdefault('intro', c.get('intro', '')); k.setdefault('outro', c.get('outro', ''))
        k.setdefault('html_attrs', c.get('html_attrs', 'data-look="diagram"'))
    hdr = k.get('header')
    if not hdr or tuple(hdr) in (('Publication name', 'Video title'), ('Series', 'Video title')):   # fill from the brand and the brief
        name = json.load(open('engine/brand.json')).get('name', '') if os.path.exists('engine/brand.json') else ''
        ttl = json.load(open('brief.json')).get('title', '') if os.path.exists('brief.json') else ''
        k['header'] = (name, ttl.replace('*', ''))
    css = pathlib.Path('stage.css').read_text() if os.path.exists('stage.css') and 'css' not in k else k.pop('css', '')
    pathlib.Path(out).write_text(page(scenes, title, css=css, **k))
    print(f'{out} written, {len(scenes)} scenes')


# ====================================================================================================== diagram looks
# references/engine.md "Diagram looks" and "Choosing a diagram look" (each look is good; the scenario picks which one).
# Four looks, one per scene:
#   boxes      the house box diagram above (node / edge / chip ...): entity and relationship structure
#   annotated  no boxes: the question set as type, hairline leaders, big numbers lead each step   (diagram.css)
#   product    white generic product-UI cards, soft primary-tinted shadow                  (diagram-product.css)
#   shapes     the concept drawn as itself: tree, disc, slot, page, dots on a scale, units, ring   (diagram-shapes.css)
# Every primitive returns (Box, svg): the Box is its host extent, so edge() joins primitives like nodes. Each one carries an
# invisible host rect (.hb) that the EDGE / ORPHAN-CHIP lints treat as a box, data-dk="<look>" (lint DLOOK: one look per
# scene) and class dp (DIAGRAM-FILL measures it as one part). Type comes from the fixed house scale TYPE (no ad-hoc sizes);
# text enters with fade / up, never pop (no scaling glyphs); colour is a tone token, never a hex.
LOOKS = ('annotated', 'product', 'shapes', 'boxes')

TYPE = {   # name -> (family, weight, px): the house type scale for the looks (craft.md "Video sizes": 22 px body minimum)
    'q': ('fd', 600, 64),    # a question set as the drawing (annotated)
    'q2': ('fd', 600, 38),   # a quoted question above a drawing
    'hl': ('fd', 600, 38), 'h': ('fd', 600, 30), 'hs': ('fd', 600, 24),       # labels, the house 38 / 30 / 24
    'b': ('mu', 500, 24), 'bs': ('mu', 500, 22), 'bb': ('mu', 700, 24), 'bbs': ('mu', 700, 22), 'e': ('mu', 600, 24),
    'm': ('dm', 500, 22), 'ms': ('dm', 500, 20),                                 # mono: SQL, axis numbers
    'n1': ('fd', 700, 150), 'n2': ('fd', 700, 110), 'n3': ('fd', 700, 96), 'n4': ('fd', 700, 60), 'n5': ('fd', 700, 40),   # big numbers
}
TONES = ('ink', 'txt', 'mut', 'acc', 'ok', 'stop', 'warn', 'highlight', 'wht', 'lit', 'litk')
_ROLE = {'fd': 'display', 'mu': 'body', 'dm': 'mono'}     # TYPE family key -> brand font role (Brand Display / Body / Mono)
_FONTS = {}


def _font_file(fam):
    """The brand's font file for a TYPE family: $VIDEO_CREATION_SKILLS_FONTS/<role>.ttf|otf, the video's engine/fonts/<role>.* (brand.py
    bundle copies them there; this file runs from <dir>/engine/), else brand.font_path from the plugin (bundled fallback)."""
    import os
    role = _ROLE[fam]; here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get('VIDEO_CREATION_SKILLS_FONTS', ''), os.path.join(here, 'fonts'), os.path.join(os.getcwd(), 'engine', 'fonts')):
        for ext in ('.ttf', '.otf'):
            fp = os.path.join(d, role + ext)
            if d and os.path.isfile(fp):
                return fp
    try:
        import sys
        if here not in sys.path:
            sys.path.insert(0, here)
        import brand
        return brand.font_path(brand.load(os.getcwd()), role)
    except Exception:
        return None


def _font(fam, wt, px):
    """PIL font for exact widths (the video's brand fonts); None when PIL or the files are missing (rough widths then)."""
    k = (fam, wt, px)
    if k in _FONTS:
        return _FONTS[k]
    f = None
    try:
        from PIL import ImageFont
        fp = _font_file(fam)
        if fp:
            f = ImageFont.truetype(fp, px)
            try:
                f.set_variation_by_axes([wt])
            except Exception:
                pass
    except Exception:
        f = None
    _FONTS[k] = f
    return f


def tw(s, style='b'):
    """Measured width of s set in a TYPE style (px at 1080p)."""
    fam, wt, px = TYPE[style]
    f = _font(fam, wt, px)
    if f is not None:
        return f.getlength(s) - (0.02 * px * len(s) if fam == 'fd' and px >= 80 else 0)
    return len(s) * px * {'fd': 0.54, 'mu': 0.55, 'dm': 0.6}[fam]


def T(x, y, s, style='b', tone='ink', anchor='start', cls='', **a):
    """Text in a TYPE style and a tone (ink txt mut acc ok stop warn highlight wht; lit / litk turn primary on data-on).
    y is the centre line. Enters with fade unless fx says otherwise."""
    w = tw(s, style); px = TYPE[style][2]
    x0 = x - (w / 2 if anchor == 'middle' else w if anchor == 'end' else 0)
    at = A(fx=a.pop('fx', 'fade'), **a) if a else ''
    c = f'tx t-{style} {tone} {cls}'.strip()
    return f'<text class="{c}" x="{x:.1f}" y="{y:.1f}" style="text-anchor:{anchor}" {at}>{esc(s)}</text>' + _bb(x0, y - px * 0.6, w, px * 1.2)


def _r(x, y, w, h, cls, rx=0, **a):
    at = (' ' + A(**a)) if a else ''
    return f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}"{at}/>' + _bb(x, y, w, h)


def _p(d, cls, **a):
    at = (' ' + A(**a)) if a else ''
    return f'<path class="{cls}" d="{d}"{at}/>'


def _g(inner, cls='', **a):
    at = (' ' + A(**a)) if a else ''
    c = f' class="{cls}"' if cls else ''
    return f'<g{c}{at}>{inner}</g>'


def _hb(x, y, w, h):
    """The invisible host box of a primitive: EDGE and ORPHAN-CHIP treat it as a box (an arrow lands 12 px off it)."""
    return f'<rect class="hb" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>' + _bb(x, y, w, h)


def _dp(kind, look, inner, cls='', **a):
    """Top-level group of a primitive: class dp + kind, data-dk = its look."""
    at = (' ' + A(**a)) if a else ''
    c = ' '.join(x for x in ('dp', kind, cls) if x)
    return f'<g class="{c}" data-dk="{look}"{at}>' + inner + '</g>'


def dgroup(inner, look, kind='hand'):
    """Mark hand-built SVG (T, leader, bignum ... composed in a project) as one part of a look, so DLOOK knows its look
    and DIAGRAM-FILL measures it. -> svg"""
    return _dp(kind, look, inner)


CHECK = 'M-7 0.5 L-2.2 5.5 L7.5 -5.5'


def check_badge(cx, cy, r=17, tone='ok', **a):
    """A solid round badge with a white tick (verified, holds up). Pops in."""
    a.setdefault('fx', 'pop')
    return (_g(f'<circle class="cbad {tone}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r}"/>'
               f'<path class="ck wht" transform="translate({cx:.1f} {cy:.1f}) scale({r / 21:.3f})" d="{CHECK}"/>', **a) + _bb(cx - r, cy - r, 2 * r, 2 * r))


def tick(x, y, tone='ok', s=1.0, **a):
    """A bare tick mark (no disc)."""
    # the entrance goes on a wrapper: engine.js animates CSS transform, which would replace the path's own transform
    return _g(f'<path class="ck {tone}" transform="translate({x:.1f} {y:.1f}) scale({s})" d="{CHECK}"/>', **a) + _bb(x - 8 * s, y - 7 * s, 16 * s, 14 * s)


# ------------------------------------------------------------------------------------- shared: the big-number treatment
def bignum(x, y, value, tone='ink', size='n1', anchor='start', **a):
    """A hero number in Brand Display 700 (n1 150 · n2 110 · n3 96 · n4 60 · n5 40 px), y = its centre line. The numbers
    are the story (420 -> 3 -> 0 -> 1), so they lead: borrowed by annotated steps, discs and product answer / record cards.
    Enters with up (never pop: no scaling glyphs). -> svg (use bignum_w(value, size) for its width)."""
    a.setdefault('fx', 'up')
    return T(x - (0.04 * TYPE[size][2] if anchor == 'start' else 0), y, value, size, tone, anchor, cls='bignum', **a)


def bignum_w(value, size='n1'):
    return tw(value, size)


# --------------------------------------------------------------------------------------------------- A · annotated
class QText:
    """A question set as type (annotate_question): .svg, .box (host), .span(phrase) -> (x0, x1), .top / .bottom (glyph band)."""

    def __init__(s, q, x0, y, style):
        s.q, s.x0, s.y, s.style = q, x0, y, style
        px = TYPE[style][2]
        s.top, s.bottom = y - 0.42 * px, y + 0.42 * px
        s.box = Box(x0 + tw(q, style) / 2, y, tw(q, style), 0.84 * px)
        s.svg = ''

    def span(s, phrase, nth=1):
        i = -1
        for _ in range(nth):
            i = s.q.index(phrase, i + 1)
        return s.x0 + tw(s.q[:i], s.style), s.x0 + tw(s.q[:i + len(phrase)], s.style)


def annotate_question(q, cx=W / 2, y=320, style='q', tone='ink', **a):
    """Look A: the question itself is the drawing (no box), centred on cx. -> QText (bracket its phrases with
    bracket(*Q.span('revenue'), Q.bottom + 12), then run leader()s from the bracket to annotation()s)."""
    w = tw(q, style); Q = QText(q, cx - w / 2, y, style)
    Q.svg = _dp('aq', 'annotated', T(cx, y, q, style, tone, 'middle', **a) + _hb(Q.box.cx - w / 2, Q.top, w, Q.bottom - Q.top))
    return Q


def bracket(x0, x1, y, side='b', inset=4, **a):
    """A primary 3 px bracket under (side='b') or over ('t') a phrase, its legs 12 px. -> (svg, (mid x, outer y))."""
    s = 1 if side == 'b' else -1
    a.setdefault('fx', 'fade')
    d = f'M{x0 + inset:.1f},{y:.1f} v{12 * s} H{x1 - inset:.1f} v{-12 * s}'
    return _p(d, 'brk', **a) + _bb(x0, min(y, y + 12 * s), x1 - x0, 12), ((x0 + x1) / 2, y + 12 * s)


def leader(pts, lit=None, dash=False, **a):
    """A 2 px hairline through pts (orthogonal runs read best), --line-2; lit=ref turns it primary when named; dash = a dotted
    leader (a value pointing at its label). Not an arrow: no head, EDGE ignores it."""
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts)
    a.setdefault('fx', 'fade')
    if lit:
        a['on'] = lit
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return _p(d, ('lead' if dash else 'hair') + (' lit' if lit else ''), **a) + _bb(min(xs), min(ys), max(xs) - min(xs) or 1, max(ys) - min(ys) or 1)


def annotation(x, y, n, head, note=None, w=360, at=None, note_at=None, lit=None, rule=3, side='b'):
    """Look A: one numbered note on a hairline rule at y (primary when lit): '1  Which quarter?' 30 px and the note 24 px
    muted, under the rule (side='b': a leader comes down onto it) or over it (side='t': a leader comes up onto it, so it
    never crosses the text). -> (Box, svg); its leader lands on (x + 16, y)."""
    at_ = dict(at=at) if at else {}
    s = _r(x, y - rule / 2, w, rule, 'rule' + (' lit' if lit else ''), fx='fade', **({'on': lit} if lit else {}), **at_)
    h = 108 if note else 66
    hy, ny = (y + 44, y + 86) if side == 'b' else ((y - 86, y - 44) if note else (y - 44, None))
    s += T(x, hy, str(n), 'h', 'acc', **at_) + T(x + 34, hy, head, 'h', 'ink', **at_)
    if note:
        s += T(x + 34, ny, note, 'b', 'mut', at=note_at or at)
    y0 = y if side == 'b' else y - h
    return Box(x + w / 2, y0 + h / 2, w, h), _dp('anote', 'annotated', s + _hb(x, y0, w, h))


def bignum_step(x, y, label, value, caption, lines=(), tone='ink', rule='', w=330, at=None, value_at=None,
                line_ats=None, flag=None, flag_at=None, lines_tone='mut', size='n1'):
    """Look A: one step of a chain where the number leads: an eyebrow label (24 px muted) on y, a rule under it (rule =
    '' grey · 'ink' · 'ok' · 'acc'), the big number, a 30 px caption, body lines (24 px), an optional flag line (a red
    'Nothing defines active' or a green 'Versioned, verified' with a tick: flag=(text, tone)). -> (Box of the number band
    for arrows, svg)."""
    px = TYPE[size][2]
    ny = y + 46 + px * 0.62; cy_ = ny + px * 0.55 + 22
    s = T(x, y, label, 'e', 'mut', at=at)
    s += _r(x, y + 28, w, 3 if rule else 2, 'rule ' + rule, fx='fade', at=at)
    s += bignum(x, ny, value, tone, size, at=value_at or at)
    s += T(x, cy_, caption, 'h', 'ink', at=value_at or at)
    la = list(line_ats or [])
    for k, l in enumerate(lines):
        s += T(x, cy_ + 50 + 36 * k, l, 'b', lines_tone, at=(la[k] if k < len(la) else (value_at or at)))
    if flag:
        fy = cy_ + 50 + 36 * len(lines) + 12
        txt, ft = flag
        if ft == 'ok':
            s += tick(x + 10, fy, 'ok', at=flag_at or at, fx='fade') + T(x + 32, fy, txt, 'bbs', 'ok', at=flag_at or at)
        else:
            s += T(x, fy, txt, 'bbs', ft, at=flag_at or at)
    band = Box(x + w / 2, ny, w, px * 1.0)
    return band, _dp('astep', 'annotated', s + _hb(x, ny - px * 0.5, w, px))


def ruled_list(x, y, label, rows, w=560, row_h=64, at=None, check_at=None):
    """Look A: a titled list without a box: the eyebrow label and rule (as bignum_step), then rows of a 30 px name and a
    24 px muted value right-aligned, hairline rules between, an optional green tick per row on check_at. rows: (name, value)
    or dict(name, value, at). -> (Box of the rows for arrows, svg)"""
    s = T(x, y, label, 'e', 'mut', at=at) + _r(x, y + 28, w, 2, 'rule', fx='fade', at=at)
    y0 = y + 28 + row_h * 0.72
    for i, r in enumerate(rows):
        r = r if isinstance(r, dict) else dict(name=r[0], value=r[1])
        ry = y0 + i * row_h; a = dict(at=r.get('at') or at, d=round(0.1 * i, 2))
        s += T(x, ry, r['name'], 'h', 'ink', **a) + T(x + w - (56 if check_at else 0), ry, r['value'], 'b', 'mut', 'end', **a)
        if check_at:
            s += tick(x + w - 16, ry, 'ok', at=check_at, d=round(0.1 * i, 2), fx='pop')
        if i < len(rows) - 1:
            s += _r(x, ry + row_h / 2 - 0.75, w, 1.5, 'rule', fx='fade', **a)
    h = row_h * len(rows)
    return Box(x + w / 2, y0 - row_h / 2 + h / 2, w, h), _dp('alist', 'annotated', s + _hb(x, y0 - row_h / 2, w, h))


def annotated_chain(steps, x=0, y=0, w=330, gap=112, cls='acc', edge_ats=None):
    """Look A: bignum_step()s in a row, one rank gap apart, joined by arrows between their number bands (420 -> 3 -> 0 -> 1).
    steps: dicts of bignum_step's arguments (label, value, caption, ...). edge_ats: the ref each arrow draws on (default:
    the next step's value_at / at). -> (list of Boxes, svg)."""
    B, s = [], ''
    for i, st in enumerate(steps):
        b, g = bignum_step(x + i * (w + gap), y, w=st.pop('w', w), **st)
        B.append(b); s += g
    ea = list(edge_ats or [])
    for i in range(len(B) - 1):
        ref = ea[i] if i < len(ea) else (steps[i + 1].get('value_at') or steps[i + 1].get('at'))
        s += edge(B[i], B[i + 1], ref, None, cls)
    return B, s


# --------------------------------------------------------------------------------------------- B · product-native
# White cards (16 px radius, 1.5 px #E3E5EE-ish line, a soft primary-tinted shadow) on a pale primary-tinted scene ground;
# each card is a small piece of real-looking, generic product UI. Card text is >= 22 px (lint PCARD) and keeps 28 px from the card edge.
PC_PAD = 28


def _pc(kind, x, y, w, h, inner, at=None, on=None, fx='up', cls=''):
    a = dict(at=at, fx=fx)
    if on:
        a['on'] = on
    card = f'<rect class="bc{" lit" if on else ""}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="16" {A(**a)}/>' + _bb(x, y, w, h)
    c = ' '.join(x for x in ('dp pcard', 'pc-' + kind, cls) if x)
    return Box(x + w / 2, y + h / 2, w, h), f'<g class="{c}" data-dk="product">' + card + inner + '</g>'


def pbadge(x, y, s, tone='', anchor='start', **a):
    """A rounded UI badge (22 px bold), left edge x (anchor='end': right edge), centred on y. tone '' (tint primary) ·
    ok · stop · warn · ink · acc (solid)."""
    w = tw(s, 'bbs') + 30; x0 = x - w if anchor == 'end' else x
    col = {'': 'acc', 'ok': 'ok', 'stop': 'stop', 'warn': 'warn', 'ink': 'wht', 'acc': 'wht'}[tone]
    inner = f'<rect class="bdg {tone}" x="{x0:.1f}" y="{y - 18:.1f}" width="{w:.1f}" height="36" rx="18"/>' + T(x0 + 15, y, s, 'bbs', col)
    return (_g(inner, **({'fx': 'pop', **a} if a else {})) if a else _g(inner)) + _bb(x0, y - 18, w, 36)


def picon(kind, x, y, tone='', s=1.0):
    """A 22 px line icon: spark (AI assistant) · metric · table · db · doc · person · history · send."""
    P = {'metric': '<path d="M-8,8 V2 M0,8 V-7 M8,8 V-2 M-11,10.5 H11"/>',
         'table': '<rect x="-10" y="-9" width="20" height="18" rx="3"/><path d="M-10,-3 H10 M-3,-3 V9"/>',
         'db': '<ellipse cx="0" cy="-7" rx="10" ry="4"/><path d="M-10,-7 V7 A10,4 0 0 0 10,7 V-7 M-10,0 A10,4 0 0 0 10,0"/>',
         'doc': '<path d="M-8,-10 h10 l6,6 v14 h-16 Z M2,-10 v6 h6"/>',
         'person': '<circle cx="0" cy="-4" r="4.5"/><path d="M-8,9 C-7,2 7,2 8,9"/>',
         'history': '<circle cx="0" cy="0" r="9.5"/><path d="M0,-5 V0 L4,3"/>'}
    if kind == 'spark':
        return f'<path class="icf {tone}" transform="translate({x:.1f} {y:.1f}) scale({s})" d="M0,-11 C1.5,-3 3,-1.5 11,0 C3,1.5 1.5,3 0,11 C-1.5,3 -3,1.5 -11,0 C-3,-1.5 -1.5,-3 0,-11Z"/>'
    return f'<g class="ic {tone}" transform="translate({x:.1f} {y:.1f}) scale({s})">{P[kind]}</g>'


def avatar(x, y, r=18):
    """A person avatar: tinted disc with a person glyph (no initials: card text stays >= 22 px)."""
    return f'<circle class="av" cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>' + picon('person', x, y + 1, 'acc', r / 18)


def _head(x, y, w, icon, label, badge=None, btone=''):
    s = picon(icon, x + PC_PAD + 12, y + 46) + T(x + PC_PAD + 36, y + 46, label, 'bbs', 'mut')
    if badge:
        s += pbadge(x + w - PC_PAD, y + 46, badge, btone, 'end')
    return s


def _div(x, y, w):
    return f'<rect class="div" x="{x + PC_PAD:.1f}" y="{y:.1f}" width="{w - 2 * PC_PAD:.1f}" height="1.5"/>'


def pcard_ask(x, y, lines, w=560, scope='All assets', label='Ask', at=None):
    """The Ask bar: 'Ask' (an AI assistant prompt), the question (34 px... set at the 30 px label size, one line per item), a scope badge and
    the send button. -> (Box, svg)"""
    h = 96 + 44 * len(lines) + 72
    s = _head(x, y, w, 'spark', label)
    for k, l in enumerate(lines):
        s += T(x + PC_PAD + 4, y + 104 + 44 * k, l, 'h', 'ink')
    yb = y + h - 46
    s += f'<rect class="div" x="{x:.1f}" y="{yb - 30:.1f}" width="{w:.1f}" height="1.5"/>' + pbadge(x + PC_PAD, yb, scope)
    s += f'<rect class="send" x="{x + w - 64:.1f}" y="{yb - 18:.1f}" width="36" height="36" rx="10"/>'
    s += f'<path class="ic wht" d="M{x + w - 46:.1f},{yb + 8:.1f} v-16 m-7,7 l7,-7 l7,7"/>'
    return _pc('ask', x, y, w, h, _g(s, at=at, fx='fade'), at=at)


def pcard_list(x, y, title, rows, w=900, icon='spark', badge=None, btone='ink', numbered=False, row_h=72, at=None,
               missing=None, missing_at=None, title_style='h'):
    """A list card: header (icon + title + badge) and rows. Each row: dict(label, right=None, rtone='', at=None, on=None,
    icon=None, check=False, note=None): a numbered ring (numbered=True, lit on its row's `on`), an icon, the label (24 px
    bold), a right badge or note, a tick. missing='Active: not defined' adds the dashed red empty row (the gap).
    -> (Box, svg)"""
    n = len(rows) + (1 if missing else 0)
    h = 92 + row_h * n + 18
    s = _g(picon(icon, x + PC_PAD + 12, y + 48) + T(x + PC_PAD + 36, y + 48, title, title_style, 'ink')
           + (pbadge(x + w - PC_PAD, y + 48, badge, btone, 'end') if badge else ''), at=at, fx='fade')
    for i, r in enumerate(rows):
        cy = y + 92 + row_h * i + row_h / 2
        ra = r.get('at') or at
        g = _div(x, cy - row_h / 2, w)
        lx = x + PC_PAD + 6
        if numbered:
            g += _g(f'<circle class="ring lit" cx="{lx + 16:.1f}" cy="{cy:.1f}" r="19"/>' + T(lx + 16, cy + 1, str(i + 1), 'bbs', 'rn', 'middle'),
                    **({'on': r['on']} if r.get('on') else {}))
            lx += 50
        if r.get('icon'):
            g += picon(r['icon'], lx + 12, cy); lx += 38
        g += T(lx, cy, r['label'], 'bb', 'ink')
        rx = x + w - PC_PAD
        s += _g(g, at=ra, fx='fade')
        if r.get('check'):
            s += check_badge(rx - 16, cy, 15, at=r.get('check_at') or ra, **({'d': r['check_d']} if r.get('check_d') is not None else {})); rx -= 48
        if r.get('right'):
            if r.get('rtone') == 'note':
                s += T(rx, cy, r['right'], 'bs', 'mut', 'end', at=r.get('right_at') or ra)
            else:
                s += pbadge(rx, cy, r['right'], r.get('rtone', ''), 'end', at=r.get('right_at') or ra)
    if missing:
        cy = y + 92 + row_h * len(rows) + row_h / 2
        s += _g(f'<rect class="empty" x="{x + PC_PAD - 8:.1f}" y="{cy - 25:.1f}" width="{w - 2 * PC_PAD + 16:.1f}" height="50" rx="10"/>'
                + T(x + PC_PAD + 10, cy, missing, 'bbs', 'stop'), at=missing_at or at, fx='pop')
    return _pc('list', x, y, w, h, s, at=at)


def pcard_answer(x, y, question, value, tone='highlight', notes=(), verdict=None, w=344, h=430, label='Answer', at=None, size='n2'):
    """An agent's answer: 'Answer' header + verdict badge (verdict=('Wrong', 'stop')), the question, the big value
    (bignum), a divider and notes. -> (Box, svg)"""
    s = _head(x, y, w, 'spark', label, *(verdict or (None, '')))
    s += T(x + PC_PAD, y + 108, question, 'h', 'ink')
    ny = y + 108 + 44 + TYPE[size][2] * 0.5
    s += bignum(x + PC_PAD, ny, value, tone, size, fx='fade')
    dy = ny + TYPE[size][2] * 0.62
    s += _div(x, dy, w)
    for k, n in enumerate(notes):
        s += T(x + PC_PAD, dy + 40 + 32 * k, n, 'bs', 'mut')
    return _pc('answer', x, y, w, h, _g(s, at=at, fx='fade'), at=at)


def pcard_metric(x, y, name, owner, lines=(), certified='Verified', version=None, w=384, h=None, at=None, on=None,
                 line_ats=None, cert_at=None):
    """A defined record (a metric, a KPI, a pricing rule): 'Metric' header, the name (30 px), owner avatar + name + 'owner',
    a divider, the definition lines, the verified badge (`certified=` sets its label; '' hides it) and a version. -> (Box, svg)"""
    h = h or (196 + 34 * len(lines) + 62)
    s = _g(_head(x, y, w, 'metric', 'Metric') + T(x + PC_PAD, y + 98, name, 'h', 'ink')
           + avatar(x + PC_PAD + 18, y + 150) + T(x + PC_PAD + 46, y + 150, owner, 'bbs', 'ink')
           + T(x + PC_PAD + 46 + tw(owner, 'bbs') + 10, y + 150, 'owner', 'bs', 'mut') + _div(x, y + 184, w), at=at, fx='fade')
    la = list(line_ats or [])
    for k, l in enumerate(lines):
        s += T(x + PC_PAD, y + 220 + 34 * k, l, 'bbs', 'txt', at=la[k] if k < len(la) else at)
    if certified:
        by = y + h - 42
        s += pbadge(x + PC_PAD, by, '✓ ' + certified, 'ok', at=cert_at or at)
        if version:
            s += T(x + w - PC_PAD, by, version, 'm', 'mut', 'end', at=cert_at or at)
    return _pc('metric', x, y, w, h, s, at=at, on=on)


def pcard_history(x, y, rows, count=None, w=520, title='Query history', at=None, row_h=58):
    """Query history: header + count badge, then rows of (SQL) in mono 22 px with a person avatar. -> (Box, svg)"""
    h = 92 + row_h * len(rows) + 14
    s = _g(picon('history', x + PC_PAD + 12, y + 48) + T(x + PC_PAD + 36, y + 48, title, 'h', 'ink')
           + (pbadge(x + w - PC_PAD, y + 48, count, 'ink', 'end') if count else ''), at=at, fx='fade')
    maxw = w - 2 * PC_PAD - 46
    for i, sql in enumerate(rows):
        cy = y + 92 + row_h * i + row_h / 2
        while tw(sql, 'm') > maxw and len(sql) > 4:
            sql = sql[:-2].rstrip() + '…' if not sql.endswith('…') else sql[:-2].rstrip() + '…'
        s += _g(_div(x, cy - row_h / 2, w) + avatar(x + PC_PAD + 16, cy, 16) + T(x + PC_PAD + 46, cy, sql, 'm', 'ink'),
                at=at, d=round(0.06 * i, 2), fx='fade')
    return _pc('history', x, y, w, h, s, at=at)


def pcard_agent(x, y, name='Your agent', sub=None, question=None, w=380, at=None):
    """An agent: spark + name (30 px), a sub line, optionally the question in a tinted bubble. -> (Box, svg)"""
    h = 112 + (40 if sub else 0) + (88 if question else 0)
    s = picon('spark', x + PC_PAD + 12, y + 50) + T(x + PC_PAD + 36, y + 50, name, 'h', 'ink')
    yy = y + 50
    if sub:
        yy += 40; s += T(x + PC_PAD + 36, yy, sub, 'bs', 'mut')
    if question:
        s += f'<rect class="bub" x="{x + PC_PAD - 6:.1f}" y="{yy + 32:.1f}" width="{w - 2 * PC_PAD + 12:.1f}" height="60" rx="12"/>'
        s += T(x + PC_PAD + 12, yy + 62, question, 'bs', 'ink')
    return _pc('agent', x, y, w, h, _g(s, at=at, fx='fade'), at=at)


def pcard_result(x, y, label, caption, value, tone='ok', w=500, h=124, at=None, value_at=None, size='n4'):
    """One run / result: spark + run label (22 px muted), a caption, the value right-aligned as a big number. -> (Box, svg)"""
    s = _g(picon('spark', x + PC_PAD + 10, y + 38, '', 0.8) + T(x + PC_PAD + 30, y + 38, label, 'bbs', 'mut')
           + T(x + PC_PAD, y + 84, caption, 'b', 'txt'), at=at, fx='fade')
    s += bignum(x + w - PC_PAD, y + h / 2 + 4, value, tone, size, 'end', at=value_at or at, lead=0)
    return _pc('result', x, y, w, h, s, at=at)


def pcard_empty(x, y, label, title, notes=(), w=344, h=430, at=None):
    """An empty UI slot: header label, a dashed ghost document, the title and notes centred under it (a definition nobody
    wrote). -> (Box, svg)"""
    m = x + w / 2
    s = T(x + PC_PAD, y + 46, label, 'bbs', 'mut')
    s += f'<path class="ghostdoc" d="M{m - 50:.1f},{y + 106:.1f} h66 l34,34 v100 h-100 Z M{m + 16:.1f},{y + 106:.1f} v34 h34"/>'
    s += T(m, y + 290, title, 'h', 'ink', 'middle')
    for k, n in enumerate(notes):
        s += T(m, y + 334 + 32 * k, n, 'bs', 'mut', 'middle')
    return _pc('empty', x, y, w, h, _g(s, at=at, fx='fade'), at=at)


def pcard_note(x, y, lines, badge=None, btone='stop', w=400, at=None, line_at=None):
    """A flag card: a badge ('2 answers · 1 question') and one or two 30 px lines (the verdict). -> (Box, svg)"""
    h = 96 + 44 * len(lines) + 12
    s = (pbadge(x + PC_PAD, y + 46, badge, btone, at=at) if badge else '')
    s += _g(''.join(T(x + PC_PAD, y + 104 + 44 * k, l, 'h', 'ink') for k, l in enumerate(lines)), at=line_at or at, fx='fade')
    return _pc('note', x, y, w, h, s, at=at)


def pcard_stat(x, y, title, value, note=None, icon='db', badge=None, btone='', tone='ok', w=360, h=300, at=None, value_at=None, size='n5'):
    """A card that reports one figure: icon + title (30 px), a badge, a divider, the value as a big number and a note
    beside it (the warehouse: '5 of 5  hold up'). -> (Box, svg)"""
    s = _g(picon(icon, x + PC_PAD + 14, y + 52, '', 1.3) + T(x + PC_PAD + 44, y + 52, title, 'h', 'ink')
           + (pbadge(x + PC_PAD, y + 112, badge, btone) if badge else '') + _div(x, y + 160, w), at=at, fx='fade')
    vy = y + 160 + (h - 160) / 2
    s += _g(bignum(x + PC_PAD, vy, value, tone, size, fx=None) + (T(x + PC_PAD + tw(value, size) + 14, vy + 2, note, 'bb', tone) if note else ''),
            at=value_at or at, fx='up')
    return _pc('stat', x, y, w, h, s, at=at)


def pcard(kind, x, y, **kw):
    """Dispatch: pcard('ask' | 'list' | 'answer' | 'metric' | 'history' | 'agent' | 'result' | 'empty' | 'note' | 'stat', x, y, ...)."""
    return {'ask': pcard_ask, 'list': pcard_list, 'answer': pcard_answer, 'metric': pcard_metric, 'history': pcard_history,
            'agent': pcard_agent, 'result': pcard_result, 'empty': pcard_empty, 'note': pcard_note, 'stat': pcard_stat}[kind](x, y, **kw)


# ----------------------------------------------------------------------------------- C · shapes that are the thing
def tree(x, y, labels, path, dx=300, h=480, at_levels=None, at_root=None, at_leaf=None, leaf_note=None, count_note=None, tone='acc'):
    """Look C: a branching tree, one level per decision: 2^k branches at level k, the chosen path drawn through them in
    primary, the leaf it reaches ringed. labels: [(head, rule)] per level, set above it. path: 0/1 per level.
    -> (Box of the tree, svg, (leaf x, leaf y))"""
    n = len(labels); Y0, Y1 = y + 100, y + 100 + h
    at_levels = at_levels or [None] * n

    def ys(k):
        m = 2 ** k
        return [Y0 + (Y1 - Y0) * (i + 0.5) / m for i in range(m)]
    s, on = '', 0
    for k in range(n):
        xa, xb = x + k * dx, x + (k + 1) * dx
        A_, B_ = ys(k), ys(k + 1)
        lv = ''.join(f'<path class="br" d="M{xa},{ya:.1f} C{xa + dx * .5},{ya:.1f} {xb - dx * .5},{B_[2 * i + j]:.1f} {xb},{B_[2 * i + j]:.1f}"/>'
                     for i, ya in enumerate(A_) for j in (0, 1))
        s += _g(lv, at=at_levels[k], fx='fade')
        nx = on * 2 + path[k]; ya, yb = A_[on], B_[nx]
        s += _g(f'<path class="br on" d="M{xa},{ya:.1f} C{xa + dx * .5},{ya:.1f} {xb - dx * .5},{yb:.1f} {xb},{yb:.1f}"/>', at=at_levels[k], d=0.25, fx='fade')
        on = nx
        hd, rl = labels[k]
        s += T(xa + dx / 2, y + 16, hd, 'hs', 'ink', 'middle', at=at_levels[k]) + T(xa + dx / 2, y + 52, rl, 'bs', 'mut', 'middle', at=at_levels[k])
    s += f'<circle class="troot" cx="{x}" cy="{(Y0 + Y1) / 2}" r="16" {A(at=at_root, fx="pop")}/>'
    lx = x + n * dx; L = ys(n)
    s += _g(''.join(f'<circle class="lf{" on" if i == on else ""}" cx="{lx}" cy="{yy:.1f}" r="{7 if i == on else 5}"/>' for i, yy in enumerate(L)), at=at_leaf, fx='fade')
    ly = L[on]
    s += f'<circle class="lring" cx="{lx}" cy="{ly:.1f}" r="17" {A(at=at_leaf, fx="pop", d=0.2)}/>'
    if leaf_note:
        s += T(lx + 34, ly, leaf_note, 'bb', 'ok', at=at_leaf, d=0.2)
    if count_note:
        s += T(lx + 34, Y1 + 18, count_note, 'bbs', 'mut', at=at_leaf, d=0.2)
    w = n * dx + 34 + (max(tw(leaf_note or '', 'bb'), tw(count_note or '', 'bbs')))
    B = Box(x + n * dx / 2, (Y0 + Y1) / 2, n * dx, Y1 - Y0)
    return B, _dp('stree', 'shapes', s + _hb(x - 16, Y0, n * dx + 16, Y1 - Y0) + _bb(x - 16, y, w + 16, Y1 - y + 30)), (lx, ly)


def disc(cx, cy, r, value, tone='highlight', caption=None, sub=None, at=None, value_at=None, sub_at=None, size=None, word=False):
    """Look C: a solid disc that IS the number (the miss, the count): the value in white big type inside (word=True: a
    24 px word, for an actor such as 'agent'), an optional 30 px caption and 22 px sub under it. tone highlight (the miss) ·
    acc · ok · ink. -> (Box, svg)"""
    size = size or ('n3' if r >= 110 else 'n4' if r >= 70 else 'n5')
    s = f'<circle class="sdisc {tone}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" {A(at=at, fx="pop")}/>'
    if word:   # a word in the disc (an actor: 'agent'), 24 px bold, not a big number
        s += T(cx, cy, value, 'bb', 'wht', 'middle', at=value_at or at, d=0.15)
    else:
        s += bignum(cx, cy, value, 'wht', size, 'middle', at=value_at or at, d=0.15)
    ext = r
    if caption:
        s += T(cx, cy + r + 50, caption, 'h', 'ink', 'middle', at=at); ext = r + 70
    if sub:
        s += T(cx, cy + r + 88, sub, 'bs', 'mut', 'middle', at=sub_at or at); ext = r + 104
    wc = max(2 * r, tw(caption or '', 'h'), tw(sub or '', 'bs'))
    return Box(cx, cy, 2 * r, 2 * r), _dp('sdiscg', 'shapes', s + _hb(cx - r, cy - r, 2 * r, 2 * r) + _bb(cx - wc / 2, cy - r, wc, r + ext))


def tile(x, y, w, h, label, tone='acc', **a):
    """Look C: a solid tinted tile (a thing that is there: a document the assistant was given). -> (Box, svg)"""
    a.setdefault('fx', 'left')
    s = _g(f'<rect class="stile {tone}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="14"/>' + T(x + 26, y + h / 2, label, 'bb', tone if tone != 'acc' else 'acc'), **a)
    return Box(x + w / 2, y + h / 2, w, h), _dp('stileg', 'shapes', s + _hb(x, y, w, h))


def slot(x, y, w, h, label='?', **a):
    """Look C: an empty slot to be filled: dashed red outline, faint red fill, the missing thing's name centred. -> (Box, svg)"""
    a.setdefault('fx', 'pop')
    s = _g(f'<rect class="sslot" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="14"/>' + T(x + w / 2, y + h / 2, label, 'bb', 'stop', 'middle'), **a)
    return Box(x + w / 2, y + h / 2, w, h), _dp('sslotg', 'shapes', s + _hb(x, y, w, h))


def doc_page(x, y, w=220, h=280, filled=False, mark='?', check=False, caption=None, sub=None, at=None, check_at=None, sub_at=None):
    """Look C: a page with a folded corner. Blank (dashed, a muted '?': never written down) or filled (solid primary with
    text lines, check=True adds the verified badge on its edge: written, owned). Caption / sub under it. -> (Box, svg)"""
    f = 44
    d = f'M{x:.1f},{y:.1f} h{w - f} l{f},{f} v{h - f} h-{w} Z'
    if filled:
        ln = ''.join(f'<line class="pline" x1="{x + 34:.1f}" y1="{y + 80 + k * 44:.1f}" x2="{x + w - (70 if k % 2 else 40):.1f}" y2="{y + 80 + k * 44:.1f}"/>' for k in range(4))
        s = _g(f'<path class="spage solid" d="{d}"/>' + ln, at=at, fx='pop')
    else:
        s = _g(f'<path class="spage" d="{d}"/>', at=at, fx='pop') + (T(x + w / 2, y + h / 2 + 10, mark, 'n3', 'mut', 'middle', at=at) if mark else '')
    if check:
        s += check_badge(x + w, y + h / 2 + 40, 30, at=check_at or at)
    ext = h
    if caption:
        s += T(x + w / 2, y + h + 50, caption, 'h', 'ink', 'middle', at=at); ext = h + 70
    if sub:
        s += T(x + w / 2, y + h + 88, sub, 'bs', 'mut', 'middle', at=sub_at or at); ext = h + 104
    wc = max(w + (30 if check else 0), tw(caption or '', 'h'), tw(sub or '', 'bs'))
    return Box(x + w / 2, y + h / 2, w, h), _dp('spageg', 'shapes', s + _hb(x, y, w, h) + _bb(x + w / 2 - wc / 2, y, wc, ext))


def scale_dots(x0, x1, y0, rows, lo, hi, row_gap=130, unit='%', label_every=2, same=None, gap=None, at=None, axis_at=None):
    """Look C: answers as dots on ONE shared scale: a track per row (label left of it), a dot at each value, value labels
    above, ticks and numbers under the last row. same=ref draws a dashed green line through equal values; gap=(i, j, text,
    ref, text2, ref2) draws the red span between row i's and row j's dots with its note. rows: dict(label, value, tone
    ok | stop | acc, at, value_at). -> (list of row-label Boxes for arrows, svg, x_of(value))"""
    xv = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    s, RB = '', []
    ys = [y0 + i * row_gap for i in range(len(rows))]
    by = ys[-1] + 70
    for v in range(int(lo), int(hi) + 1):
        s += f'<line class="stick" x1="{xv(v):.1f}" y1="{by}" x2="{xv(v):.1f}" y2="{by + (12 if v % label_every == 0 else 8)}" {A(at=axis_at or at, fx="fade")}/>'
        if v % label_every == 0:
            s += T(xv(v), by + 36, f'{v}{unit}', 'ms', 'mut', 'middle', at=axis_at or at)
    vals = {}
    for r, y in zip(rows, ys):
        ra = r.get('at') or at; va = r.get('value_at') or ra
        lw = tw(r['label'], 'bb')
        s += T(x0 - 30, y, r['label'], 'bb', 'mut', 'end', at=ra, lead=0) + _hb(x0 - 30 - lw, y - 18, lw, 36)
        RB.append(Box(x0 - 30 - lw / 2, y, lw, 36))
        s += f'<line class="strack" x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" {A(at=ra, fx="fade", lead=0)}/>' + _bb(x0, y - 3, x1 - x0, 6)
        t = r.get('tone', 'acc'); xx = xv(r['value'])
        s += f'<circle class="sdot {t}" cx="{xx:.1f}" cy="{y}" r="22" {A(at=va, fx="pop", lead=0)}/>' + _bb(xx - 22, y - 22, 44, 44)
        right = r.get('side', 'r' if t != 'stop' else 'l') == 'r'
        s += T(xx + (34 if right else -34), y - 40, f"{r['value']}{unit}", 'n5', t, 'start' if right else 'end', at=va, lead=0)
        vals.setdefault(r['value'], []).append(y)
    if same:
        for v, yy in vals.items():
            if len(yy) > 1:
                s += f'<line class="ssame" x1="{xv(v):.1f}" y1="{min(yy) - 40}" x2="{xv(v):.1f}" y2="{max(yy) + 40}" {A(at=same, fx="fade", lead=0)}/>'
    if gap:
        i, j, txt, ref = gap[:4]
        a_, b_ = sorted((xv(rows[i]['value']), xv(rows[j]['value'])))
        yg = ys[i]
        s += _p(f'M{a_ + 30:.1f},{yg} H{b_ - 30:.1f}', 'sgap', at=ref, fx='fade')
        s += T((a_ + b_) / 2, yg - 30, txt, 'bb', 'stop', 'middle', at=ref)
        if len(gap) > 4:
            s += T((a_ + b_) / 2, yg + 34, gap[4], 'bb', 'warn', 'middle', at=gap[5])
    return RB, _dp('sscale', 'shapes', s + f'<rect class="hbz" x="{x0}" y="{y0 - 80}" width="{x1 - x0}" height="{by - y0 + 130}"/>'), xv


def unit_stack(x, base, n, cols=6, label=None, count=True, tone='acc', u=13, p=17, at=None, d=None, check_at=None, check=False):
    """Look C: n unit squares stacking up from `base` in rows of `cols` (one square = one item: a query), the count above
    and the name (label, '\\n' splits two lines) under it; check=True adds a tick badge above the count (holds up, on
    check_at). The count is the drawing: lint UNITS checks squares == n == the count label. -> (Box, svg)"""
    a = dict(at=at, fx='up')
    if d is not None:
        a['d'] = d
    sw = cols * p - (p - u); rows_ = math.ceil(n / cols); top = base - rows_ * p
    us = ''.join(f'<rect class="u {tone}" x="{x + (i % cols) * p:.1f}" y="{base - u - (i // cols) * p:.1f}" width="{u}" height="{u}" rx="2.5"/>' for i in range(n))
    s = _g(us, **a)
    if count:
        s += T(x + sw / 2, top - 26, str(n), 'n5', 'ink', 'middle', cls='ucount', at=at, **({'d': d} if d is not None else {}))
    if check:
        s += check_badge(x + sw / 2, top - 82, 17, at=check_at or at, **({'d': d} if d is not None else {}))
    ext_t = top - (100 if check else 50 if count else 0)
    ext_b = base
    if label:
        for j, part in enumerate(label.split('\n')):
            s += T(x + sw / 2, base + 30 + j * 30, part, 'bbs', 'txt', 'middle', at=at, **({'d': d} if d is not None else {}))
        ext_b = base + 30 + 30 * len(label.split('\n'))
    wl = max([sw] + [tw(q, 'bbs') for q in (label or '').split('\n')])
    return Box(x + sw / 2, (top + base) / 2, sw, base - top), (f'<g class="dp ustack" data-dk="shapes" data-n="{n}">' + s + _hb(x, top, sw, base - top)
                                                              + _bb(x + sw / 2 - wl / 2, ext_t, wl, ext_b - ext_t) + '</g>')


def unit_field(x, y, n, cols=13, lit=0, lit_on=None, u=13, p=17, at=None, title=None, note=None):
    """Look C: a field of n unit squares (the whole history); the first `lit` light primary on lit_on (the ones that group).
    Title (30 px) above, note (22 px) under. -> (Box, svg)"""
    cells = ''.join(f'<rect class="u {"lit" if i < lit else ""}" x="{x + (i % cols) * p:.1f}" y="{y + (i // cols) * p:.1f}" width="{u}" height="{u}" rx="2.5"'
                    + (f' {A(on=lit_on, od=round(0.004 * i, 3))}' if i < lit and lit_on else '') + '/>' for i in range(n))
    w = cols * p - (p - u); h = math.ceil(n / cols) * p - (p - u)
    s = _g(cells, at=at, fx='fade')
    if title:
        s += T(x, y - 34, title, 'h', 'ink', at=at, cls='ucount' if title[:1].isdigit() else '')   # '259 queries': lint UNITS reads the count
    if note:
        s += T(x, y + h + 30, note, 'bs', 'mut', at=at)
    return Box(x + w / 2, y + h / 2, w, h), (f'<g class="dp ufield" data-dk="shapes" data-n="{n}">' + s + _hb(x, y, w, h)
                                            + _bb(x, y - 52 if title else y, max(w, tw(title or '', 'h'), tw(note or '', 'bs')), h + (52 if title else 0) + (46 if note else 0)) + '</g>')


def cylinder(cx, cy, w=220, h=260, label='Warehouse', sub=None, at=None, sub_at=None):
    """Look C: a bold store (3.5 px ink outline, tint body, white lid): the warehouse as an object, label inside, sub under.
    -> (Box, svg)"""
    rx, ry = w / 2, 26
    t, bt = cy - h / 2 + ry, cy + h / 2 - ry
    s = _g(f'<path d="M{cx - rx:.1f},{t:.1f} V{bt:.1f} A{rx},{ry} 0 0 0 {cx + rx:.1f},{bt:.1f} V{t:.1f}"/><ellipse cx="{cx:.1f}" cy="{t:.1f}" rx="{rx}" ry="{ry}"/>',
           'scylb', at=at, fx='pop')
    s += T(cx, cy + 20, label, 'h', 'ink', 'middle', at=at)
    if sub:
        s += T(cx, cy + h / 2 + 30, sub, 'bs', 'mut', 'middle', at=sub_at or at)
    return Box(cx, cy, w, h), _dp('scyl', 'shapes', s + _hb(cx - rx, cy - h / 2, w, h) + _bb(cx - rx, cy - h / 2, w, h + (46 if sub else 0)))


def ring(cx, cy, r, items, center=None, center_sub=None, at=None, tone='acc', center_at=None):
    """Look C: a recap ring / loop: stations evenly round a circle from 12 o'clock, clockwise; arcs with small heads carry
    the eye from each station to the next (the last back to the first). items: dict(label, sub=None, at, on=None) (lit on
    `on`). center: a big number or word in the middle (shared bignum treatment). -> (Box, svg, [station points])"""
    n = len(items); s = ''
    s += f'<circle class="rtrack" cx="{cx}" cy="{cy}" r="{r}" {A(at=at, fx="fade")}/>'
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a), a))
    gapa = 0.30   # radians of air either side of a station
    for i in range(n):
        a0 = pts[i][2] + gapa; a1 = pts[i][2] + 2 * math.pi / n - gapa
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0)); p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        ia = items[(i + 1) % n].get('at') or at
        s += f'<path class="rarc {tone}" d="M{p0[0]:.1f},{p0[1]:.1f} A{r},{r} 0 0 1 {p1[0]:.1f},{p1[1]:.1f}" pathLength="1" {A(at=ia, fx="fade", on=ia)}/>'
        ang = a1 + math.pi / 2
        s += _g(f'<polygon class="rah {tone}" points="0,0 -16,-7.5 -12,0 -16,7.5" transform="translate({p1[0]:.1f} {p1[1]:.1f}) rotate({math.degrees(ang):.1f})"/>', at=ia, fx='fade', d=0.3)
    for (px_, py_, a), it in zip(pts, items):
        ia = it.get('at') or at
        s += f'<circle class="rst {tone}{" lit" if it.get("on") else ""}" cx="{px_:.1f}" cy="{py_:.1f}" r="15" {A(at=ia, fx="pop", **({"on": it["on"]} if it.get("on") else {}))}/>'
        c, sn = math.cos(a), math.sin(a)
        anchor = 'middle' if abs(c) < 0.3 else ('start' if c > 0 else 'end')
        lx = px_ + c * 40; ly = py_ + sn * 40 + (-14 if sn < -0.7 else 14 if sn > 0.7 else 0)
        if it.get('sub'):
            ly2 = ly + (-34 if sn < -0.7 else 34)
            if sn < -0.7:
                ly, ly2 = ly - 34, ly
            s += T(lx, ly, it['label'], 'h', 'ink', anchor, at=ia) + T(lx, ly2, it['sub'], 'bs', 'mut', anchor, at=ia)
        else:
            s += T(lx, ly, it['label'], 'h', 'ink', anchor, at=ia)
    if center:
        s += bignum(cx, cy - (18 if center_sub else 0), center, 'ink', 'n3', 'middle', at=center_at or at)
        if center_sub:
            s += T(cx, cy + 56, center_sub, 'bs', 'mut', 'middle', at=center_at or at)
    wl = max(tw(it['label'], 'h') for it in items) + 60
    return Box(cx, cy, 2 * r, 2 * r), _dp('sring', 'shapes', s + _hb(cx - r, cy - r, 2 * r, 2 * r) + _bb(cx - r - wl, cy - r - 80, 2 * (r + wl), 2 * r + 160)), pts
