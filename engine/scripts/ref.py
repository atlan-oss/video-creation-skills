#!/usr/bin/env python3
"""Read one section of a skill doc instead of the whole file. usage:
  python3 ref.py <doc>                 index: every ## / ### heading with its size in chars
  python3 ref.py <doc> <words ...>     the section(s) whose heading contains all the words (case-insensitive), each up to
                                       the next heading of the same or a higher level
<doc> is a reference name (engine, styles, live-demo, critic, ...), SKILL or CHANGELOG. Why: engine.md is ~66K chars and a
shell read caps near 30K, so `cat engine.md` silently drops its later sections (Lint, Captions); guessed `sed -n` ranges
cut sections in half. Same text, whole sections, fewer tokens."""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def path_of(doc):
    d = re.sub(r'\.md$', '', doc)
    for p in (os.path.join(ROOT, 'references', d + '.md'), os.path.join(ROOT, d.upper() + '.md'), os.path.join(ROOT, d + '.md')):
        if os.path.exists(p): return p
    names = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, 'references')) if f.endswith('.md'))
    sys.exit(f'ref: no doc "{doc}" (references: {", ".join(names)}; or SKILL, CHANGELOG)')


def sections(text):
    lines, fence, out = text.split('\n'), False, []
    for i, l in enumerate(lines):
        if l.startswith('```'): fence = not fence
        m = None if fence else re.match(r'(#{2,4}) (.+)', l)
        if m: out.append([len(m.group(1)), m.group(2).strip(), i])
    for k, s in enumerate(out):
        end = next((t[2] for t in out[k + 1:] if t[0] <= s[0]), len(lines))
        s.append(end)
    return lines, out


def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    p = path_of(sys.argv[1]); text = open(p).read(); lines, secs = sections(text)
    words = [w.lower() for w in sys.argv[2:]]
    if not words:
        print(f'{os.path.relpath(p, ROOT)}: {len(text)} chars, {len(secs)} sections (python3 ref.py {sys.argv[1]} <heading words>)')
        for lv, h, a, b in secs: print(f"{'  ' * (lv - 2)}{h}  [{len(chr(10).join(lines[a:b]))}]")
        return
    plain = lambda h: re.sub(r'[`*]', '', h).lower()
    hit = [s for s in secs if plain(s[1]).startswith(' '.join(words))]      # a heading that starts with the words wins
    hit = hit or [s for s in secs if all(w in plain(s[1]) for w in words)]  # else every heading containing them all
    if not hit: sys.exit(f'ref: no heading in {os.path.basename(p)} contains "{" ".join(words)}"; run `python3 ref.py {sys.argv[1]}` for the index')
    hit = [s for s in hit if not any(o is not s and o[2] < s[2] < o[3] for o in hit)]   # a parent hit already holds its children
    print('\n\n'.join('\n'.join(lines[a:b]).rstrip() for _, _, a, b in hit))


if __name__ == '__main__':
    main()
