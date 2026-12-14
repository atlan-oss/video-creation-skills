#!/usr/bin/env python3
"""Regression test for how intake picks the video type (route.py + brief.py infer). usage: test_intake.py   (exit 1 on a miss)

Run it after editing styles.json "names" / "triggers" / "product_terms" or route.py. Offline; brand-kit product terms are
tested with a throwaway kit. Each case is a request (and optionally a
source text) with the type it must produce and where the choice must come from (asked / content / request / default).
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brief  # noqa: E402

REQUESTS = [  # (request, type, type_from)
    ("Explain how event sourcing differs from a plain table for the backend team", 'concept-explainer', 'request'),
    ("Why do chatbots need context?", 'concept-explainer', 'request'),
    ("Make a video about the dashboard", 'product-demo', 'request'),
    ("Explain how the settings page works", 'slides-then-demo', 'request'),
    ("Make a short video on the playbook", 'concept-explainer', 'default'),        # "short" = brief, never vertical
    ("A TikTok on why chatbots invent answers", 'short-vertical', 'asked'),
    ("Show the slides first, then the real product, for customers", 'slides-then-demo', 'asked'),
    ("Make this funny: chatbots without docs", 'humorous-explainer', 'asked'),
    ("Announce the new dark mode on LinkedIn", 'launch', 'asked'),
    ("A product demo of the playbook ideas", 'product-demo', 'asked'),             # asked wins over the content's nature
    ("Make a tutorial about the settings page", 'tutorial', 'asked'),              # asked wins over the product term
    ("A sizzle reel for the budget planner", 'reel', 'asked'),
    ("Before and after: expenses in a spreadsheet vs in the app", 'before-after', 'asked'),
]
KIT_REQUESTS = [  # product terms from the brand kit (voice.product_terms: ["Ledgerly"])
    ("Make a video about Ledgerly", 'product-demo', 'request'),
    ("Explain how Ledgerly works", 'slides-then-demo', 'request'),
]

SOURCES = [  # (label, text, type)
    ('concept', "# Why agents guess\nAn agent guesses because the meaning of a word is not written down. That matters: the idea "
                "is that context is a layer, which is why the same model scores differently. The point is the mechanism.\n" * 6, 'concept-explainer'),
    ('tutorial', "# Set up the connector\n1. Open the Settings page.\n2. Click Connections.\n3. Select Postgres.\n4. Paste the host URL.\n"
                 "5. Run the test.\n", 'tutorial'),
    ('cli', "# Install\n```bash\npip install quarry\n```\nThen:\n```bash\nquarry init\n```\n", 'tutorial'),
    ('launch', "# Introducing Budget Planner\nBudget Planner is now available to every team. What's new: one place for budget "
               "rules.\n", 'launch'),
    ('before-after', "# The old way and the new way\nThe old way: three expense sheets. Teams used to guess. **Before:** a wiki page.\n"
                     "**After:** one shared budget. The new way: one source.\n", 'before-after'),
    ('demo', "# Budget Planner\nOpen the Budgets tab in the sidebar. Click a budget to open the detail panel. The Rules tab shows the "
             "formula; the Usage tab shows what uses it. Use the search bar to filter. Click the History tab.\n", 'product-demo'),
    ('slides-demo', ("# Why one budget\nTeams overspend because the rule is not written down, which is why totals differ. The idea "
                     "matters because the same team improves. ") * 3 + "In Budget Planner, open the Budgets tab, click a budget, "
                     "open the Rules tab, click the Usage tab, use the search bar, click History.\n", 'slides-then-demo'),
    ('multi-surface', "Start in the deck, then open Budget Planner in the browser: click the budget, open the Rules tab, click "
                      "Usage. Then in Claude Code in the terminal, ask the question. Click the button, open the panel.\n", 'multi-surface-story'),
]


def main():
    miss = 0
    for req, ty, frm in REQUESTS:
        b = brief.infer(req)
        ok = b['type'] == ty and b['type_from'] == frm; miss += not ok
        print(('ok  ' if ok else 'MISS'), f"{req!r}: {b['type']} ({b['type_from']})" + ('' if ok else f'  expected {ty} ({frm})'))
    import route
    with tempfile.TemporaryDirectory() as kd:      # a throwaway brand kit whose product term is "Ledgerly"
        json.dump({'schema': 'video-creation-skills.brand/1', 'name': 'Test', 'voice': {'product_terms': ['Ledgerly']}}, open(os.path.join(kd, 'brand.json'), 'w'))
        old = os.environ.get('VIDEO_CREATION_SKILLS_BRAND'); os.environ['VIDEO_CREATION_SKILLS_BRAND'] = kd
        try:
            for req, ty, frm in KIT_REQUESTS:
                b = brief.infer(req)
                ok = b['type'] == ty and b['type_from'] == frm; miss += not ok
                print(('ok  ' if ok else 'MISS'), f"kit {req!r}: {b['type']} ({b['type_from']})" + ('' if ok else f'  expected {ty} ({frm})'))
        finally:
            if old is None: os.environ.pop('VIDEO_CREATION_SKILLS_BRAND', None)
            else: os.environ['VIDEO_CREATION_SKILLS_BRAND'] = old
    with tempfile.TemporaryDirectory() as td:
        for label, text, ty in SOURCES:
            got, why, _ = route.route(text); ok = got == ty; miss += not ok
            print(('ok  ' if ok else 'MISS'), f'source {label}: {got}' + ('' if ok else f'  expected {ty} ({why})'))
        # an asked type survives `brief.py route`; an unasked one follows the source
        src = os.path.join(td, 'demo.md'); open(src, 'w').write(SOURCES[5][1])
        for req, want in (("A tutorial about this page " + src, 'tutorial'), ("A video about " + src, 'product-demo')):
            bp = os.path.join(td, 'brief.json'); json.dump(brief.resolve(brief.infer(req)), open(bp, 'w'))
            subprocess.run([sys.executable, os.path.join(HERE, 'brief.py'), 'route', bp], capture_output=True)
            got = json.load(open(bp))['type']; ok = got == want; miss += not ok
            print(('ok  ' if ok else 'MISS'), f'route keeps/sets {want}: {got}')
    print(f'intake: {miss} miss(es)')
    return 1 if miss else 0


if __name__ == '__main__':
    sys.exit(main())
