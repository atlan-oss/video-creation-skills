# Craft rules (why each matters)

Distilled from HeyGen HyperFrames' faceless-explainer guidance and from review rounds on real videos.

## Script
- **Write for the ear.** Readers can re-read; listeners can't. Contractions, 6-20 words per sentence, one idea per
  sentence, numbers phrased as spoken ("about eighty-one", not "80.8%"). Captions can carry the exact figure.
- **Structure from the teaching, not the source order.** Pick one arc: concept (name it, reveal the mechanism, land the
  implication), process (3-6 steps), list (rule of three or the source's own count), or story (setup, tension, turn, lesson).
- **Hook in the first 3-5 seconds**: a contrast, a stake, a count ("Eight rules. Five gates. One domain."), or the failure.
  When the story has a number or a stake, **frame 0 shows it** (brief `hook_stake`; the scaffold puts it under the title and
  the lint fails `HOOK` without it). Critic Hook 5 needs it.
- **Every claim traces to the source page.** Put the source in beats.json `_note`. No new numbers; keep the source's caveats
  (median vs best, "measured on another model"). If the source changes wording, the video follows it.
- **Phrase each line so visuals can land on a word.** The noun the screen shows should be a word in the line.
- **One example thread.** Pick the one concrete example the product scenes show (brief `subject`: the budget, the command, the
  onboarding step or the question) before writing the hook, then write the hook, the problem and the proof about that same thing. A hook about
  monthly spending over a demo that shows savings goals breaks the story: reviewers notice at once that the opening and
  the example disagree. Example titles in this skill and the templates' sample copy are placeholders: never carry their subject over.
  check_story THREAD (hard on a video render) fails when the hook or the later scenes never name the subject; the critic's
  Story row checks the problem beat's examples too (the lint can't tell "rent" belongs to monthly spending).

## Screen
- **Numbers on screen, not only in the voice.** Most people watch muted; a spoken number can't be checked. Show the denominator.
- **Each frame keeps developing.** Reveal elements as the voice names them; push finished items back (`data-dim`). A frame
  that is complete in its first second and then sits there reads as a slide, not a video.
- **Hold before you leave.** Everything needs ~1.6 s settled on screen before the scene goes. The lint enforces it;
  reviewers describe violations as "something got cut".
- **Entrances on everything, two transition types, alternate them.** Pop-ins with no motion look broken; jump cuts look unintended.
- **Layered depth.** A faint `.bgword` or a large background numeral avoids the flat web-page look. Drop it where it
  collides with dense text.
- **Use the source's own figures** where they exist (inline the SVG and light its nodes with `data-on`), so video and page match.
- **Video sizes, not web sizes.** 22 px minimum body, 60-80 px headlines, one focal element per moment.

## Length
One section ≈ 60-140 s. Past ~2.5 min, split into two videos rather than speeding up.

## Writing rules for `say` (house rules)
- Write for the ear, not the eye. Contractions, short sentences, most under 20 words.
- Explain concepts the way you'd say them out loud. An occasional rhetorical question or transition ("So why does this matter?").
- Never read out bullet points, tables or code. Say what they mean; the stage shows them.
- Spell out symbols and units as spoken ("three point nine cents", "S Q L"). Keep every acronym and product term and how it's said in the brand kit's `voice.pronunciations` (or a `pronunciations.md` in the project), and follow it in every `say`.
- Use commas and ellipses for natural pauses. Start a new line (or beat) between ideas.
- Target ~140-160 spoken words a minute over a beat (lines read ~150 at Kokoro 1.0; the per-type `"pause"` after each line
  and `gap` after a beat set the pace, never `tts_speed`). Put the estimated runtime at the top of beats.json as `"_runtime": "m:ss (N words at 150 wpm)"`.
- Captions (`cap`) keep the same words, with exact numbers and written acronyms.

## Triggers and audio (lessons)
- Triggers match the *spoken* word in `say`: `@sequel`, not `@sql`. `check_refs.py` lists every miss.
- Trigger late elements on an earlier word; the last word of a beat leaves < 1.6 s and fails lint.
- eleven_v4 with next_text can start the next beat's first syllable at a clip's end ("half-spoken word"). mux.py
  `tail_cut` trims it and logs `trimmed stray tail`; re-voiced clips can come back with it, so the trim always runs.

## Composition (design pass)
- **Restraint** (reviewers found over-scaled rounds less classy and "zoomed in" next to calmer earlier ones): the house type
  scale, calm whitespace (content ~45-60% of the safe box), cards sized to their content, thin line icons, at most one
  restrained visual where it carries meaning. A calm statement scene is fine (FOCAL is a NOTE); only a truly empty scene
  fails (SPARSE: < 20% of the safe box, or a headline alone). Never blow a block up to fill.
- **Nothing jumps**: reserve every element's final layout from the scene's start (lint SHIFT).
- **Headline first**: the headline enters with its scene, before the voice starts the line; kinetic type completes ahead
  of the voice. The voice explains what the viewer already sees.
- **Captions carry the voice, not the headline**: blocks that repeat on-screen words are hidden automatically.
- **Product screens need a push**: a screenshot the voice talks about gets a gentle `data-cam` push to the named region (<= 1.35-1.6x; restraint);
  held screenshots hold still (a drift makes their text swim; engine.md "Text never jitters"). Plan it at crop time: leave (s-1)/2 of margin around the region (1.4x -> 20% each side),
  and on 1:1 / 9:16 a retina capture needs >= ~1.4x of native on screen for 2.6% UI text (`NOTE CAM` prints the estimate).
- **Margin: nothing touches or overlaps** (touching edges read as a layout bug). Cards keep 27 px (2.5% of the short side at 1080p) between
  their edge and their content, pills 0.6 em on the sides, siblings >= 8 px apart; a screenshot in a card keeps its own
  text 27 px from the card edge (cut it with air); a character or illustration never overlaps a card. A deliberate
  overlay says so (`data-layer`). Lint `PAD` / `OVERLAP`, review G5.
- **Illustrations carry the joke**: in humour and story scenes, show the situation with the character's pose and a prop
  (a sweating character beside "Still wrong.", the character reading the right answer off the card a colleague hands it),
  not a text box describing it.
- **A crop or a push never cuts through text** (a cut line is the first thing reviewers notice). Every edge of a
  product frame sits between lines, never through a word: crops snap to whitespace (`clip9x16.py`, `textsafe.py crop`), the
  camera frames between lines (engine), the lint fails `CUTTEXT`. If the named lines can't be whole at a legible size, show
  the real screen, then the same words in a labelled `.textcard`; never a mid-word crop.

## Look and series
- **Pick the type before the look.** The type (references/styles.md) fixes the beats, pace and visual language; the seed varies
  the look inside it. Never reuse one intro card for every video: `new_video.sh` picks it from the seed.
- **Frame 0 is the poster and the autoplay frame.** The first scene renders at frame 0; put the hook there (`data-at="hook"`)
  for shorts and social, and the logo on it for everything.
- **One primary layout and one signature transition per video**, alternating with fade. Hard cut inside a thought; push, wipe
  or rise between sections; zoom or iris for launches; rise or cut for vertical.
- **Change something every 3 s on shorts**, every 5-8 s on explainers (a word lighting, a node, a camera move).
- **Kinetic type for statements, diagrams for mechanisms, device frames for product.** Kinetic type fails whenever there is
  something to show; then show it.
- **Callouts under 10 words, one hotspot at a time.**
- **Vertical is a rebuild, not a crop**: 9:16 stages stack splits, enlarge chips and keep text inside y 285..1520; product
  fills the frame (square `.shot` cards, two stacked panels, or screen + text card), never a thin middle band.
- **Humour = joke + payload** (styles.md "Humour, brand-safe"); comic timing is a longer `gap` before the turn.

## House style: the baseline
A small set of liked videos (two calm concept explainers and a few product demos at normal desktop scale) set the minimum
quality. A later round that enlarged the type and the screens was judged clearly worse: reviewers wanted the normal
desktop screen, and bigger fonts and images hurt the experience. Those liked videos ARE the house style; the table records
the regression so it is not repeated. Measured with `python3 $SK/compare.py measure` (1080p-equivalent px; OCR box heights run ~0.85x the
CSS font size):

| Parameter | Baseline (liked) | Round 2 (regressed) | Default now |
|---|---|---|---|
| App capture | 1280x660 CSS @2 (the liked web-app demos); desktop 1280x800 @2 | 880x454 @3 (browser-zoom look) | `record_headless` 1280x660 @2 |
| Terminal | ~110 columns, normal font (the liked CLI demo) | 78-90 columns (A3 body OCR 36 px vs 22) | `term_record` 110x32 |
| Demo UI text on screen | title OCR 34-41 px, body 21-28 px | 64 / 42 px (A1) | as baseline: never enlarged |
| Stage scene title | OCR 41-61 px (CSS ~48-72 px) | OCR 62-111 px | `--t-title` 64 px (16:9) |
| Stage body | OCR ~22 px | OCR 35-50 px | `--t-body` 32 px |
| Text lines per frame (stage) | 7-10 | 6-8 | (density follows) |
| Captions | ~34-39 px pill | 36-42 px | 38 px (house rule) |
| Camera (demos) | 0-4.6 moves/min, max 1.46x, 1 s moves, holds 9-80 s | pushes to 1.9-2.2x on stills | auto camera <= 1.45x, no legibility-forced push |
| Camera (stage, terminal) | none | text-safe pushes, drifts | none by default; a held framing holds |
| Cuts per minute | 1.8-4.2 | 3.6-13.7 | one thing at a time |
| Text stability (G11) | demos 0 unstable; old stage videos 176-524 (the old .kb drift) | 16-67 | 0 (no drift on text) |

Rules that follow from it:
- **Normal desktop screen.** Record apps at 1280x660 CSS @2 and show the whole screen in its frame at the frame's width.
  Never crop-and-enlarge a screen to make it legible; point at the named thing instead (spotlight, highlight, the cursor,
  or one calm push <= 1.45x at the baseline's rate). Shorts show the real screen too, then at most one calm push.
- **Editorial stage layouts.** Eyebrow + ~64 px title + one thin-line diagram or one screen, generous whitespace, the
  content where it reads naturally (often top-left aligned). Nothing grows to fill; the engine only shrinks to fit.
- **Diagrams: proximity, one focus, attached chips.** Concept diagrams use the design system in engine.md "Diagram look >
  Design system": sizes s/m/l, siblings a sibling gap apart and linked boxes one rank apart (arrows short by
  construction), the drawing composed with `svg(fit='center')` instead of spread to fill, chips attached to their nodes,
  one `focus` node with the rest `quiet`, colour by the semantics table. Lints DIAGRAM-FILL, NODE-SIZE, ORPHAN-CHIP, EDGE.
- **Pick the diagram look by the scenario, one per scene** (one look for every scene flattens the story): product
  cards when the product answers or acts, shapes for a physical metaphor (a fork, a spread on one
  scale, many grouping into few, an empty slot, a loop), annotated when the numbers are the story or a question is
  unpacked, boxes for entities and relations. Record it in beats.json `dlook` + `dlook_why`. engine.md "Diagram looks" and
  "Choosing a diagram look".
- **Keep the robustness underneath:** no cut text, margins, no layout shift, zero shimmer, no magenta, calm camera, no
  permission prompts, continuity, cards on the video's ground, nothing labelled "illustrative".
- **Pairwise bar:** every video is compared with its nearest baseline (`compare.py pair`, review.md "Pairwise baseline")
  and must be at least as good on look, motion / zoom, cursor and text stability.
