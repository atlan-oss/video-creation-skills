#!/usr/bin/env python3
"""Generates stage.html for a diagram-look explainer (the house look). Edit THIS file, not
stage.html, then run:  python3 gen_stage.py
One scene per beat (or beats="b3,b4"): an eyebrow, an optional formula / chips row, and ONE diagram 1728 x 640 units wide.
Every element enters on the word that names it (at='<line>@<word>'); data-on lights it when the voice comes back to it.
Helpers: engine/diagram.py (node, cyl, edge, pill, tag, panel, frame, table, eq, chips, scene, svg); classes: engine/diagram.css.
Each scene picks ONE diagram look by its scenario, scene(..., look=) = beats.json "dlook" (references/engine.md "Choosing a
diagram look"): boxes (these starters: entities and relations) · annotated (annotate_question, leader, annotation,
bignum_step, annotated_chain, ruled_list: the numbers are the story) · product (pcard_*: the product answers or acts) ·
shapes (tree, disc, tile, slot, doc_page, scale_dots, unit_stack, unit_field, cylinder, ring: a physical metaphor).
The intro and outro cards (logo, wordmark) and the <html> look attributes come from cards.json (written by new_video.sh).
Project-only CSS goes in stage.css (inlined). Alternate scene transitions fade / push."""
import sys; sys.dont_write_bytecode = True; sys.path.insert(0, 'engine')
from diagram import *

S = []

# ---------------------------------------------------------------- model: name the idea, show its shape
I, i_ = node(250, 300, 360, 130, 'Input', at='model_0@input')
C, c_ = node(864, 300, 380, 130, 'Context', 'c hot', at='model_0@context', on='model_1@context')
N, n_ = node(1478, 300, 360, 130, 'Answer', 'big', at='model_0@answer')
b = i_ + c_ + n_
b += edge(I, C, 'model_0@context', 'feeds', 'acc') + edge(C, N, 'model_0@answer', 'shapes', 'acc')
b += tag(250, 180, 'PART 1', 'trip', 'middle', at='model_0@three') + tag(864, 180, 'PART 2', 'trip', 'middle', at='model_0@three', d=0.15)
b += tag(1478, 180, 'PART 3', 'trip', 'middle', at='model_0@three', d=0.3)
b += pill(864, 470, 'the part that changes the answer', 'warn', at='model_1@changes')
top = eq(('Answer', 'k', dict(at='model_0@three')), ('=', 'op', dict(at='model_0@input')), ('input', 'c', dict(at='model_0@input')),
         ('+', 'op', dict(at='model_0@context')), ('context', 'c', dict(at='model_0@context')))
S.append(scene('model', 'fade', 'The idea', svg(b), top, look='boxes'))

# ---------------------------------------------------------------- mechanism: one part at a time
W1, w1 = cyl(170, 320, 240, 220, 'Your data', sub='tables', at='mechanism_0')
P1, p1 = node(620, 320, 300, 110, 'First part', 'g', sub='what it does', at='mechanism_0@first')
P2, p2 = node(1080, 320, 320, 110, 'Key part', 'c hot', sub='most miss it', at='mechanism_1@second', on='mechanism_1@miss')
P3, p3 = node(1530, 320, 300, 110, 'Result', 'dat', sub='what comes out', at='mechanism_2@third')
b = w1 + p1 + p2 + p3
b += edge(W1, P1, 'mechanism_0@first', None, 'ink') + edge(P1, P2, 'mechanism_1@second', None, 'acc') + edge(P2, P3, 'mechanism_2@out', None, 'ok')
b += frame(910, 230, 340, 180, at='mechanism_1@miss') + pill(1080, 440, 'most people miss this', 'acc', at='mechanism_1@miss')
S.append(scene('mechanism', 'push', 'How it works', svg(b), look='boxes'))

# ---------------------------------------------------------------- example: one real case, without vs with
b = table(40, 150, 'gold.orders', ['id', 'region', 'net'], [['O-41', 'EMEA', '1,200'], ['O-42', 'AMER', '3,450'], ['O-43', 'EMEA', '980']],
          [140, 200, 180], hi=1, hi_at='example_0@with#2', at='example_0')
X, x_ = node(1180, 170, 560, 110, 'Without: the answer drifts', 'stopn', fs=28, at='example_0@without')
Y, y_ = node(1180, 450, 560, 110, 'With: the answer holds', 'dat', fs=28, at='example_0@with#2')
b += x_ + y_ + edge((570, 250), X, 'example_0@without', None, 'stop', dash=True) + edge((570, 250), Y, 'example_0@with#2', None, 'ok')
b += pill(1180, 260, '3 runs · 3 numbers', 'stop', at='example_0@drifts') + pill(1180, 540, 'same number every time', 'ok', at='example_0@holds')
S.append(scene('example', 'fade', 'A real case', svg(b), look='boxes'))

write_page(S, 'Diagram explainer', header=('Publication name', 'Video title'))
