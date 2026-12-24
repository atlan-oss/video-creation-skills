# Style system

Ten video types (the tenth, `reel`, has four exemptions from the house style). Each one fixes the story structure, tone, pace and visual language; the seed varies the look inside it
(series variation, below). Machine source of truth: `assets/layouts/styles.json` (beats, wpm, gap, allowed looks); stage
skeletons: `assets/layouts/<type>/`. Brand constants never vary and come from the brand kit (`brand.json`, `tone.md`,
`house-rules.md`): the palette (ink, primary, secondary, highlight once), one hero-gradient frame at most, the display / body /
mono faces, the logo on the intro and the wordmark on the outro, no em dashes, the banned-word list (check_brand.py, the
kit's `voice.banned`).

## Pick the type
| Request sounds like | Type | Engine |
|---|---|---|
| "explain X", "video for this section" | concept-explainer | stage |
| "frame it, then show it", "slides then a demo" | slides-then-demo | stage slides + live take, joined |
| "demo the product", "real screens", "feature in 60 s" | product-demo | live (assemble_live.py) |
| "how do I", "step by step", "set up" | tutorial | stage (or stage + live steps) |
| deck -> app -> another tool, 3-4 min | multi-surface-story | story (stitch.py) |
| "announce", "what's new", "launch" | launch | stage |
| "TikTok", "reel", "short", "vertical" | short-vertical | stage, 9:16 |
| "make it funny", "playful" | humorous-explainer | stage |
| "old way vs new way", "compare" | before-after | stage |
| "sizzle", "product teaser", "music-only", "no voiceover", "motion graphics" | reel | stage, voice-free, music-timed |

## Types at a glance
| Type | When | Length | Aspect | Tone | Opening | Built as |
|---|---|---|---|---|---|---|
| `concept-explainer` | "explain X", a doc section, a framework | 60-140 s | 16:9 | teacherly, plain | paper card, then the diagram | stage, `diagram` look |
| `slides-then-demo` | frame the idea, then prove it in the product | 2-4 min | 16:9 | teacherly, then hands-on | logo sting, paper or ink card | stage + web demo |
| `product-demo` | "demo the product", one feature, real screens | 60-120 s | 16:9 | direct, promise in 5 s | intro card, never a cold UI frame | web or desktop demo |
| `tutorial` | "how do I", set-up, step by step | 90-300 s | 16:9 | patient, exact | the finished result, or paper card | stage, or terminal for CLI tasks |
| `multi-surface-story` | deck, then app, then another tool | 3-4 min | 16:9 | one surface at a time | cold open on the end state | story |
| `launch` | "announce", "what's new" | 30-75 s | 16:9 or 1:1 | confident, understated | logo sting, ink or gradient card | stage |
| `short-vertical` | TikTok, Reels, Shorts, LinkedIn short | 20-45 s | 9:16 (4:5, 1:1) | fast, one claim | hook on frame 0, readable muted | short |
| `humorous-explainer` | "make it funny", "playful" | 45-90 s | 16:9 or 9:16 | deadpan, joke + payload | relatable pain | stage, `scenes` look |
| `before-after` | "old way vs new way" | 30-60 s | 16:9 | contrast | the old way, fast and messy | stage |
| `reel` | "sizzle", "product teaser", "music-only", "no voiceover" | 20-120 s | 16:9 | music-led, kinetic type, re-built UI, a new idea every 3-5 s | intro card (logo + claim), a turn that lands on the drop | stage, voice-free, `music.json` beats, reel kit |

**Looks inside a type** (detail below):
| Look | Use | Built with |
|---|---|---|
| `diagram`: the house look, default for concept explainers | any concept, framework, doc section or "how X works" (the look of the best-liked concept explainers) | one SVG diagram per scene from `scripts/diagram.py` (nodes, edges, pills, cylinders, tables) lit on the word that names each part; white paper, mono-face labels, thin strokes; `new_video.sh <dir> --type concept` (engine.md "Diagram look") |
| `scenes`: composed scenes with characters | humour by default; another type only when the user asks for a character | the character (buddy by default, or the brand kit's own) as narrator / guide + Chip (the agent) with a prop + one visual per frame (`assets/layouts/compose/`) |

Shorts: hook on frame 0, readable muted, one claim, something changes every 3 s, a loop outro. Humour stays brand-safe:
every joke carries a true point, the product shows in the payoff, and nothing is at a customer's, a competitor's or a
data incident's expense. Run `check_brand.py` on any external script and have whoever owns the product's messaging read it.

**Series variation comes from `--seed`**: it picks intro, outro, transition, background, layout, theme, captions, music
and voice within the type; omit it and each new video in a folder gets the next seed (`distinct.py` checks a series).

## Looks: diagram (house look) and scenes
A look is the visual language inside a type: `<html data-look>`, its scaffold template and the variant options it allows
(intersected with the type's). `styles.json` "looks" is the machine source; `brief.py` picks the type's default look unless the
request names another or `--look` is given.

| Look | Default for | What it is | Scaffold |
|---|---|---|---|
| `diagram` (the house look) | concept-explainer: any concept, framework, doc section or "how X works" | white paper ground, one inline SVG diagram per scene built with `diagram.py` (nodes, edges, pills, cylinders, tables), each part entering and lighting on the word that names it; small mono-face labels, thin strokes (2-3.5 px), eyebrow + formula or chips row, 72 px title when a scene has one, box captions. 16:9 only | `new_video.sh <dir> --type concept --look diagram` (the default for `--type concept`) |
| `film` | reel only, when asked ("film look", "tell it as a story", a persona story) | the launch-film grammar: a headline rail over a product window that stays put, a persona's story told across a desktop and the product, a cast lockup that opens and closes, an activity wall, halftone dissolves, one hard cut a film (type 10 "Film grammar"). 16:9 only | `new_video.sh <dir> --type reel --look film` |
| `plugin-launch` | reel only, when asked (a narrated launch of an assistant plugin) | a laptop, a phone and one assistant window: the problem arrives as a message, the plugin is added, asked, its answer kept. Narrated, with captions; filled from `launch.json`, no scene code. 16:9 only. [launch-film.md](launch-film.md) | `new_video.sh <dir> --type reel --look plugin-launch` |
| `scenes` | humorous-explainer only | composed scenes with characters: the character (buddy by default, or the brand kit's own) as narrator / guide (hook, hand-over, proof, closing card) and Chip as the generic agent at character size with a prop, one visual owning the frame (`assets/layouts/compose/`), seeded grounds (dots, grid, contrast), stroke captions on dark | `--type humour` (default), or `--look scenes` on another type when the user asks for a character |

Reviewers found plain diagram explainers clearer than composed character scenes for concepts, and composed scenes are kept as
an option rather than a replacement. So: a concept or framework explainer is a diagram explainer unless the user asks for a
character, humour or a different look. The diagram look fixes the series dimensions (paper intro, plain ground, left layout,
light, box captions, push/fade); its videos differ by their diagrams, not by seeded decoration. Helper module and classes:
engine.md "Diagram look".

**The character** (buddy by default: an original procedural character, `data-char="buddy"`, `assets/characters/README.md`;
a brand kit may supply its own with `brand.json` `character.script`): the default character of the `scenes` look, on cards
(`cards.py --mascot <state>`) and in shorts. It narrates, presents and guides: the hook, the hand-over of context, the
proof, the closing card. It speaks for the brand, so it never plays the agent who gets it wrong (that is Chip). Not in the
`diagram` look unless the user asks.

Intake picks `diagram` for concept and framework explainers unless the user asks for a character, humour or another
look (`--look` overrides).

## The types

### 1. Concept explainer (16:9, 60-140 s, ~150 wpm, Kokoro 1.0, pause 0.45)
- Beats: hook (stake or surprise) > model (name it, show its shape) > mechanism (one part at a time) > example (one real case) > implication + CTA.
- Tone: teacherly, plain words, second person. Voice: narrator.
- Look: `diagram` by default (Looks, above): one SVG diagram per scene from `diagram.py`, lit as named. `--look scenes` only when the user asks for a character.
- Visuals: diagram builds (`edge` draw-on, `data-on` nodes), tables lit row by row, a formula or chips row, before/after as two diagrams.
- Opening: paper card (giant tint numeral; the diagram look's only intro). Transitions: fade / push alternating (diagram look); push / wipe / rise otherwise. Outro: the wordmark card (logo + tagline + CTA line), so a concept video never ends like a humorous one.
- Music: calm-pad or minimal-piano, or none. Captions: box (house style).
- Do: one idea per scene, every element on its word, show every number with its denominator. Don't: read bullets aloud, pad past 2.5 min (split).
- Example brief: `{"type":"concept-explainer","audience":"practitioner","aspect":"16x9","platform":"youtube","title":"How a *rate limiter* decides","cta":"Read the guide"}`

### 2. Slides then demo (16:9, 2-4 min, 145 wpm)
- Beats: thesis (one claim the demo proves) > frame (2-3 parts the viewer will see) > handoff (name what we open; the browser frame zooms to full bleed) > live demo > recap + CTA.
- Tone: teacherly, then hands-on. Visuals: slide scenes (`.parts`, `.bullets`, `.kpi`), then the real product.
- Opening: sting (logo spring, then title), paper or ink card. Transition into the demo: the "section" handoff: the last slide holds the demo's first frame in a browser frame and zooms it to full bleed, so the cut is invisible.
- Build: (1) assemble the demo with no intro and `"music": null` (`assemble_live.py <dir>/demo`), it writes `out/first_frame.png`, the framed page at narration t=0 with NO captions; (2) copy it to the slides' `demo_first.png` (never a frame of the finished demo: its burned caption stacks under the slide caption); (3) `MUSIC=none build_video.sh <dir>/slides video`; (4) `stitch.py story.json` with the demo scene `"transition": "section"` (0.25 s dissolve, a chapter, one music bed). The demo's `outro` (cards.py, wordmark by default) is the closing card.
- Music: one bed across both halves (stitch.py), calm-pad or bright-pluck.
- Do: name the parts on the slide with the words the demo uses. Don't: show UI on the slides that the demo then contradicts.
- Example: `{"type":"slides-then-demo","title":"Onboarding that *finishes itself*","cta":"Try it with your team"}`

### 3. Product demo (live, 16:9, 60-120 s, 150 wpm)
- Beats: promise in 5 s > one click path (action, then outcome) > result, zoomed > one next step. live-demo.md holds the recording rules.
- Visuals: real UI, 1.5-2.2x zooms that start 0.3-0.5 s before the click, one callout under 10 words, cursor per cursor.md.
- Opening: intro card from cards.py (gradient, ink or sting); never a cold UI frame. Outro: cards.py ink / light / wordmark.
- Music: bright-pluck or calm-pad, ducked. Captions: box.
- Example: `{"type":"product-demo","title":"Split a shared bill in *three taps*"}` (no `cta`: the brand kit's `cta` is used; an empty one means no CTA line).

### 4. Tutorial / how-to (16:9, 90-300 s, ~130 wpm, Kokoro 1.0, pause 0.55; a CLI or desktop how-to is a recorded tutorial: engine live)
- Beats: outcome first > prerequisites card > numbered steps (action, then what you see) > verify > the one pitfall.
- Tone: patient, exact. Visuals: `.step` counter, commands in large type (`.term`, `data-fx="type"`), screenshots in a browser frame with one hotspot, rail layout numbers the chapters. Light or dark theme.
- Opening: cold (show the finished result) or paper card. Transitions: cut inside a step, push between steps.
- Music: none or calm-pad very low. Captions: box.

### 5. Multi-surface story (16:9, 3-4 min)
- Beats: cold open on the end state > problem > surface 1 > hand-off (copy and paste shown) > surface 2 > payoff > recap > CTA. story-demo.md holds the mechanics.
- Cards: cards.py section cards (`chapter`) name each surface; intro ink or gradient; outro wordmark.

### 6. Launch / what's new (16:9 or 1:1, 30-75 s, ~150 wpm, Kokoro 1.0, pause 0.4)
- Beats: what changed (5 words; frame 0 = the claim + the stake, brief `hook_stake`) > who it is for > **1-3 product screens,
  one claim each** (say import, rules, sharing: each its own scene, eyebrow + one-line headline + one still) > why now >
  remember + CTA.
- Tone: confident, understated, big type. Dark or contrast (primary) theme, centred, left or panel; statement + icon for who /
  why now; each screenshot in a browser frame with a gentle push to the region the voice names (<= 1.35-1.6x, engine.md "Camera"), one
  hotspot at a time.
- Product stills: crop each to the named region first with push margin ((s-1)/2 each side) and whole lines
  (`textsafe.py crop`); on 1:1 a retina still needs >= ~1.4x native on screen (2.6% UI text). A list whose rows are wider than
  the frame (names with long descriptions) cannot be pushed without cutting text: push to a header block that holds whole
  lines (title, tabs, counts) or use a `.textcard`.
- Opening: logo sting (on 1:1 with 2-3 proof pills, brief `proof`), ink card or the gradient card. Transitions: zoom / cut /
  iris. For energy (the launch openers reviewers liked do this): keep the poster still on frame
  0, then open a layer behind it with an element iris from a corner and stagger what it holds (engine.md "Element iris"); a
  corner iris at one or two scene changes; close on an ink-in line and a giant `settle` word. Calm scenes where people read. Captions: stroke (no box). Music: pulse-drive (116 BPM) or bright-pluck.
- **A product not yet public** (no product page live): every claim must be visible in the product shown (cite the screen in
  `_note`); run `check_brand.py` on the script and have the product's messaging owner read it for any external video; until
  the product page is live, set brief `"external_ok": false` and ship internally (brief.py check flags an external brief with it).

### 7. Short vertical (9:16, 20-45 s, ~160 wpm, Kokoro 1.0, pause 0.3, gap 0.6, lint hold 1.0 s)
- Beats: hook on frame 0 (pain or bold claim, readable muted) > why it hurts > the one point > proof > one CTA; the wordmark card, then the loop tail dissolves back to frame 0 (`data-loop`), so the replay is seamless.
- Tone: fast, one claim, 8-12 words a sentence. Change something on screen at least every 3 s.
- Visuals: cold open with the logo bug centred at the top of the usable frame; headlines at the house 9:16 scale (76-96 px: larger reads as over-scale), grown only to the hero size; kinetic type, strikethrough + slam; a punch-in on every line (`data-motion="kinetic"`, set by the scaffold) so something changes every 2-3 s (the lint prints `STATIC` otherwise); real product footage in a `.shot` card (square or taller, 920 px; product frames >= 45% of the frame height, aim 50-55%: a one-line ~58 px headline above a tall card cut from a narrow capture; lint `BAND` fails under 45%), cut text-safe at 2x with `clip9x16.py --size 1840x1840 --must "<text>"` into `footage/`, terminal frames as stills; when the named lines can't be whole at a legible size, the real screen plus a `.textcard` of the same words (engine.md); `.phone` only for mobile UI, `.bleed` only behind type; everything inside y 285..1520 (lint checks). A crop or push NEVER cuts text.
- Product screens (house style: a cropped or stacked screen reads worse than the normal desktop screen): ONE whole desktop screen per
  scene at the full frame width (never two stacked, never a crop blown up), the named line lit with a `.mark` band, and at
  most one calm push per scene (<= 1.45x, eased >= 1 s; lint PUSH). Text never jitters (G11).
- **Type for phones (the short-form baseline).** A short is not judged against a 16:9 explainer's type scale
  (`compare.py pair` switches any W <= H video, 9:16 / 1:1 / 4:5, to this band). Measured as OCR line height at 1080 px on the
  short side (OCR height ~ font px for the default body face at these sizes: the 64 px `--t-title` reads 56-78):
  - **Body 28-44 px** (median of the per-frame median line). Floor 28 = ~2.6% of the short side, the measured legibility floor:
    on a ~390 pt-wide phone screen 1080 px scales by ~0.36, so 28 px is ~10 pt, the smallest a terminal or SQL line still
    reads at arm's length. Ceiling 44 = 1.3x the 9:16 `--t-body` (34 px); above it body type nears the headline floor
    (~56 OCR) and reads as over-scale (critic A12). A reference short measured 31.5 (product lines 26-30, terminal ~33).
  - **Title <= 100 px** (median of each frame's tallest line): the 76-96 px headline and the 88 px hero, with OCR slack.
  - Left out of the body median: pop captions (the caption band, y > 0.72 H), card frames (<= 4 text lines: the hook card,
    a statement card, the wordmark outro) and each frame's headline lines (>= 0.8x its tallest when that is >= 52 px). They
    still count for the title row. Fill is reported, not judged (a short's composition has no 16:9 counterpart).
  - Camera, held drift, text stability and cursor rows still compare with the 16:9 baseline; the pair sheet still shows it.
- Theme: `contrast` (primary ground, white type), `dark` or `light`; the seed picks, contrast first. Pop captions in the body face, SemiBold 600, at 73 px on an ink plate.
- Captions: pop (2-4 words per pop, <= 26 characters, numbers and `emph` words in the secondary colour on an ink plate), 1.3x caption size.
- **Record narrow for vertical.** Product text recorded at desktop width can't be both whole and legible in
  a 920 px card: a 1,300-1,550 px terminal or SQL line lands at ~1.9-2.4% of the short side, and cropping it to 3% cuts it.
  Re-shoot the source narrow instead:
  - Web app: headless at **520 CSS px wide, deviceScaleFactor 2** (`explore.mjs <url> <out> steps.json
    [--frame <iframe-url-substring>] --w 520 --h 1600 --scale 2`); turn on the app's own line wrapping, if it has one, so code
    wraps inside the block. A ~395 CSS px code block then fills the card at 1.16x of its 2x pixels: ~30 px text, 2.8%. At
    760 CSS px it was 2.1%.
  - A terminal (the user's own CLI): `term_record.py` at **40 columns** (x 44 rows). 40 columns fill a 920 px card at ~33 px text (~3.1%); 46 gave 2.7-2.8%, 58 gave 2.3%,
    110 gave 1.9%. Ask for a short answer ("in under 70 words") so it fits one screen, and render the final screen at 2x for stills.
  - Cut stills with `textsafe.py cut <still> --rect x,y,w,h --out footage/x.png`: it refuses a rect that cuts a line and
    pads a tight panel (a 40-col terminal has ~23 px of air) with its own background so no line touches the card edge.
    A tall capture can scroll in its card (`.cam.tall`, engine.md) only when BOTH stops (top and bottom window) fall in
    gaps between lines; dense answers (wrapped terminal text) have none, so cut the one window from a gap to a gap and
    keep it still, lit in steps with `.mark` bands on the spoken words (measured: 4 bands in 7 s, no camera). Measured: a web
    app at 520 px @2x in a 920 px card ~2.8%; a 40-column terminal ~3.1%; review G10 0 clipped lines.
- The character as a companion beside a headline (`--cw` ~170, the headline beside it left-aligned, the row above the product card) when the short has a narrator; check BAND / CAPOVER after adding it (measured: a 190 px row pushed the card into the caption, 168 px with the row pulled up passed).
- Music: pulse-drive, playful-keys or bright-pluck. LinkedIn video: same cut at 4:5 or 1:1 (`--format`).
- Don't: open on a logo or a feature name; rely on the voice (80% watch muted); put text in the bottom 400 px.
- Example: `{"type":"short-vertical","aspect":"9x16","platform":"reels","humour":"light","subject":"<the one thing the demo shows>","title":"Your budget missed *<that number>*."}` (the CTA comes from the brand kit).

### 8. Humorous explainer (16:9 or 9:16, 45-90 s, ~150 wpm, Kokoro 1.0, pause 0.45)
- Beats: relatable pain, deadpan > escalation (one absurd but true detail) > the turn (the real cause) > the payload (fix, product on screen) > button (callback + CTA).
- Visuals: slam-in punchlines on hard cuts, an "absurd" made-up chart (no "illustrative" label on screen: synthetic data is the rule, the label only undercuts the joke), the product in the payoff. Comic timing comes from silence: raise the `gap` before the turn.
- Look: `scenes` (composed scenes with the character and Chip; Looks, above), so it never reads like a concept explainer: question card or cold open, stroke captions on dark/contrast grounds
  (on a light theme the box pill: stroke on paper reads as meme text; lint CAPS), dots or grid; layout centre, rail (a clock or a day: give scenes their own `data-n` labels) or panel; light, contrast or dark; cut / zoom / push / rise.
- Characters (assets/characters/README.md, engine.md "Characters and props"): **the character**
  (`data-char="buddy"`, or the brand kit's own) narrates and guides: it presents the hook (`attentive`, left column ~330-420 px), hands
  over the context at the turn (`working` -> `allset`, ~200 px in the connector beside the product card), presents the
  proof (`happy` on the number) and sits above the closing line. It speaks for the brand, so it is never the one who gets it wrong.
  **Chip** (`data-char="agent"`) is the agent without context, one pose per beat chosen by what the line feels:
  confident for the setup, sweat when it goes wrong, shrug for the missing context, read for the right answer,
  cheer for the payoff; props (desk, clock for the rail's times, a stack of tables) carry his situation. Each character
  has its own column or cell: never over a card (lint OVERLAP).
- Stage-only humour with a product payoff: reuse an existing capture from a sibling project's `explore/` or `raw/` folder; crop it to whole lines (never blur).
- Music: playful-keys or bright-pluck. Captions: stroke on dark grounds, box (ink pill, white body face 500-600) on light.

### 9. Before / after (16:9, 30-60 s)
- Beats: old way (fast, messy) > cost (one number) > new way (calm, same framing) > split screen delta > CTA. Wipe at the switch.

### 10. Reel: music-only product teaser (16:9, 20-120 s, 120 BPM, no voice)
Built from a study of music-led product reels: a sizzle where kinetic type and re-built product UI carry the story over an
arranged track.
- Beats in **bars** of the beat map (`music.json`, engine.md "Music-timed builds"), one idea every 3-5 s in rotating shot
  types (type card, swap headline, turn, product hero, half-written line, proof, recap ring, sign-off, logo): the **Shot
  grammar** below. Cut on sections (drop, breakdown, final hit) and on the bar; continuity from scale, pushes and wipes.
- Scaffold: `new_video.sh <dir> --type reel --title "One *emphasised* claim."` (the CTA defaults to the brand kit's `cta`;
  empty means no CTA line) writes a working,
  lint-clean 52 s reel on the shot grammar (`assets/layouts/reel/`: stage.html with the reel kit, beats.json with bars and a
  `shot` per beat, music.json); all its copy is sample copy to rewrite around brief `subject`. Build: `build_video.sh <dir> stills`,
  then `video` (voice-free automatically: beats.json `"voice": false`). The arranged bed (make_music.py `--arrange`: intro,
  drop, breakdown, outro; CC0 synthesis) is built on demand and is the only soundtrack, at -16 LUFS.
- Visuals: the UI kit (`assets/ui-kit/README.md`) with synthetic data, modelled on the real product's screens (cite them in
  `_source`); stage cursors, a named agent cursor; the mosaic ground with a glow; one contrast (primary) drop scene; the
  corner iris. No screen recordings in a reel (re-built UI only), no customer names, logos or quotes, no copied frames.
- Hold: 1.2 s settled before a scene leaves (brief `hold`).
- **No still hold > 2 s** outside the closing card (a long, empty pause is the first thing reviewers notice in a reel):
  something purposeful changes at least every 2 s, on the beat (the cursor moves to the next named thing, parts light in
  sequence, a bar grows); lint `HOLD`, measured again by review.py G7. A comparison shows each number as its own element,
  counted from 0 with a bar growing beside it (engine.md "Each number is its own element"; lint `COUNTFROM`).
- **Exemptions from the house style, type `reel` only:**
  1. **Faster camera moves**: an in-out snap of 0.4-0.7 s (default 0.6 s, `data-cam-ease="snap"`) and pushes up to ~2x,
     on re-built vector UI only (never on recordings or stills). The count cap (<= 4 moves a minute) and "never in and back
     out within 10 s" still hold.
  2. **Moving headline chips**: `data-ambient` chips drift on whole pixels around a headline; G11 skips them on a reel.
  3. **No captions when there is no voice**: `data-caps="none"`; G5 reports n/a for captions (its lint lines still fail).
  4. **Glow on light scenes**: `data-ground="... glow"`, not counted as the one hero gradient.
- **Everything else holds** for reels: the logo and the claim on frame 0 (intro card), the wordmark on the outro, no cut
  text (CUTTEXT, G10; the UI camera is text-safe), margins (PAD, OVERLAP, the cursor pill), no shimmer on body text (G11),
  no layout shift unless declared (SHIFT), no blur unless the user asks (no blurred UI wall behind quotes), the brand palette
  (the character keeps its own colours), every lint and review gate. On any other type the lint fails GLOW,
  AMBIENT and CAMFAST.
- Not built yet (study items left for later): letter assembly ("..." to a word), 60 fps output. Quote cards exist in the
  reel kit (`.rk-quote` on the faint wall) but only for real, attributed words the user supplies: never invent or attribute a quote.

#### Shot grammar (the launch reel grammar)
Learned from a professional product-launch reel (115 s, ~25 distinct moments) and proved on a pilot reel built with the kit.
What an earlier reel did wrong next to it: one product screen held 15+ s. The scaffold (`assets/layouts/reel/`, 52 s) is
built on this grammar.
- **Rhythm: a new idea every 3-5 s, on the bar.** One idea = one shot: a type card, a swap payoff, a product state, a push
  into the control in use, a proof card. Shots start on bar or half-bar refs (`bar:6.25`), sections change on the music's
  sections (drop, breakdown, final hit). Lint **RHYTHM** (reel-kit.js): fails any shot held > 6 s (the closing card 8 s) and,
  on reels of 45 s or more, fewer than 12 shots a minute (reference ~13, the pilot 18); its NOTE line prints shots a minute,
  the longest hold and the primary-ground share on every build. Shots are scenes, each `.rk-swap` payoff, and any `[data-shot]`
  (a second idea inside a scene: `<i data-shot="hero" data-shot-at="bar:14" hidden></i>`).
- **Shot types in rotation** (`data-shot` on the scene names the type; RHYTHM notes three of a kind in a row):
  | Type | What it is | Kit piece |
  |---|---|---|
  | type card | a set-up line inks in (set-up words ink, payoff words `<em>` in the primary colour), optional drifting question chips | `.rk-head` + `data-kt-fx="ink"`, `.rk-chips .chip[data-ambient]` |
  | swap headline | line 1 holds ("Now your budget"), line 2 swaps a payoff every 1-2 bars; floating UI cards light with each payoff | `.rk-swap` (a) |
  | half-written line | the head inks in, a caret blinks through the pause, the rest lands on the beat ("Different" ... "modes for different needs.") | `.rk-half` (b) |
  | turn | a question that opens a section ("And the feedback?", "Safe to install?"), on the primary ground for the big turns | `.scene.rk-turn` (f) + `.rk-half` |
  | product hero | re-built UI full-frame (an app window, 22-28 px UI text), the dart cursor using it; a snap push into the control in use is the scene's second shot | ui-kit, `.rk-app`, `.s-cursor`, `data-cam` |
  | proof | real, sourced numbers counting up (with a bar) on a faint product wall; quote cards only with real attributed words | `.rk-wall` + `.rk-stat` / `.rk-quote` (c) |
  | recap | logo centre, 6-8 payoff chips on a ring, icons orbit slowly, chips light in turn; text never rotates | `.rk-ring` (d) |
  | sign-off | a warm line before the logo + a heart that beats on the bar ("A labor of love, built with you") | `.rk-signoff` (e) |
  | logo | the wordmark on the final hit, on the primary ground | the outro card |
- **Two grounds as punctuation**: light (`rk-light`: mosaic + glow) most of the time, primary (`rk-turn`, entered by a
  corner iris, left by a cut on the bar) for the big turns and the close; ~10-20% of the runtime.
- **Transitions are motivated**: a cut on the bar between shots of one kind, a 0.3 s dissolve from type into UI, a corner iris
  into the primary ground, a snap push (0.6 s) into the control the cursor is about to use. At most ~4 camera moves a minute still holds.
- **Shot list first.** Before any markup, write `SHOTLIST.md` in the video folder: bars, time, section, shot type, on-screen
  words, source screen (one row per shot, shaped like the template below). Check it against the reference rhythm, then build.
- **Approved baseline for reels**: the nearest reel the user has approved (the first approved reel becomes the baseline).
  Every new reel runs `compare.py pair <new> <baseline>` and must not lose to it; the critic's PAIRWISE line judges against it.
- **Beyond the baseline** (the gaps a side-by-side with a professional reference still showed; do these by default):
  1. Open by building, not holding: frame 0 carries logo + claim + stake (HOOK), but the claim inks in word by word and a
     corner iris reveals the next layer within ~2 s. No still title card held 4 s.
  2. Product heroes open close on the control in use (the app pushed in at the first frame of the shot), then pull out to
     context if needed; never the whole window small with the push only in the shot's second half.
  3. Chain moves inside a shot: type, click, the result appearing, then the push; a shot is a sequence of 2-3 beats, not a
     still followed by a cut.
  4. Proof carries weight: 2-4 proof shots, real numbers or real attributed words, never one thin card.
- **Proof numbers must describe real, current use.** A count that includes archived, test or demo items overstates it
  (a pilot's account count included archived and test accounts): filter to active items or don't show the number, and
  cite the query and date in `_note`.
- **Shot-list template for 60-120 s** (120 BPM; scale sections to the length, keep 3-5 s shots):
  | Bars | Section | Shots |
  |---|---|---|
  | 1-2 | intro | hook card (logo + claim + stake on frame 0, a line inks in) |
  | 3-4 | build | type card (the situation, drifting chips) > turn on the primary ground whose payoff word lands on the drop (bar 5) |
  | 5-10 | drop | swap headline: 3-4 payoffs, 1-2 bars each |
  | 11-18 | drop | product heroes, one per payoff (2 bars each: the state, then a push into the control), a half-written type card between them |
  | 19-20 | build2 | a turn question on the primary ground |
  | 21-27 | drop2 | 2-3 more heroes / type cards (how to use it, where it runs) |
  | 28-32 | breakdown | a light turn ("And today?") > proof: 2 count-ups on the faint wall (or real quotes), 3-4 s each |
  | 33-36 | drop3 | recap ring (5 s) > warm sign-off (3 s) |
  | 37-38 | outro | logo on the primary ground on the final hit |
- **Truth rules hold**: every claim visible on a real screen (cite it in the beat's `_note`), synthetic data in the UI, proof
  numbers verified and sourced, no invented or attributed quotes, never secrets, tokens, auth / identity / admin screens or
  real people's personal data (G6).
- **Pacing inside the grammar**: everything still settles 1.2 s before its scene leaves (brief `hold`) and nothing holds still
  > 2 s (HOLD, G7): land the last element of a 2-bar scene by its bar 1.4, then light something on the beat (a badge, a
  stat card's ring, a chip, an underline `.rk-ul[data-fill]`).

#### Film grammar (the `film` look)
A professional launch film (122 s, 1080p60, music only at -18 LUFS, LRA 4) can tell a product launch as **one continuous
story** rather than a sequence of cards. Measured on that reference: **one hard cut in 122 s** (everything else is a morph, a
dissolve or a headline swap over UI that stays put), ~20 headlines (~10 a minute, each held 4-8 s with 2-3 actions under it),
light ground ~85% and primary ground ~15% (only while the story is "outside" the product, on a desktop). Use it when the
launch has a workflow a person can be shown doing; use the shot grammar above when it is a list of capabilities with no
single story. Scaffold: `new_video.sh <dir> --type reel --look film` (`assets/layouts/reel-film/`, ~37 s, every piece below in use).

- **Shape** (scale to 60-120 s by adding pillars):
  | Part | Share | What it does | Kit |
  |---|---|---|---|
  | cast open | ~10% | "Introducing" > product lockup: the hub in the middle, four corner groups (people, agents, tools, item types), then the rail names who it is for and what it holds; item cards spawn from the hub and return to it | `.rk-cast` + `.rk-rail` |
  | activity wall | ~5% | "And all their activity.": rows of real-sounding runs ("Fix the chart colours", "Using onboarding-checklist v3") scroll past the hub | `.rk-marquee` |
  | story act | ~30% | a teammate's message lands on a desktop (problem as an in-world event, not a claim) > the owner opens the app from the dock > edits the shared template (diff lines turn green) > publishes v3 (the release notes draft themselves) > replies "v3 has them" > the asker gets the result in another tool | `.rk-desk`, `.rk-toast`, `.rk-dock`, named `.s-cursor`s, ui-kit |
  | pillar montage | ~35% | one rail line per pillar ("Plan every *budget*", "Catch overspend with *alerts*", "Share a report in *one click*"), the product window under it doing that one thing; consecutive pillars share the window or the chart, so the headline changes and the picture continues | `.rk-rail` over `.rk-under`, `data-cam` pushes |
  | value turn | ~15% | a manager's message ("How much did we spend on cloud last month?") opens the cost section: usage chart, a tooltip on the tallest bar, a per-team table | `.rk-toast` (light ground) + ui-kit bars |
  | bookend | ~5% | the same cast lockup as the open, now with the product name and a one-line tagline | `.rk-cast` + `.rk-tag` |
- **Headlines are a rail, not cards.** One slot at the top centre (~56 px, two-tone: set-up words ink, the payoff noun
  `<em>` last), product below it. A line builds in phrase chunks timed to what the UI does ("Track" > "your spending" >
  "with" > *alerts* as the chart draws); the next line replaces it in the same slot (no SHIFT). Verb-first and parallel:
  "Plan every budget. Track every team. See where every dollar goes."
- **Continuity over cuts.** A pillar's picture continues from the last (same window, same chart, pushed to a new part), the
  hub logo becomes the app tile, item cards fly out of the hub and back. Budget: **one hard cut a film**, at the act
  change; section changes use `data-tr="dots"` (halftone dissolve, ~0.9 s) or a swap over a held picture.
- **People, not users.** 2-4 invented personas (first and last name, an avatar, one fixed cursor colour each:
  `data-name` / `data-color` / `data-avatar`), introduced by what they need; the same personas and the same item
  (brief `subject`, THREAD) thread every section: the template the persona fixed is the one in the activity wall, the
  suggestion and the cost table. Never a colleague's or customer's real name.
- **Turns happen in the world.** A message notification (`.rk-toast`) or a dock click starts a section, where the shot
  grammar would use a primary-ground question card. The primary ground means "outside the product" (a desktop, another tool).
- **Show the AI working**: progressive steps (ui-kit `.ui-step`: "Reading the template", "Collecting 64 runs from three
  tools", "Judging 40 runs") ending in a result card ("1 suggestion"), then the person accepts it with one click.
- **Kit pieces** (reel-kit.js (g)-(j), assets/ui-kit/README.md): `.rk-rail` / `.rk-say`, `.rk-marquee` / `.rk-mq-row` /
  `.rk-mq-mid`, `.rk-cast` / `.rk-group` / `.rk-av` / `.rk-tile` (halos light in turn after it lands, so it is never a HOLD),
  `.scene.rk-desk` / `.rk-wave` / `.rk-dock` / `.rk-dk[data-label][data-on]` / `.rk-toast`; engine `data-tr="dots"`.
- **The house style still wins; what we do not copy from the reference:**
  - Frame 0 carries logo + claim (HOOK): a lone "Introducing" first second is not copied; the rail line and the hub
    logo are both on frame 0.
  - Brand palette only: the reference coloured pillar words by object type; here every payoff is `--em` (the primary)
    unless the brand kit's `house-rules.md` says otherwise.
  - No third-party logos (AI assistants, editors or other apps as tiles in the dock and the chips) unless the user supplies
    them and OKs their use; default to generic icon tiles.
  - No text running off the frame: the reference's UI bleeds off the bottom edge; the kit keeps `.rk-under` inside the safe box.
    **Open question for the reviewer**: the activity wall's chips scroll off both side edges by design, so CUTTEXT fails the
    `activity` scene; until the reviewer rules (a brand kit's `house-rules.md` can), either accept that build failure
    knowingly or replace the wall with chips that pop in whole.
  - Safety G6 still holds: never re-build secrets, tokens, auth / identity / admin, session or per-run trace screens with real
    data. Use a usage tab, a usage chart or a summary table with synthetic data instead.
  - Captions none (no voice), 30 fps by default (`FPS=60 build_video.sh` matches the reference's 60 fps at twice the render time).

## Humour, brand-safe
- **Joke + payload.** Every laugh carries a true, technically correct point; at most one pure joke per video.
- **Relatable pain, not people.** Laugh at the situation (three different totals for one budget, the Monday meeting), never at a customer, a user's competence, a data incident, an outage, or a named competitor.
- **Product stays visible.** The payoff shows the real product; the joke never replaces the proof.
- **Understatement over slapstick.** Deadpan lines, "Very boring." as a punchline; no memes that expire, no trend audio, no sarcasm about buyers.
- **Match the buyer.** Exec or customer-facing: light at most. Internal enablement: can go bolder.
- **Check it.** If the line would embarrass us quoted out of context in a customer's team chat, cut it. The brand kit's `tone.md` sets how far humour may go.

## Endings: five templates to choose between
People want to choose an ending rather than accept one default, so there are five templates to pick between and change
later. Every template carries the wordmark and inherits the video's ground (light, ink, primary). `scripts/endings.py <dir> --sheet`
renders all five with this video's own title, CTA, stake, aspect and theme into `out/endings_sheet.png` (one still each in
`out/endings/`), changing nothing else; launch and reel videos offer the sheet at the review step by default.
`endings.py <dir> --pick <name>` sets brief `variant.outro` (and `wm`); `--apply` also swaps the outro section in
`stage.html` (or `cards.json` for the diagram look); then rebuild. The CTA is the brief's `cta`, which defaults to the
brand kit's `cta`; when both are empty the templates show no CTA line.

| Template | `variant.outro` | What the viewer sees | Brief fields it reads |
|---|---|---|---|
| `wordmark` | `wordmark` + `wm: center` | the large centred wordmark, tagline (verbatim), CTA | `cta` |
| `made-with` | `madewith` | the ask, the wordmark, then a "Made with ..." meta line in an outlined button; the line appears only when the user gives `made_with` (never this plugin or Claude by default) | `cta`, `made_with` |
| `loop` | `loop` | the hook frame again: title and stake, small wordmark (a short loops cleanly) | `title`, `hook_stake`, `cta` |
| `try` | `try` | the CTA and one example request in a prompt box ("Try: ...") | `cta`, `example` (else the first quoted request in the script) |
| `recap` | `recap` | a wall of the video's own scenes (footage clips, else beat captions) that dims and settles into the wordmark | `cta`, `footage/` |

The seeded outros (ink, light, pill, wordmark split / button) remain for series variation; the templates are what a person
picks between. One hero gradient still holds: `pill` never follows a gradient intro.

## Series variation (why consecutive videos look different)
`brief.py` resolves a seed into one option per dimension, inside the style's allowed list:
| Dimension | Options |
|---|---|
| intro card | gradient, ink, paper, question, sting, cold (every one shows the logo) |
| outro card | wordmark for every type (large centred wordmark, tagline verbatim, CTA, optional closing line `.pre`); ink, light, pill remain for a style that opts in; shorts add the loop tail |
| signature transition | push, wipe, rise, zoom, iris, cut (alternates with fade) |
| background | plain, grid, dots, frame (corner ticks), rule |
| layout | left, center, rail (numbered chapters), panel (content on a card) |
| theme | light, dark, contrast (the primary-colour ground; shorts) |
| captions | box (house), stroke (the standard), pop (shorts), none |
| music bed | calm-pad, bright-pluck, pulse-drive, playful-keys, minimal-piano, none |
| voice | rotates through the style's Kokoro voices; ElevenLabs preset from the style |
Index = (seed x prime) mod n per dimension, so seed N and N+1 differ on every dimension that has more than one option. Rule
enforced: gradient intro and pill outro never together (one gradient frame).

**Distinctness check.** `scripts/distinct.py <dir> <dir> ...` compares every pair of videos on the look (8 dimensions from
the briefs), on the pixels (palette of the content pixels only, so a shared dark ground is not a match, + where the ink sits,
12 frames) and on the structure (scene sequence of components from stage.html). ALIKE = fewer than 3 look dimensions differ,
or pixels > 0.80 AND structure > 0.6. `new_video.sh` prints the look distance to the nearest sibling. Measured: two dark
1:1 launches scored 0.85 on pixels but 0.37 on structure: distinct (they were flagged on pixels alone before structure counted).

## Music and SFX
- Beds (cached in `~/.cache/video-creation-skills/music/`, made on first use) are synthesised by `scripts/make_music.py` (no samples, no downloads; self-generated, CC0): calm-pad 88 BPM, bright-pluck 108, pulse-drive 116, playful-keys 104, minimal-piano 80; ~45 s seamless loops mastered to -20 LUFS. The default mood comes from the brand kit (`audio.music_mood`).
- Anything else must be licensed for the use (a stock-music licence the user holds). Never download music from the web.
- `music_bed.py` mixes the brief's bed under the voice: -11 dB, sidechain-ducked (attack 40 ms, release 500 ms), fade in 1 s, out 1.5 s; the finished mix is re-measured and set to -16 LUFS with a true-peak limiter where needed (TP <= -1.5). `MUSIC=none` skips it.
- SFX (synthesised on first use into `~/.cache/video-creation-skills/sfx/`): click 12-14 dB under the voice, synced to real clicks; whoosh 14-18 dB under, only on section transitions, never on every scene.

## Landing-page and sign-up videos
- **Landing-page video = launch reel** (type launch/reel): for a page's video slot, default to a music-only reel at the
  slot's length (pages autoplay muted); every line comes from the page's own copy; ask for the page when it isn't given.
  Copy written from scratch reads off-message next to the page it sits on.
- **Sign-up structure**: hook > method > product on re-built real screens > proof > ONE scene that sells the offer (what,
  when, with whom, its steps) > ONE closing card that merges the sign-off and the logo and uses the page's own CTA text. A
  sign-up video that never sells the offer itself leaves the viewer with nothing to sign up for.

A brand kit's `house-rules.md` wins over anything in this file; rules promoted after a review round land there
(house-style.md has the default craft rules).
