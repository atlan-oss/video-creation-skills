#!/usr/bin/env python3
"""Content SIGNALS for the type: a hint only. The type is chosen by intent (references/intent.md: the user's goal, not their
words); this keyword routing missed 11 of 24 intent cases on its own.

usage: route.py <source.md> [--request "the user's words"]     prints the recommended type, the signals and the runner-up

Precedence (brief.py applies it; intake.md "Choosing the type"):
  1. asked     the user named a type ("a product demo", "a TikTok", "slides then a demo", "make it funny"): always followed.
  2. content   the source says what kind of video it wants (this module):
                 ordered steps or commands          -> tutorial
                 news: released, now available      -> launch
                 old way vs new way                 -> before-after
                 3+ surfaces (deck, app, terminal)  -> multi-surface-story
                 product screens + the why          -> slides-then-demo
                 product screens, little why        -> product-demo
                 an idea, framework or mechanism    -> concept-explainer (diagram look)
  3. request   weak trigger words ("why", "page") and product terms ("a video about the settings page" -> product-demo).
               Product terms: styles.json "product_terms" (generic UI words) + the brand kit's voice.product_terms.
  4. default   concept-explainer.
Format and tone types (short-vertical, humorous-explainer, reel) are never content picks: they come from the request only.
The signals are a recommendation for the agent, who has read the source: when it disagrees, it says why in brief "_route".
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STY = json.load(open(os.path.join(HERE, '..', 'assets', 'layouts', 'styles.json')))

LAUNCH = r"\b(now available|generally available|introducing|we(?:'ve| have)? (?:shipped|launched|released)|is live|just launched|new in \w+|what'?s new|release notes?|changelog|announc\w+)\b"
# explicit contrast only ("before" / "after" alone are ordinary words): the old way vs the new way, labelled before/after
CONTRAST = r"(\bold way\b|\bnew way\b|\bused to\b|\bno longer\b|^\s*[*_|]*\s*(?:before|after)\s*[*_]*\s*[:|]|\bbefore\s*(?:/|vs\.?|versus)\s*after\b|\bwithout \w+[^.]{0,60}\. with \w+)"
UI = r"\b(click|clicks|open the|opens the|tab|tabs|button|sidebar|screen|panel|navigate|dropdown|search bar|the page shows|select the|toggle|dashboard|in the app|on the page)\b"
WHY = r"\b(why|because|means|matters|concept|framework|principle|idea|the difference|trade-?off|mental model|so that|which is why|the point)\b"
SURF = {'terminal': r'\b(claude code|terminal|cli|command line)\b', 'web app': r'\b(web app|browser|in the app|web page|website)\b',
        'desktop': r'\bdesktop app\b', 'deck': r'\b(deck|slides?)\b', 'chat': r'\b(slack|teams|chat window)\b', 'editor': r'\b(vs ?code|ide|editor)\b'}


def product_terms():
    """styles.json's generic product words + the active brand kit's voice.product_terms (lower case)."""
    sys.path.insert(0, HERE); import brand
    kit = [t.lower() for t in ((brand.load(None).get('voice') or {}).get('product_terms') or []) if t]
    return list(dict.fromkeys(STY.get('product_terms', []) + kit))


HANDS = set('run install open click type copy paste connect configure enable navigate clone download sign log upload deploy select choose go press launch add create set search drag save'.split())


def words(t): return max(1, len(re.findall(r'\w+', t)))


def signals(text):
    t = text.lower(); n = words(t); per_k = lambda c: round(1000 * c / n, 1)
    # a procedure, not a list of rules or questions: numbered items that start with a hands-on verb, or "Step" headings
    items = re.findall(r'(?m)^\s*\d+[.)]\s+\**([A-Za-z]+)', text)
    hands = [w for w in items if w.lower() in HANDS]
    steps = (len(hands) if len(hands) * 2 >= len(items) else 0) + len(re.findall(r'(?im)^#+\s*step\b', text))
    cmds = len(re.findall(r'(?m)^```(?:bash|sh|shell|zsh|console|terminal)\s*$', text)) + len(re.findall(r'(?m)^\s*\$\s+\S', text))
    prod = sum(t.count(p) for p in product_terms())
    return {'words': n, 'steps': steps, 'commands': cmds,
            'launch': len(re.findall(LAUNCH, t)), 'launch_top': bool(re.search(LAUNCH, t[:400])),
            'contrast': len(re.findall(CONTRAST, t, re.M)), 'ui_n': len(re.findall(UI, t)) + prod,
            'ui': per_k(len(re.findall(UI, t)) + prod), 'why': per_k(len(re.findall(WHY, t))),
            'surfaces': sorted(k for k, p in SURF.items() if re.search(p, t))}


def route(text):
    """(type, reason, signals) from the source text"""
    s = signals(text)
    if s['steps'] >= 4 or s['commands'] >= 2:
        return 'tutorial', f"{s['steps']} hands-on steps, {s['commands']} shell commands: the viewer follows along", s
    if s['launch'] >= 2 and s['launch_top']:      # news says so up front (title or opening), not in a passing "release note"
        return 'launch', f"{s['launch']} release phrases (now available, introducing...): it is news", s
    if s['contrast'] >= 3:
        return 'before-after', f"{s['contrast']} explicit contrasts (old way / new way, before: / after:, used to)", s
    if len(s['surfaces']) >= 3 and s['ui_n'] >= 5:
        return 'multi-surface-story', f"{len(s['surfaces'])} surfaces ({', '.join(s['surfaces'])}) with product screens", s
    if s['ui'] >= 6 and s['ui_n'] >= 5:
        if s['why'] >= 6:
            return 'slides-then-demo', f"product screens ({s['ui']}/1k) and the why ({s['why']}/1k): frame the idea, then prove it in the product", s
        return 'product-demo', f"product screens ({s['ui']}/1k) with little explanation ({s['why']}/1k): show it", s
    return 'concept-explainer', f"an idea or mechanism (why {s['why']}/1k, screens {s['ui']}/1k): diagrams, the house look", s


def asked(req):
    """the type the user named outright, else None (styles.json "names"; the longest match wins)"""
    r = ' ' + (req or '').lower() + ' '; best = (0, None)
    for k, st in STY['styles'].items():
        for w in st.get('names', []):
            if re.search(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', r) and len(w) > best[0]: best = (len(w), k)
    return best[1]


def product_named(req):
    r = (req or '').lower()
    return next((p for p in product_terms() if p in r), None)


if __name__ == '__main__':
    src = sys.argv[1]; req = sys.argv[sys.argv.index('--request') + 1] if '--request' in sys.argv else ''
    a = asked(req)
    ty, why, s = route(open(src).read())
    if a: print(f'type: {a} (asked: the user named it; content would pick {ty})')
    else: print(f'type: {ty} ({why})')
    print('signals:', json.dumps(s))
