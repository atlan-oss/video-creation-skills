# Stage engine reference (v2)

`stage.html` is a page sized by its format. `engine.js` draws any frame as a pure function of time: the renderer calls
`window.setup(timeline)` once, then `window.render(t)` per frame and screenshots it. Never use CSS transitions/animations,
`requestAnimationFrame`, `Date`, timers or `Math.random()`; they break frame accuracy. Each project has its own engine copy
in `<video>/engine/` (engine.js, base.css, bundle.css, brand.css, character.js), written by `new_video.sh`; patching one never
touches another. `bundle.css` and `brand.css` come from the brand kit (`brand.py bundle <kit> <video>`): `bundle.css` carries
the three brand faces and both logos as data URIs, `brand.css` the colour tokens (it loads after base.css). Renders are
offline and identical everywhere; with no kit, base.css's neutral defaults apply.

## Formats
`html[data-fmt]` comes from `?fmt=` (render.mjs passes it; build_video.sh / final_sheet.sh read `brief.json` aspect, or
`FMT=`). base.css switches the type scale, paddings, caption band and logo slot per format:
| fmt | size | safe box (lint) | title / body / caption | notes |
|---|---|---|---|---|
| 16x9 | 1920x1080 | 80..1840 x 80..1000 | 112 / 56 / 38 (house box); hero 160, kpi 260 | logo slot bottom-right, 60 px inset, 48 px high |
| 9x16 | 1080x1920 | 80..1000 x 285..1520 | hero 176 / title 128 / body 60 / caption 56 (pop 73) | type ~2x the old scale (round 2: text sat in a thin band of an empty frame); headlines `data-fit-grow` to the safe width; captions sit on y 1500; logo slot centred above the 400 px bottom-clear zone; header/progress hidden |
| 1x1 | 1080x1080 | 60..1020 | 88 / 50 / 44; hero 120 | logo 48 px inset, 42 px high |
| 4x5 | 1080x1350 | 60..1020 x 80..1270 | 88 / 50 / 44 | LinkedIn feed |
Use the CSS vars (`--t-hero --t-title --t-body --t-label --t-eyebrow --t-kpi --t-cap --sx --st --sb`) rather than px, and one
stage renders in every format. Override per format with `html[data-fmt="9x16"] .x{...}`.

**Auto-fill (design pass).** After fonts load, the engine grows each content scene's `.kb` with CSS `zoom` (text re-wraps,
nothing overflows) until its ink box reaches ~66% of the safe height, up to 1.6x; content that overflows is shrunk (to 0.6x).
Scene attributes: `data-k="1.2"` fixes the factor, `data-k="off"` skips, `data-k-max`, `data-fill-h` (target share).
Cards (`.vcard`) and the slides-then-demo handoff are left alone. **Product scenes never grow** (a scene holding `.browser`,
`.shot`, `.phone` or a camera layer): the zoom would multiply with the camera push (in testing, a 3.0x key x 1.6 auto-fill read as
~5x and overshot the safe box). They still shrink if they overflow; `data-k-max` overrides.

## Look attributes on `<html>` (set by the scaffold from the seed)
`data-look` diagram|scenes (styles.md "Looks"; `diagram` restores the white paper ground, grey panels, the positive colour for ok, 72 px / 700 titles and the display-font chips row of the house look, and covers the header band on its cards) · `data-theme` light|dark|contrast (primary ground, white type, secondary emphasis: shorts) · `data-motion="kinetic"` (shorts: a punch-in on every line, so something changes every 2-3 s; the lint prints `STATIC a-b s` for any longer still stretch) · `data-bgx` plain|grid|dots|frame|rule · `data-layout` left|center|rail|panel · `data-caps`
box|stroke|pop|none · `data-tr` the signature transition (scenes without `data-tr` alternate fade and this) · `data-loop="1"` (shorts, set by the scaffold): over the last 0.3-0.6 s the first scene dissolves back exactly as it was at frame 0, so a platform replay is seamless.

## Rail labels
`html[data-layout="rail"]` numbers content scenes 01, 02, ...; a scene's own `data-n` (a clock time, a step name) is kept.

## Timing refs
- `b2_1` start of line 1 of beat b2 (0-indexed) · `b2_1@eighty` first word starting with "eighty" · `b2_1@with#2` its second
  occurrence · `b2` a beat's start · `hook` already on screen at frame 0 · `2.5` absolute seconds · `end` video end.
- Offsets: `data-d` (for data-at), `data-gd` grow, `data-od` on, `data-dd` dim, `data-cd` count, `data-ud` until, `data-fd`
  fill, `data-wd` draw, `data-ktd` kinetic, `data-vd` video.
- Music refs (a `music.json` beat map in the video folder; "Music-timed builds" below): `bar:5` start of bar 5 (1-based,
  fractions allowed: `bar:4.5`), `beat:9`, `sec:drop` a section's start, `sec:drop$` its end. Usable wherever a word ref is
  (data-at, data-kt, data-cam and data-path keys, data-count...). In a voice-free timeline `b2_0` means beat b2's start.
- `check_refs.py` lists every broken ref and warns when a short token also matches a later word (use a longer token or `#n`).

## Scenes and transitions
`section.scene[data-beats="b1,b2"]` is visible across its beats. The first scene is on screen at frame 0 (no fade-in), so
frame 0 can carry the hook (shorts, posters, autoplay). One synchronized transition per boundary, typed by the incoming
scene's `data-tr`: `fade`, `push`, `rise` (vertical-friendly), `zoom`, `wipe` (clip reveal, outgoing clipped in step),
`iris`, `dots` (halftone dissolve: the incoming scene grows through a dot screen while a solid edge sweeps across; `data-tr-cell` px, `data-tr-origin` side; use ~0.9 s at section changes), `cut`. `data-trd` sets its length (default 0.45 s). Window: 0.3 s before the beat starts; an `iris` (it eases in, slow at first) starts its whole length + 0.15 s early and a `dots` its whole length early, so it is complete before the first word (a late wipe reads as if the voice had been moved). `.kb` holds still (no scene push-in);
`.bgword` a huge faint static word.

## Music-timed builds (no voice)
For a music-led video (the `reel` type) the music, not a voice, sets the clock (from a study of music-led product
reels).
- `<dir>/music.json`: `{"bpm":120,"offset":0,"beats_per_bar":4,"mood":"pulse-drive","sections":[{"name":"intro","bars":2},
  {"name":"drop","bars":6},{"name":"breakdown","bars":2},{"name":"outro","bars":3}],"bed":"music/arranged.m4a"}`.
  `python3 $SK/beatmap.py show <dir>` prints each section's bars and seconds.
- `beats.json` with `"voice": false`: each beat has `"bars"` (or `"dur"` seconds) and `"lines": []`; the beats' bars add up
  to the sections' bars. `zsh $SK/build_video.sh <dir> video` (or `--no-voice` on any stage video) skips voice.py, writes the
  timeline from the bars (`timeline.py --no-voice`), renders, muxes a silent track and lays the arranged bed in as the only
  soundtrack at -16 LUFS (`music_bed.py`, which builds the bed on demand with `make_music.py --arrange`). No captions
  (`data-caps="none"`; G5 n/a). Card refs such as `close_0` resolve to the beat start.
- A voiced video can carry a `music.json` too: bar refs then work in its stage, and sections with `"at": "<beat or line
  ref>"` are fitted to the narration (`beatmap.py align`: tempo within +-5%, bars between anchors; build_video.sh runs it)
  so the drop lands on the beat it names; the bed is ducked under the voice as usual.
- Cut on sections, not on every beat (the reel study: section changes on the drop, breakdown and final hit; motion onsets only
  loosely on the beat). Typical 120 BPM plan: intro 2 bars, drop 6, breakdown 2, outro 3 = 26 s.

## Motion graphics (from the reel study)
All pure functions of t; whole-pixel motion; every piece is lint-measured like any other element.
- **Word ink-in**: `data-kt-fx="ink"` on a `data-kt` element: each word appears in place at 35% in the emphasis colour and
  darkens to its own colour (~0.4 s); the layout is reserved from the start (no re-centring, SHIFT clean). With a spoken
  line the words follow the voice; with any other ref (bar:, seconds, a beat) one word per `data-kt-step` (seconds, or
  beats with a `b` suffix: `"0.5b"` = an eighth note at the map's tempo; default 0.22 s).
- **Giant word settles into its slot**: `data-fx="settle"` (+ `data-at`, `data-settle-scale` 3, `data-dur` 0.6): the word
  starts at the frame centre at scale s and eases (in-out) into its place in the headline; translation on whole pixels,
  the scale lands on exactly 1.
- **Corner iris**: `data-tr="iris" data-tr-origin="86% 80%"` on the incoming scene: a circle wipe from that point, eased
  in, its radius reaching the farthest corner. Without the origin the centred iris is unchanged.
- **Element iris** (launch intros): `data-at="0.3" data-fx="iris" data-fx-origin="86% 80%" data-dur="0.8"` on any
  element: the same eased-in circle wipe inside the element's own box (origin in % of the box). Use it to open a layer while
  the poster stays still: a launch hook keeps logo, title and stake on frame 0 (HOOK) and irises its wall of tiles in
  from the corner, each tile popping (`data-fx="pop"`, absolute `data-at`) as the front reaches it. Nothing moves, so G11 holds.
- **Montage**: a run of items replaced in turn on their words (a type reel: each finished video
  large for ~1-1.5 s with its label) marks each item `data-montage` and lands it with `data-lead="0"` (on the word, not the
  caption block). The 1.6 s hold does not apply to the items; it applies to the settled frame after them (a labelled grid of
  every item), which must hold >= 1.6 s. Lint `MONTAGE`: an item under 0.6 s, or no settled frame after the last item. The settled frame may also be an overlay that
  enters after the montage starts and covers its last item (e.g. a wall of tiles irises in over the last hit and
  holds 4 s); it must hold >= 1.6 s past the last item.
- **Ink-in on a scene headline** completes before HEAD's limit only when a visual enters with the scene (HEAD counts the
  headline as shown at its last word + 0.35 s): time it from the beat (`data-kt="explain" data-ktd="-0.25" data-kt-step="0.14"`)
  and keep it on scenes whose first visual enters on the first line; frame-0 titles never ink in (the poster rule).
- **Grounds**: `data-ground="mosaic glow"` on a scene (or `<html data-bgx="mosaic">` for every content scene): `mosaic` =
  square tiles from a seeded hash (light: a faint primary-tinted grid with a few tiles breathing; dark / contrast scenes: twinkling
  tiles, brighter toward the bottom), `glow` = a soft primary + secondary glow along the bottom third. A `.dark` / `.contrast`
  scene paints its own ground, so a primary-ground drop scene can sit inside a light video. Glow is reel-only (lint GLOW elsewhere).
- **Stage cursor**: `<div class="s-cursor" data-path='[["bar:4.6",1640,1010],["bar:4.95",700,218,"click"],...]'>` as a
  direct child of the scene (stage px) or of a camera layer (layer px: it rides and scales with the push). Each key is an
  arrival (a `click` / `down` key arrives 0.3 s early and dwells); moves, arrow, shadow, press and click pulse are the ONE
  cursor spec shared with the web and desktop takes ([cursor.md](cursor.md)), 35 px of a 1080 frame.
  `click` = press (0.86, 0.14 s) + the soft primary-colour pulse; `down` ... `up` = a held press that drags `data-drag="#knob"` (whole pixels).
  `data-at` / `data-until` bound it. Named agent cursor: `data-name="Scout" data-color="secondary|primary|highlight|ink"
  data-avatar="S"`: the arrow in that brand colour and a name pill that flips left / up to stay in the safe box. The
  cursor is a declared overlay (OVERLAP skips it); its pill must sit >= 8 px inside or clear of every box at each rest
  (lint OVERLAP "cursor pill"). Review G3 counts its keys as causes.
- **UI kit**: `data-spin` / `data-done` (a status icon: spinner, then a drawn check), `data-caret` on a typed field (blinks
  while idle, solid while typing, gone at `data-caret-until`) and the `.ui-*` components: `assets/ui-kit/README.md`. A
  `data-cam` layer holding DOM text (no screenshot) is text-safe like an OCR'd still.
- **Ambient chips** (reel only, an approved exemption): `data-ambient="drift|orbit"` (`data-amp` px, `data-period` s) keeps a
  chip moving on whole pixels; excluded from G11 on a reel; the lint fails AMBIENT on any other type.
- **Snap camera** (reel only, approved exemption): on `data-style="reel"` camera keys ease in-out over 0.6 s and lead their ref by
  0.15 s; `data-cam-ease="snap"` elsewhere fails CAMFAST. Other types keep the 1.6 s cubic move.

## Reading order (design pass)
- An element triggered on the exact start of its scene's first line (`data-at="b2_0"`, no word, no `data-d`) enters WITH the
  scene (0.3 s before the voice), so a scene never opens on a lone eyebrow. Trigger headlines that way; later words are for
  the parts the voice reveals.
- Kinetic type (`data-kt`) leads the voice: word i enters at `T0 - 0.3 + 0.55 x (spoken_i - T0)` (`data-kt-pace`), so the
  headline is complete by ~55% of its line and every word is on screen before it is spoken.
- Word-triggered visuals lead their word: an `@word` ref on `data-at` starts its entrance one entrance-length early (<= 0.45 s),
  `data-count` / `data-grow` / `data-fill` 0.8 s, `data-draw` 0.6 s, `data-on` 0.3 s, so the thing is settled when the
  voice names it. `data-lead="0"` on an element (or `<html>`) restores on-the-word timing.
- No empty placeholders (empty boxes waiting on screen look broken): nothing auto-ghosts any more; every card, step
  and part appears whole on its trigger. Compose the incoming frame instead: let early parts enter with the scene, place
  later parts absolutely so nothing shifts, or keep the scene centred on what is already there (lint EARLY). `data-ghost`
  still works for a deliberate dimmed preview, but never on an empty box (text stays transparent until its trigger,
  `.ghosting` in base.css).
- Count-ups never hold their start value on screen: before its word a `data-count` slot is blank (layout kept), then it
  ramps from 0 with a fast ease-out so the first visible frame is already ~20% of the way (in testing, "0.0%" sat under its label
  for a second). Trigger the count on the same word as its column's entrance, so the label never sits over a blank number.
- **Each number is its own element** (a percentage graph that starts at 31% reads as odd: in testing the 83.2%
  counted up from 31.8). A count-up starts from 0 or the number appears whole (`data-at` + `data-fx="fade"`, no count),
  never from the previous figure: `data-from` on a `data-count` fails the lint (`COUNTFROM`). For a before / after pair,
  show two numbers, each with a bar growing from 0 beside it, the old one first, then the new one a beat later, so the jump
  reads at a glance (`.ui-bar`, assets/ui-kit/README.md: `<span class="ui-bar"><i data-grow="<the count's ref>"
  data-v="83.2" data-ease="count"></i></span>`; `data-ease="count"` gives the bar the count's curve, so the bar and the
  number arrive together).
- **Text never jitters** (reviewers notice even a slight jitter in text). Cause, measured: every scene's
  `.kb` scaled 1.0 -> 1.03 over its hold (cards 1.025, text cards 1.03, held stills 1.04-1.06); a slow scale re-rasterises
  text every frame and Chrome snaps glyph runs to whole pixels, so lines crept and jumped 1 px at random frames (in the test render text
  boxes changed on 29 of 29 frames a second; with the scale off the same frames were pixel-identical). Rules: nothing that
  carries text moves or scales continuously (no scene, card, `.textcard`, `.bgword` or held-screenshot drift); idle motion
  (bob, blink) only on characters and props, moved in whole device pixels so a name tag on a character shifts rigidly;
  entrances translate on whole pixels and settle; camera keys are eased moves that settle and then hold. Life between
  entrances comes from the voice, the captions, the character and the next entrance, not from a creeping frame.
- Cards (intro / outro) hold still once built (G7 treats the intro and the final card as declared holds).
- Captions: a caption block whose content words are >= 60% already on screen in the scene (headlines, bullets, step and
  before/after labels) is hidden, but only at the start or end of its line (a duplicate block between two shown blocks
  stays, so the pill never blinks off mid-sentence); `"nocap": true` on a beats.json line hides it on purpose; a scene with
  `data-dupcap="keep"` keeps them. `window.capPlan()` (`render.mjs --plan`) lists the blocks actually shown (review.py G5).
- Held screenshots hold: a `.browser .screen` / `.phone .screen` / `.shot .vp` without a camera key gets an automatic
  camera layer (text-safe framing applies) but no drift. `data-kbz="1.06"` (with `data-kbo` origin) opts a picture WITHOUT
  text into a slow push-in; `data-cam-drift` (default 0) does the same after the last `data-cam` key. Never on text.

## Camera on product stills and clips
- **Keys move an inner layer.** `data-cam` on a `.browser`, `.phone`, `.shot`, `.screen`, `.vp` or `.bleed` is moved by the
  engine onto a `.cam` layer inside the clipping screen, so the picture moves and the frame (browser bar, card) stays. You can
  also write the layer yourself: `<div class="screen" style="aspect-ratio:1230/572"><div class="cam" data-cam='[...]'><img
  src="footage/agents.png"></div></div>`. Hotspots inside the layer ride with the picture but keep their size.
- **Focus is clamped** to `[0.5/s, 1 - 0.5/s]`, so a push never shows the edge of the still. A key that needed clamping means
  the still had no margin there (lint `NOTE CAM ... clamped`).
- **Timing.** A key on `@word` starts 0.4 s before the word (`data-lead="0"` off); moves ease (cubic) over `data-cam-dur`,
  default 1.6 s, long enough to read as a move. Two keys per held still (one at the scene start, one on the named word) keep
  the camera moving for the whole hold.
- **Slides-then-demo handoff.** A `data-cam` key on a frame inside `.handoff` (or carrying `data-cam-self`) scales the
  FRAME itself to full bleed: no inner `.cam` layer, no lead, no drift, no text-safe move, so the last slide frame equals
  the demo's first frame (`first_frame.png`). The inner-layer rule had turned the handoff into a push inside a fixed browser
  and the cut to the demo jumped.
- **Never cuts text (a hard rule).** render.mjs OCRs every product still / clip on the stage (scripts/textsafe.py, macOS
  Vision; sidecar `<media>.text.json`, cached) and hands the boxes to the engine; each key moves to the nearest framing
  (scale -24% / +12%, the focus kept in the middle 60%) whose edges cross no text line and keep a third of a glyph height
  (at least 1.2% of the frame) of air around every line (a line 2 px inside an edge reads as cut, to the eye and to review's
  OCR gate G10), and the drift shrinks until its sweep stays clear. OCR reads captures under 2000 px wide at 2x (Vision
  misses 12 px UI text such as sidebar counts). If no framing exists the lint prints `CUTTEXT` (hard): crop the source to whole lines
  (`textsafe.py crop <still> --aspect W:H --must "<text>"`), use a taller frame, or a `.textcard`.
- **Numbers to plan with.** A push of s needs a margin of (s-1)/2 of the crop on every side of the region it must keep whole
  (1.4x -> 20%), so leave it when cropping. On 1:1 / 9:16, a retina capture needs >= ~1.4x of its native size on screen for
  UI text to reach 2.6% of the short side (lint `NOTE CAM` prints the estimate from the OCR'd text height); gentle pushes
  (<= 1.35-1.6x; NOTE CAM above 1.6x): a deeper push reads as zoomed in, crop tighter instead.

## Product footage in shorts and squares: `.shot`, `.textcard`, `footage/`
- Frames inherit the ground: no hairline border and no dark backing around footage on a brand-colour (primary) ground; a
  white or borderless frame with a soft shadow (a hairline border around footage reads as a stray edge). When
  cutting a finished video into a tile, trim 4-8 px off each edge (`crop=iw-16:ih-16`; a slide deck's progress bar is ~6 px) so its own edge line or progress bar
  never shows as a notch along the frame.
- Footage and stills live in `<video>/footage/` (never `clips/`: that folder is the ElevenLabs voice).
- `.shot` = a framed LANDSCAPE (or square) card: `.src` label bar + `.vp` viewport (`--shot-ar`, `--shot-w`) holding a
  `.cam` with an `<img>` or `<video data-sync>`. On 9:16 it defaults to 920 px wide and square, so product fills the frame
  (lint `BAND`, hard, no opt-out: product frames under 45% of the 9:16 FRAME height fail; aim 50-55%, i.e. a one-line
  ~58 px headline and a tall card from a narrow capture, `.tallcard`-style). The scene push and kinetic punch-ins are capped
  per scene so the settled ink never grows out of the scene's content box (a tall card used to grow into the caption band).
  Cut footage at 2x the card
  (`clip9x16.py <take> --out footage/x.mp4 --size 1840x1840 --must "<named text>"`: the crop snaps so no line is cut, and
  writes the clip's own text boxes). Terminal frames: a still of the exact frame (an answer scrolls and dialogs flash).
  `.phone` is for mobile UI only.
- `.textcard` = the product's own words, verbatim, re-typeset in the mono face at a legible size, labelled with its source
  ("From the settings page, above"), shown after or beside the real screen, never instead of it. Use it when the named lines
  cannot be shown whole at >= 2.6% type (wide SQL, a terminal answer). `textsafe.py card <still> --rect x,y,w,h --source S`
  drafts it from OCR: check every character against the frame. Highlight a phrase with `<span class="hl" data-on="...">`
  (a filled band inside cards, readable at thumbnail size). Pattern that worked: the real screen in the card's slot
  for ~1.5-2 s ("receipt", `.slot` grid, `data-until`), then the card at 40-46 px mono; reveal the card in two steps
  (`<span data-at=... data-ghost="0.22">` around the later lines) so the scene keeps developing; elide long identifiers
  with `…` and spell the elided prefix once in a `.note` line. A held card holds still (it is all text). Prefer a real crop over a card whenever a legible whole-line crop exists (e.g. a table's
  rows from the 2x take, 3% type, instead of re-typing them).
- **Scroll a tall capture (`.cam.tall`)**: a narrow recording of a long page (record narrow for vertical, styles.md) is taller
  than its frame; `<div class="cam tall" data-cam='[["b2_0",1,0.5,0],["b2_0@formula",1,0.5,0.65]]'>` keeps the capture's own
  aspect and the keys scroll it (fy) as well as push. While it moves, its frame feathers top and bottom (no half line
  against a hard edge mid-scroll); at rest the edges are sharp. Pick the frame's aspect so the top and bottom stops land in gaps between
  lines (search: `python3 -c "import textsafe as t; ..."` over heights; a worked case: an 825x932 still of a settings page in an
  825/843 frame scrolls 89 px from the tabs to the last code line, and a frame height of 0.56 of the capture puts both stops between paragraphs); the engine moves any stop that would
  cut a line, and the lint prints CUTTEXT when no stop is clean. Edges keep air on both sides: a line just outside the frame
  shows its ascenders, so it counts as cut too.
- **Opted-in drift with no room**: when a `data-cam-drift` still is cropped tight to dense lines the text-safe drift may
  resolve to ~0; the engine then drifts the whole frame (`frameDrift` in `window.camPlan()`). Opt in only for pictures
  without text.

## Icons
`<i class="ic" data-i="NAME"></i>`, sized by font-size, coloured by `color` (accent by default); self-drawn line icons on a
24-unit grid: db, table, agent, check, cert, chart, question, graph, user, team, doc, search, warn, clock, layers, arrow, link,
chat, bolt, target, code, lock, cross, spark. `.icon-tile` frames one large icon. Unknown names throw at setup.

## Characters and props (`assets/characters/`)
`<div class="char" data-char="agent" data-pose="confident" data-poses='[["b2_1@still","sweat"],["b4_0","cheer"]]'
style="--cw:300px"></div>` draws Chip, an original brand-palette agent (primary body, white face plate, ink limbs, secondary
accents; 240x300 artboard). Poses: `confident` (hands on hips), `sweat` (scratching its head, sweat drops), `read`
(holding a checked card), `cheer` (arms up, sparkles), `shrug` (palms up, question marks). `data-poses` switches pose
on a timing ref (0.2 s early); each switch squashes for 0.25 s so it reads as movement (review G3 counts it as a cause).
Idle motion is automatic: a 3 px bob (2.6 s) and a blink every 3.7 s (`data-still` turns the bob off). Props:
`<i class="prop" data-prop="desk|clock|tables|badge" data-time="9:00" style="--pw:160px"></i>` (the clock shows
`data-time`; props share Chip's primary line, drawn at a fixed 3 px at any `--pw`). The figure is one visual for FOCAL and OVERLAP; give it its own grid column (never let it overlap a card);
a sticker on it (a name tag) is a sibling with `data-layer`, centred with `left:0;right:0;margin:0 auto` (an entrance
overwrites `transform`). Unknown characters, poses or props throw at setup. Preview: `assets/characters/README.md`.
**The character** (`data-char="buddy"`: buddy, the neutral character in `assets/characters/buddy/`, or the brand kit's own
character script, `brand.json` `character.script`): `<div class="char" data-char="buddy" data-pose="idle"
data-poses='[["b3_1@reads","working"],["b4_0","happy"]]' style="--cw:300px"></div>`. A square box (the figure is its middle
60%); states are the character's own (`Mascot.STATES`; buddy's list is in `assets/characters/README.md`; Chip's pose names
map onto them), switched 0.2 s before the ref with a 0.25 s cross-fade. It is a pure function of t (byte-identical
renders). A speech glow behind the figure follows `envelope.js` (`scripts/envelope.py <dir>`, run by build_video.sh when
the stage uses the character; a stale file throws at setup) or the word timings; `data-voice="off"` keeps it dark,
`data-glow` picks aurora | halo | ripple | dots where the character supports it. Particles stay inside the box (faded at the
sides). COMPOSE measures its figure; OVERLAP its box. The stage loads `envelope.js`, `engine/engine.js`, then
`engine/character.js` (the scaffold copies the active character there; an older project: copy
`assets/characters/buddy/buddy.js` to `engine/character.js` and add the two tags). The narrator mode (`<div id="mascot"
data-states data-place>`, a presenter that glides to a corner) works too; the lints don't measure it, so check its places in
the stills. Roles and sizes: `assets/characters/README.md`.

## Diagram look (`data-look="diagram"`, `scripts/diagram.py` + `diagram.css`)
The house look for concept explainers: reviewers singled out these explainer graphics as the style to keep (a
`gen_stage.py` project or hand-written HTML in the same language). Every scene is an eyebrow, an optional
formula row (`eq`) or chips row (`chips`), and ONE inline SVG diagram 1728 x 640 units (= px: the safe width between the
96 px margins, above the caption band). Scale at 1080p: node labels the display face 600 30 px (big 38, sm 24), sub-labels /
pills / tags the mono face 18-22 px, edges 3.5 px, box strokes 2-2.5 px (3 for big), radius 18, a 72 px title when a scene has an
h2. Measured: title OCR 41-61 px, body 22 px (craft.md "House style").

`new_video.sh <dir> --type concept --look diagram` writes `gen_stage.py` (a three-scene starter), `cards.json` (the intro and
outro cards + `<html>` attributes) and copies `diagram.py` / `diagram.css` into `<dir>/engine/`. Edit `gen_stage.py`, never
`stage.html`; run `python3 gen_stage.py` before every build. Project-only CSS goes in `<dir>/stage.css` (inlined).

```python
import sys; sys.dont_write_bytecode = True; sys.path.insert(0, 'engine'); from diagram import *
S = []
C, c = node(300, 330, 280, 96, 'Customer', 'c', at='b2_1@customer')            # -> (Box, svg); enters on "customer"
O, o = node(900, 330, 300, 96, 'Opportunity', 'c hot', at='b2_1@opportunity', on='b2_3@opportunity')   # lit when named again
b = c + o + edge(C, O, 'b2_1@has', 'has', 'acc')                                  # draws on "has", clipped to both boxes
b += tag(600, 290, 'PREDICATE', 'trip', 'middle', at='b2_2@predicate') + pill(1440, 330, '0 rows · just the shape', 'warn', at='b2_5@no')
top = eq(('Data model', 'k', dict(at='b2_0@model')), ('=', 'op', dict(at='b2_0@entities')), ('entities', 'c', dict(at='b2_0@entities')))
S.append(scene('b2', 'push', '1 · Data model', svg(b), top))                       # alternate 'fade' / 'push'
write_page(S, 'Video title', header=('Series name', 'Video title'))             # stage.html with cards.json's cards
```
| Helper | Draws | Classes |
|---|---|---|
| `node(cx, cy, w, h, label, cls, sub=, fs=, at=, on=)` | rounded box, centred label, optional mono sub-label | `c` concept (tint) · `dat` data (green) · `ghost` dashed · `g` grey · `tbl` mono · `big` · `sm` · `hot` (lit on `on`) · `stopn` |
| `cyl(cx, cy, w, h, label, cls, sub=)` | a store / warehouse | `gr` (red: the costly copy) |
| `edge(a, b, at, label, cls, d=, dash=, route=, mid=, gap=, curve=, on=)` | box-to-box or point arrow to the arrow spec below: anchors on facing sides, fans spread, the head rides the line as it draws, label pill after | `acc` · `ok` · `stop` · `ink` · `ghost` (dashed) |
| `pill(cx, cy, label, cls, fs=22)` | a verdict or note | `acc` · `ok` · `stop` · `warn` · `ink` |
| `tag(x, y, label, cls, anchor)` | small mono label (SUBJECT, column heads) | `trip` (primary) · `ok` · `stop` · `big` |
| `table(x, y, title, cols, rows, cw, hi=, hi_at=)` | a warehouse table, row `hi` lit on `hi_at`, the rest muted | |
| `panel(...)`, `frame(...)` | dashed group box with title; dashed primary outline round what was just named | |
| `place`, `fitw`, `row` / `column` / `grid` / `chain` / `fan` / `beside` / `span`, `group`, `chip`, `claim`, `svg(fit=)` | the design system below: sized, spaced, composed | `focus` · `quiet` · `quiet hot`; zones `zone` (`warn`, `ok`), `panel`, `frame` |
| `scene(..., look=)` | the scene's diagram look: `annotated` · `product` · `shapes` · `boxes` (or `<look>+product`, the payoff switch) as `data-dlook`; the look primitives are in "Diagram looks" below | |
| `eq(...)`, `chips(...)` | formula row (`k` ink, `c` tint, `g` green, `op`, `note`); the chips row (`acc`, `t`, `ok`, `w`, `s`, `arr`) | |

Rules that keep it the house look: one diagram per scene across the safe width; every element enters on the word that
names it and a part named again is lit (`hot` + `on`), not re-drawn; colour carries meaning (primary concept, green data /
right, red cost / wrong, amber caveat), never decoration; no drift or punch-in (`.kb` holds still: the old 1.0 -> 1.03 push
is gone, so settled text is pixel-still); light theme, plain ground, box captions (the caption rule: 38 px, one line, no word
highlight). The lints apply: SAFE, OVERLAP, CUTTEXT, SHIFT, plus EDGE, DIAGRAM-FILL, NODE-SIZE and ORPHAN-CHIP below (a
diagram scene is judged by DIAGRAM-FILL, not COMPOSE: COMPOSE's 80%-width bar is what stretched earlier diagrams).

### Design system
The critique behind it (frames of four versions of a diagram series, v1 / v3 / v4 / v5, against the liked baseline
explainer): long arrows were a symptom. The causes were layout: boxes spread to fill the width (COMPOSE's 80%
bar), pills hanging 40-55 px under or beside nodes (neither attached nor free), five equally loud lit nodes (strokes up
to 5.5 px in project CSS), siblings in four different sizes, raw-hex ambers, and one arrow per member where the voice
names a group. The rules, each with its helper and lint:

| Rule | Helper | Lint |
|---|---|---|
| **Sizes are a family.** s / m / l set node height (64 / 96 / 124, + 24 with a sub-label), label (24 / 30 / 38 px), side padding (28 / 36 / 44). Siblings share one size: the widest label + padding, rounded to 20. | `SIZE`, `fitw(labels, size, subs)`, `place(Box, label, cls, size=)` | `NODE-SIZE`: one class in a row or column differing > 12% wide or > 8% tall |
| **Proximity sets arrow length.** Related boxes sit a sibling gap apart (20 / 28 / 36); boxes joined by an arrow sit one rank gap apart (112 / 136 / 160): every arrow crosses one short gap. Don't spread to fill the width. | `row`, `column`, `grid`, `chain`, `fan(root, n, w, h, side)`, `beside(box, w, h, side)`, `span(boxes)` | `EDGE` long (1.6 x the gap) |
| **Compose, never enlarge.** Build in any coordinates, then `svg(body, fit='center')` (or `left` / `top` / `topleft`, `area=`) moves the drawing into the canvas, shrinking only if it overflows. A drawing that still looks small wants the next size up or more of the story, not bigger type. Hand-built SVG declares its extent with `claim(x, y, w, h)`. | `svg(fit=)`, `extent()`, `claim()` | `DIAGRAM-FILL`: < 50% of the canvas both ways, > 12% off centre (unless anchored left), or > 2.5 x more empty below than above (> 40% of the canvas) |
| **A chip belongs to a node.** A value, rule or evidence pill sits 10 px off its node's side (b / t / r / l, `off=` for two on one side). A scene verdict that is no node's gets clear space (> 64 px) and `free=True`. | `chip(B, label, cls, side)`; pill classes `tint` (quiet default), `okt`, `stopt` (tinted), `line`, and the solid `acc` / `ok` / `stop` / `ink` for the one verdict | `ORPHAN-CHIP`: a pill 28-64 px from the nearest node (the ambiguous band) |
| **One focus per settled frame.** The main idea is `focus` (tint + 3 px primary); supporting nodes `quiet` (white, 2 px `--line-2`). A node named in turn is `quiet hot`: lit by colour (primary at 3 px), never by weight, so a lit row stays calm. Never more than one 3 px+ stroke family on screen. | node classes `focus`, `quiet`, `quiet hot` | |
| **Group only what the voice names as a group.** A `zone` (soft tint, no outline) holds members that act together and takes ONE arrow in and out (history -> 5 groups -> warehouse: 2 arrows, not 10). `frame` (dashed primary) marks what was just named; `panel` (dashed grey) is "where it lives". Otherwise proximity groups. Title inside the top edge, `talign` clear of a bus's drops. | `group(boxes, title, style, cls, talign)` -> (Box, svg) | |
| **Forks are buses.** One to three-plus children in a row: a root as wide as the row gives straight drops; otherwise `route='bus'` (one trunk, a cross-bar, short drops) rather than fanned S-curves. | `fan()` + `edge(route='bus')` | `EDGE` |

**Colour semantics** (the token, never a raw hex; at most two hues besides neutral in a settled frame; one solid pill per scene, the verdict):

| Meaning | Node | Edge | Pill / chip | Zone |
|---|---|---|---|---|
| The idea in focus, the product, the path being explained | `focus`, `c` | `acc` | `tint`, `acc` (verdict) | `zone` |
| Right, verified, holds up | `dat` | `ok` | `okt`, `ok` (verdict) | `zone ok` |
| Wrong, cost, the miss (once a scene) | `stopn`, `cyl gr` | `stop` | `stopt`, `stop` (verdict) | |
| Open decision, ambiguity, caveat | | | `warn` | `zone warn` |
| Neutral emphasis: the question, evidence counts | `big` | `ink` | `ink` | |
| Support, context, not yet | `quiet`, `g`, `ghost` | default, `ghost` | `line` | `panel` |

Typography stays the house scale: labels 24 / 30 / 38 in the display face, sub-labels and chips in the mono face 18-22 (project CSS
must not lift sub-labels to 22-26 or tracking past .12 em). Progressive build is unchanged (enter on the naming word,
light when named again) but the settled frame must read alone: one focus, chips on their nodes, nothing lit heavier
than 3 px. On the baseline explainer the new lints raise 9 lines (3 NODE-SIZE, 5 ORPHAN-CHIP, 1 DIAGRAM-FILL): the places
it is loosest; the six redone scenes of the series are clean.

```python
Q, q_ = place(Box(0, 0, 820, 100), 'What was revenue last quarter?', 'focus', fs=32, at='decisions_0')
w, h = fitw(['Which quarter?', 'Which invoices?', 'Which accounts?'], 'm', fs=28)
b = q_
for B, (lab, rule, a1, a2) in zip(fan(Q, 3, w, h, 'b', sib=24), cards):
    b += place(B, lab, 'quiet hot', fs=28, at='decisions_0', on=a1)[1] + edge(Q, B, a1, None, 'acc', route='bus') + chip(B, rule, 'tint', at=a2)
S.append(scene('decisions', 'push', 'One question, five decisions', svg(b, fit='center')))
```

### Arrows (the arrow spec; `edge()`, diagram.css, engine.js, lint `EDGE`)
Reviewers found the arrows of an early diagram series long and unattractive. What was wrong (frames of v1 / v3 / v4 / v5): every edge aimed from box centre to box centre, so a fan of five left one
spot under the question and crossed the frame as long thin diagonals; heads were a 16 px dart on a 3.5 px line and landed
on box corners; the line ran to the very tip, so its round cap blunted the head; ends sat 6 px off (touching at 1080p);
the head faded in 0.3 s after the line instead of arriving with it; ghost edges were near-white (`--line`); card chains
had 40 px stubs pinned to the cards' bottom corners; an edge into the second row crossed the card above it.
The spec (px at 1080p; the diagram canvas is 1:1):
- **Weight.** Lines 3 px (ghost 2.5), round caps. A lit (`hot`) edge thickens by at most 1.5 px. Box strokes stay 2-2.5,
  so an arrow never outweighs what it connects.
- **Head.** A notched (stealth) head, length = 6 x stroke (18 px at 3), width 0.9 x length, notch 0.28 x length. The line
  stops inside the head body (0.55 of its length behind the tip), so the tip is sharp.
- **Air.** 12 px at both ends: the line starts 12 px off the source and the tip stops 12 px short of the target border.
  Never touching, never stopping short. A dashed frame drawn round a box later: pass `gap=22` so the edge clears it.
- **Anchors.** On the facing sides (the axis with more clearance), never on a corner (26 px inset). One-to-one boxes
  whose spans overlap get one shared coordinate: a straight edge. Every (box, side) spreads its partners along the side
  in their order (up to 200 px apart), so a fan never leaves one point and never crosses itself. The other end of a fan
  lands square on the middle of its side. When every partner faces the side (a root as wide as its row), each edge
  takes its partner's own coordinate: straight drops. All edges in one `svg()` are resolved together (call
  `resolve_edges(body)` yourself if you wrap your own `<svg>`).
- **Routing.** `route='auto'`: straight when aligned, else a gentle S-curve that leaves and enters square to the sides.
  A fan of 3+ boxes spread over more than 4x its side becomes a **bus** automatically: one trunk from the side's middle,
  a cross-bar, square branches with 14 px rounded corners. `route='bus'` asks for it (a fork or a merge), `'elbow'` for
  one orthogonal connector, `'straight'` to force a line; `mid=` moves the cross-bar (0..1 of the way).
- **Length.** An arrow crosses one gap. It may be at most 1.6 x the clear gap between its two boxes (+24 px of air),
  480 px (a bus: 960) and 2.2 x the mean long side of its boxes. Longer means the boxes are in the wrong place, not that
  the arrow needs work: line them up (row / column / fan), give a root its row's width (straight drops), route a bus,
  or send one arrow to the group. The size's `rank` gap (112 / 136 / 160) gives 88-136 px arrows by construction. Card
  chains keep a 75+ px gutter (a 64 px gutter left 40 px stubs) and connect at the cards' middles.
- **Ghosts** (`ghost`): `--line-2` (never `--line`), 2.5 px, dashed 8 7 like a ghost node, static; a lit edge drawn over
  the same pair shares its anchors and covers it exactly.
- **Colour.** The class token only (`acc` primary, `ok` green, `stop` red, `ink`; default `--line-2`; a project class
  such as `wh` uses a token too). Never a raw hex.
- **Motion.** The line draws on with `--on` (0.4 s, its own ref); engine.js carries the head on the moving tip, rotated
  to the tangent (`data-tip`), fading in over its first head length, and parks it on its static transform at the end.
  Dashed edges appear whole, head included. Pure function of t.

`EDGE` (hard; engine.js `edgeLint`, every scene's settled frame, every svg `.edge` with a head, hand-rolled ones
included): an end inside a box, touching (< 8 px) or floating (> 24 px from any box or panel); a path crossing a box it
does not connect; a path over 480 px (bus 960), over 1.6 x its boxes' gap or over 2.2 x its boxes; two arrows to different places leaving or
landing on one point; 3+ arrows from one box whose anchors span less than a quarter of their far ends (a converging
fan). Boxes are found across every svg of the scene (an overlay arrow still knows the card under it).
`data-edge-ok` on a scene accepts (say why). On the four pre-fix test stages EDGE raised 84 lines;
after the fix all four are clean. Points are mapped through each edge's own CTM, so a fitted or scaled group lints right.

Parity check: a hand-written baseline explainer regenerated through `diagram.py` gives byte-identical scenes, and its stills
match the original render to within font antialiasing once the old drift is taken out.

### Diagram looks (`diagram.py` look primitives, `diagram-product.css`, `diagram-shapes.css`)
Reviewers compared product-native, shapes-that-are-the-things and annotated directions on one sheet: all three work, and
the right one depends on the scenario. So a diagram
scene is drawn in one of four looks, chosen per scene. The box diagram above stays the default and is one of them.

| Look | What carries the idea | Primitives (each -> `(Box, svg)`, an edge endpoint like a node) |
|---|---|---|
| `annotated` | No boxes. The question set as type, hairline leaders, 3 px primary brackets, and big numbers that lead each step | `annotate_question(q)` -> QText (`.span('revenue')`, `.top`, `.bottom`, `.svg`), `bracket(x0, x1, y, side)`, `leader(pts, lit=, dash=)`, `annotation(x, y, n, head, note, side='b'/'t')`, `bignum_step(x, y, label, value, caption, lines, tone, rule, flag=)`, `annotated_chain(steps)`, `ruled_list(x, y, label, rows, check_at=)` |
| `product` | White product UI cards (16 px radius, hairline, soft primary-tinted shadow) on a pale primary-tinted ground with a faint 72 px grid, the way a launch reel shows a product | `pcard_ask`, `pcard_list` (numbered rings lit on `on`, right badges, ticks, a `missing=` dashed red row), `pcard_answer` (verdict badge + big value), `pcard_metric` (owner, definition, a status badge, version), `pcard_history` (SQL rows), `pcard_agent`, `pcard_result` (a run + its value), `pcard_empty` (a ghost document), `pcard_note` (a verdict), `pcard_stat` (one figure); `pcard(kind, x, y, ...)` dispatches; `pbadge`, `picon`, `avatar` |
| `shapes` | The concept drawn as itself: bold solid shapes, few words, the count visible rather than written | `tree(x, y, labels, path)` (a fork per decision, the chosen path drawn through, 2^n leaves), `disc` (a highlight number disc; `word=True` for an actor), `tile` / `slot` (there / missing), `doc_page` (blank `?` or filled + a check badge), `scale_dots` (answers as dots on one shared scale, `same=`, `gap=`), `unit_stack` / `unit_field` (one square per item, stacking into groups), `cylinder`, `ring` (a recap ring / loop, centre number) |
| `boxes` | Entity / relationship structure: the house box diagram (`node`, `edge`, `chip`, `group` ...), as in the baseline concept explainer | everything above this section |

Shared by all looks: `bignum(x, y, value, tone, size)` (the big-number treatment: the display face 700 at n1 150 / n2 110 /
n3 96 / n4 60 / n5 40 px; it leads annotated steps, sits inside discs and product answer / stat cards), `T(x, y, s, style,
tone)` on the fixed scale `TYPE` (q 64, q2 / hl 38, h 30, hs 24 display; b / bb / e 24, bs / bbs 22 body; m 22, ms 20 mono:
no ad-hoc sizes), `check_badge`, `tick`, `dgroup(svg, look)` to mark hand-built SVG as a part of a look. Widths are measured
with the brand kit's fonts (PIL, `brand.font_path`), so brackets sit under the exact glyphs.
Rules every primitive keeps (so a scene built from them passes the lints by construction):
- **Brand palette and tokens only.** Tones `ink txt mut acc ok stop warn highlight wht` (and `lit` / `litk`, primary on
  `data-on`) map to tokens, so the same drawing works on the light ground and on the primary contrast ground (`--accent`
  turns secondary, ink text white, stop / warn lighten). Product cards stay white on primary (their tokens reset inside `.pcard`).
- **Build on the word**: every part takes `at=` (and `on=` to light when named again); text enters with fade / up, never
  pop, so glyphs never scale; shapes pop. An element with its own SVG `transform` takes its entrance on a wrapper `<g>`
  (engine.js animates CSS transform, which would replace it).
- **Margins**: card text sits 28 px in (`PC_PAD`), badges 15 px, page and disc captions 50 px under the shape; leaders
  stop on rules, never cross text (an annotation above its bracket uses `side='t'`).
- **Arrows per spec**: arrows between primitives are `edge()`s to their host Boxes (the Arrows spec above); each primitive
  carries an invisible host rect (`.hb`) that EDGE and ORPHAN-CHIP treat as a box. Tree branches, leaders, ring arcs and
  scale tracks are drawing, not arrows: EDGE ignores them.
- **Composed**: `svg(body, fit='center')` as for boxes; each primitive is one `dp` part for DIAGRAM-FILL.
- `page()` links `diagram-product.css` / `diagram-shapes.css` only when a scene uses them (pages without them are
  byte-identical); the scaffold copies both into `engine/`. An older project: copy them from `scripts/` with `diagram.py`.

```python
from diagram import *
Q = annotate_question('What was revenue last quarter?', y=300, at='decisions_0')          # A: the question is the drawing
rb, (rm, ry) = bracket(*Q.span('revenue'), Q.bottom + 14, 'b', at='decisions_2')
b = Q.svg + rb + leader([(rm, ry), (rm, ry + 48)], lit='decisions_2', at='decisions_2')
b += annotation(rm - 16, ry + 96, 2, 'Which invoices?', 'Void invoices never count', at='decisions_2', lit='decisions_2')[1]
S.append(scene('decisions', 'push', 'One question, five decisions', svg(b, fit='center'), look='annotated'))

H, h = pcard_history(0, 0, sql_rows, count='259 queries', at='mine_0')                    # B: the product acts
M, m = pcard_list(652, -30, 'Query assistant', rows, badge='5 groups', at='mine_1@groups')
S.append(scene('mine', 'fade', 'The assistant groups them', svg(h + m + edge(H, M, 'mine_1@groups', None, 'acc'), fit='center'), look='product'))

R, s, xv = scale_dots(470, 1600, 190, runs, 30, 38, same='b3_1@thirty-six#2', gap=(1, 0, '4.4 points apart', 'b3_2@picks'))
S.append(scene('b3', 'push', 'Ask it three times', svg(s, fit='center'), look='shapes'))  # C: a spread on one scale
```

### Choosing a diagram look (per scene; beats.json `dlook` + `dlook_why`; lint `DLOOK`, check_story `DLOOK`)
Pick by what the scene is about, not by taste or variety. Ask in order; the first yes wins:

| The scene ... | Look | Examples |
|---|---|---|
| is the moment the product answers or acts: the payoff, "with the product", a verified record, an agent's result; anything the viewer should recognise as the product | `product` | the assistant groups the history; a verified record card; an answer card marked Wrong vs a verified one |
| has a physical metaphor: a fork of possibilities, a spread of answers on one scale, many items grouping into few, something missing or empty, a loop; typically the problem / mechanism beats | `shapes` | five decisions = a 32-leaf tree; three runs = dots on one scale; 259 queries stacking into 5; a recap ring |
| is a sequence of numbers or a short causal chain where the numbers are the story (420 -> 3 -> 0 -> 1); a question unpacked into parts; a scene that must stay quiet and editorial | `annotated` | a miss traced step by step; a question with its five hidden decisions bracketed |
| is entity / relationship structure: what connects to what | `boxes` | a data model (Customer -has-> Opportunity) |

Ties: a mechanism with numbers that also has a metaphor goes `shapes` when the shape carries a count the voice doesn't say
(the 32 leaves, the 167 of 259), `annotated` when the voice says every number. Worked picks: a question
unpacked is `annotated` (a `shapes` tree as the alternate); a miss traced 420 -> 3 -> 0 -> 1 is `annotated` (the hybrid
when the fix is the product's own answer); a spread on one scale is `shapes`; the product's assistant acting is `product`
(`shapes` units as the alternate when the scene is about the grouping, not the product).

**Mixing.** One look per scene (`scene(..., look=)` writes `data-dlook`). A video may mix looks across scenes, typically
shapes / annotated for the problem and product for the payoff; keep a run of mechanism scenes in one look. A hybrid inside
one scene only for the payoff switch: `look='shapes+product'` (or `annotated+product`), where the problem is drawn in the
first look and the product's answer arrives last as a product card (e.g. a highlight disc, tiles + empty slot, blank
page, then the verified record card). Never a product card first, never two non-product looks in one scene.

**Where it is recorded.** Intake / script step: when beats are written, each diagram beat (every beat but the intro and
outro cards; `"card": true` marks another) gets `"dlook"` and `"dlook_why"` (the scenario, one line: "the agent acts:
product", "three runs on one scale: shapes"). check_story warns on a diagram beat without them, on an unknown look, and when
the stage scene's `data-dlook` differs from its beat. The DLOOK lint (engine.js, once any scene of a page has `data-dlook`)
fails a diagram scene with no look, an unknown look, primitives of another look in the scene (`.node` / `.cyl` count as
boxes), and a hybrid whose product card enters before the first look has finished. `data-dlook-ok` accepts (say why).

**Per-look lints** (engine.js `lookLint`): `PCARD` text in a product card under 22 px at 1080p (after any fit scaling: a
fitted scene that shrinks wants fewer or narrower cards), or closer than 20 px to its card's edge; `UNITS` a unit stack or
field whose squares, `data-n` and count label disagree (the count is the drawing). The existing diagram lints know the
primitives: EDGE and ORPHAN-CHIP treat each primitive's host box (`.hb`, a product card's rect) as a box, so an arrow to a
disc, page, stack, scale row or card lints like one to a node, and tree branches / dot scales / unit stacks raise nothing;
DIAGRAM-FILL measures each primitive (`.dp`) as one part; NODE-SIZE also compares product cards of one kind in a row;
COMPOSE leaves look scenes to DIAGRAM-FILL. On 14 rebuilt test pages the old lints raised 58 false lines (free
arrow ends at discs, cards and stacks, COMPOSE on a ring, DIAGRAM-FILL measuring nothing); now none.

## Composition (`assets/layouts/compose/`, lint `COMPOSE`): the `scenes` look
Reviewers found an early draft full of blank space (and an earlier over-zoomed round was a regression). The fix is composition at the baseline type scale, never bigger fonts. Every 16:9
content scene is one of four layouts (base.css `c-` classes; README in the folder):
- `stage-character.html` (`.c-stage > .kb > .kicker + h2 + .c-set`): headline over a full-width set; Chip at character
  size with a prop on the left, one visual on the right.
- `split-visual.html` (`.c-split`): a 560 px text column (title, one body line, source) beside a chart (`.c-chart`,
  `.c-col` bars on a background baseline) that fills the rest.
- `diagram-wide.html` (`.c-diagram`): one SVG 1728 units wide under the title (the baseline concept explainer's pattern).
- `stage-product.html`: Chip, a dashed connector with a check badge, a real product card at native pixel size.
One grid across the video: 96 px side margins, the eyebrow and title on the same top-left line in every scene, the set
filling y ~300..900 (the caption starts ~960). One Chip scale per video (`--cw` 330 standalone, its column 380 px so a
panel edge sits at the same x in every scene; smaller only on a prop he stands on).
`COMPOSE` (hard, 16:9 only) measures each content scene's settled frame: ink (text lines, pictures, an SVG's drawn
shapes, Chip's drawn rig, props, painted cards; never header, caption or logo) must span >= 80% of the safe width and
>= 50% of its height, and everything but the eyebrow / headline must cover >= 25% of the safe area. Calibrated on a
liked concept explainer (all 16 scenes pass: width 82-100%, height 52-84%, visual 26-77%) and the empty early draft (all 6
fail; its worst scene: width 59%, visual 18%). `window.composeStats()` prints the numbers (`render.mjs ... --query
composeStats`); `data-compose-ok` on a scene accepts a deliberate calm one-liner (say why in a comment).
Class names: prefix your own (`c-`, or a scene word): `.term`, `.split`, `.bars`, `.shot` are base components, and a
stage class named `.term` rendered as the black terminal box.

## Scene templates (`assets/scenes/`)
One focal visual each, brand tokens only, stacked on 9:16: `big-number.html` (`.bn`, `.bn.vs` 3 -> 1), `before-after.html`
(`.ba`: same framing both sides, the after card in accent), `step-flow.html` (`.flowx`: icon steps, filling connectors,
`.hot` step lit on `data-on`), `statement-icon.html` (`.stmt`: a hero-size claim with an icon tile). The concept, launch,
humour and short scaffolds use them.

## Element attributes
| Attribute | Effect |
|---|---|
| `data-at` + `data-fx` | entrance: up (default), down, left, right, pop, spring (logo: hard cut + 0.92 -> 1), slam, fade, blur, wipe (text reveal), iris (circle wipe from `data-fx-origin`), type (typewriter, `data-cps`; `data-caret`), settle (giant word into its slot, `data-settle-scale`). `data-dur` length. |
| `data-until` | leaves at ref (on a `data-on` element without `data-at`: its `--on` goes back to 0, a lit mark turns off; on any other element without `data-at` it fades out over 0.35 s) |
| `data-on` | sets `--on` 0 -> 1 (style the lit state with `color-mix(... calc(var(--on)*100%) ...)`); `.hl` is a highlighter sweep on `--on` |
| `data-dim` | fades to ~32% |
| `data-grow` + `data-v` [`data-axis="y"` `data-ease="count"`] | bar grows to v% from 0; sets `--p` on itself and parent; `data-ease="count"` = the count-up's curve |
| `data-fill` + `data-v` | sets `--p` only (donut `.donut`, split `.divider`, any custom fill) |
| `data-count` + `data-v` [`data-dec data-pre data-suf`] | number counts up from 0 (`data-from` fails COUNTFROM) |
| `data-draw` (SVG path/line) | stroke draws on (`data-dur`) |
| `data-flow="60"` (SVG) | dashes move along the edge at 60 px/s |
| `data-kt="b1_0"` | kinetic type: each word enters on its spoken word (`data-kt-fx` rise/pop/slam/ink; inline `<em>` kept); any other ref: one word per `data-kt-step` |
| `data-ground="mosaic glow"` (scene) | tile ground drawn per frame + bottom glow (glow: reel only) |
| `data-tr-origin="86% 80%"` (scene) | the iris wipe grows from that point |
| `.s-cursor[data-path]` | stage cursor (the dart, cursor.md; real-screen takes keep the normal cursor): eased arcs, dwell, click press + pulse, drag (`data-drag`), named agent cursor (`data-name`, `data-color`, `data-avatar`) |
| `data-spin` / `data-done` | status icon: spinner, then a drawn check |
| `data-ambient="drift"` | a chip keeps moving (reel only) |
| `data-cam='[["b2_0@zoom",1.8,0.7,0.4],...]'` | camera keys: scale and focus point (fractions); on a frame the keys move its inner `.cam` layer (inside `.handoff` or with `data-cam-self`: the frame itself); focus clamped, text-safe, cubic ease over `data-cam-dur` (1.6 s), drift after the last key (`data-cam-drift`, 0.04) |
| `data-pulse="1.2"` | sets `--pulse` 0..1 looping (hotspot ring) |
| `data-fit="3"` [`data-fit-min`] [`data-fit-grow="190"`] | shrink the font until the text fits 3 lines; with `data-fit-grow`, first grow it up to that px while it still fits (shorts: headlines fill the safe width) |
| `.shot > .src + .vp > .cam > video|img`, `.phone > .screen > video[data-sync]`, `.bleed > video[data-sync]` | product footage in a framed card (desktop / terminal), a device frame (mobile UI only) or full bleed behind the type (scrim included); cut it text-safe with `scripts/clip9x16.py <take.mp4|still.png> --out footage/x.mp4 --at T --dur D --size 1840x1840 --must "<text>"` |
| `video[data-sync="b3_0"]` [`data-rate data-from`] | a clip plays in sync (render awaits each seek) |

## Components (base.css)
`.kicker` eyebrow · `h1`/`.kt-block` hero · `h2` scene title (`<em>` = colour swap, never italic) · `.body` · `.kpi` ·
`.focal` (highlight: once per video; `.focal-v` is NOT highlight: it marks a hand-made visual such as a CSS character so the FOCAL
lint counts it) · `.bullets li[data-k]` · `.hl` · `.chip` (sizes are `--chip-fs` / `--chip-pad` variables, so a stage rule
such as `.tags .chip{font-size:34px}` wins over the 9:16 default; other format rules in base.css are overridden with the same
`html[data-fmt="..."]` prefix) · `.shot`, `.textcard`, `.stake` (the hook's stake under a headline) · `.browser > .bar + .screen` and `.phone > .screen`
(device frames around an img/video) · `.split > .pane.a/.pane.b + .divider` (stacks vertically on 9:16) · `.hotspot[style=--x,--y] >
.ring .dot .tip` and `.callout` (under 10 words; lint flags more) · `.mark[data-on][style=left,top,width,height in %]` inside a
`.shot .vp` / `.cam` (a lit band with an accent bar over a region of the still; never an outline box: on dense text a border in
the gap between lines reads as cut text; place its top/bottom in line gaps and its sides >= 0.6 glyph height clear of
every line end it covers: the `MARKEDGE` lint checks this against the OCR sidecar) · `.lower3 > b + span` · `.bars .bar .tr .fl[.a] .vl` · `.donut` ·
`.dg` SVG diagrams (`.edge`, `.flow`, `.node[.hot]`, `text.m`) · `.term` (`.p` prompt, `.c` comment) · `.step > b` · `.quote` ·
`.logo` (right file per surface automatically), `.logo-slot`, `.logo-bug`.

## Cards
`.vcard.i-gradient|i-ink|i-paper|i-question|i-sting`, `.vcard.o-ink|o-light|o-pill|o-wordmark|o-loop`, `.vcard.s-chapter`. The wordmark outro has three layouts, picked by the seed (brief `variant.wm`) so siblings never share an outro: `wm-center`, `wm-split` (closing line left of a rule, wordmark right; stacks on 9:16 / 1:1), `wm-button` (CTA in an outlined button); its ground follows the theme (light paper, dark ink, contrast primary). Every intro shows the logo, kicker and title on frame 0 (the poster; no lone logo, no pop or scale entrance: only the
subtitle and proof pills rise in), and the card then holds still (no drift: text jitter rule). Intro titles grow to fill (`data-fit-grow`) but never
push the block into the logo band (fit checks the card's own height). Brief `hook_stake` puts the stake under the title
(`.stake`, emphasis colour); brief `proof` (2-3 items) adds pills (`.pills`) that fill a square or vertical intro. The 1:1 /
4:5 sting logo is 150 px; the stacked `wm-split` outro keeps a 60 px gap under the closing line and a 170 px wordmark.
`scripts/cards.py` emits the markup (`intro_html`, `outro_html`, `section_html`) and renders standalone cards to PNG/MP4 in
any format (`--mascot <state>` puts the character above the block: the presenter on an intro, above the line on an outro); the scaffold puts the same markup in the stage's first and last scene. Titles take one `*emphasised*` span and
shrink to fit.

## Captions
`#cap` in every stage. Lines are chunked by spoken-word timing: box/stroke blocks <= 42 chars (16:9) or 26 (9:16), each >= 1.2 s
(short ones merge, up to two lines); pop mode shows 2-4 words per pop with an 80% -> 100% scale, numbers and the line's
`emph` words (beats.json: `"emph": ["wrong"]`) in the secondary colour. render.mjs exposes beats.json as `window.BEATS` for this.

## Lint (`build_video.sh <dir> lint`)
Lines starting `NOTE` are advisory (render.mjs exits 0 when only notes remain): `NOTE CAM` (push size, clamped focus, UI
text estimate), `NOTE HOOK` (the story has a number frame 0 does not show). Hard lines: `CAPS` (stroke captions over a light ground: use box), `HOOK` (brief `hook_stake`, or a
number in the hook line, missing from frame 0), `CUTTEXT` (an OCR'd line cut by a product frame at a settled camera framing,
DOM text clipped by its own frame, a `.textcard` line wider than its card), `BAND` (9:16 product frames < 45% of the frame
height; `NOTE BAND` under 50%), `EARLY` (late elements leave the visible block high or low for the first 30% of a scene; 18% ghosts count as composition;
`data-early-ok` accepts), `COMPOSE` (16:9: content spans < 80% of the safe width or < 50% of its height, or the visual covers < 25% of the safe area; "Composition" above; a diagram scene is judged by `DIAGRAM-FILL` instead), `EDGE`, `DIAGRAM-FILL`, `NODE-SIZE`, `ORPHAN-CHIP`, `DLOOK`, `PCARD`, `UNITS` ("Diagram look", "Diagram looks" and "Choosing a diagram look" above), `CONTENTS` (an entrance or `data-on` on a `display:contents` element: it has no box, so its children show from frame 1; trigger the children), `HEADONLY` (while the voice speaks, a content scene shows only its eyebrow / headline for > 2 s,
sampled every 0.1 s of spoken time; fix with a focal visual of what the line says entering on its words; `data-headonly-ok`
on the scene accepts), `PAD` and `OVERLAP` (margin, below; OVERLAP also fails a named cursor's pill touching a box edge at
a rest), `GLOW`, `AMBIENT`, `CAMFAST` (reel-only treatments used on another type). Brand motion ([brand-motion.md](brand-motion.md)): `STAGGER` (peers < 80 ms apart or out of reading order), `TYPEHEAD` (typewriter on a heading), `TILT` (> 4 deg), `GROUNDNAME`, `BGLOUD`, `GRIDLOOK` (shimmer grounds). `MONTAGE` (a `data-montage` item under 0.6 s, or no settled frame >= 1.6 s after the montage; "Motion graphics"), `COUNTFROM` (a `data-count` with a
`data-from`: counts start from 0 or the number appears whole). `HOLD` (reel only: a longish pause, say around
20 seconds, reads as a stall): no stretch > 2 s without a visual change (entrances, counts, grows, draws, lit marks, camera keys, cursor
moves and clicks, scene changes, each over its own duration), except the closing card's hold; fill it with purposeful motion
on the beat (the cursor to the next named thing, parts lighting in sequence) or tighten the timing. review.py G7 measures the
same on the render (frame difference, no hold > 2 s outside the closing card). review.py G5 fails every hard line.

**Margin**: nothing touches or
overlaps. Measured on each scene's settled frame. `PAD`: a painted box (background or border) keeps its content
(text glyph lines, icons, visuals) at least max(24 px, 2.5% of the short side) = 27 px from every edge at 1080p; a pill
(shorter than ~2.2 lines of its own type, or < 110 px) keeps 0.6 em left and right and 0.2 em top and bottom; an icon
tile keeps 12% of its size around its icon; inline highlights (`code`) are part of their line. A frame (`.shot`,
`.phone`, `.textcard`) holding a screenshot keeps the screenshot's OCR'd text 27 px from the picture edge: cut stills
with air (`textsafe.py cut --rect ... --air 3`, which pads with the edge's own colour).
`OVERLAP`: two visible elements (neither inside the other) may not intersect, and two boxes keep >= 8 px between them;
a deliberate overlay (a stamp across a bar, a name tag on a character) carries `data-layer`. `data-pad-ok` /
`data-overlap-ok` on a scene accepts, with a comment saying why.
Debugging: `node render.mjs stage.html 1x1 /tmp/x --query <name>` answers a fixed measurement after setup: `camPlan`,
`composeStats`, `rect:<element id>@<seconds>`, `inkRects:<selector>@<seconds>`; `--media t1,t2` prints the product frame rectangles (review.py).
`window.lint(hold)`: (1) pacing: anything that settles less than `hold` s before its scene leaves (1.6 s; 1.0 s for shorts, or
brief `hold`); (2) safe zone: settled text outside the format's safe box (measured on the text itself, with the push-in
neutralised); (3) callouts over 10 words; (4) layout (`window.layoutLint`): `HEAD` nothing but an eyebrow > 0.3 s after
the scene's first line starts, `SPARSE` a truly empty scene: settled content < 20% of the safe box or a headline alone (`data-sparse-ok` on a
scene accepts it), `NOTE FOCAL` (advisory) an explainer scene with text only, `CAPOVER` a
shown caption overlapping visible content (every format), `DUPCAP` a shown caption repeating on-screen words. Composite visuals whose parts enter on their own words (`.bn`, `.ba`,
`.flowx`, `.split`, `.bars`, `.kpi`, `.part` with a `[data-at]` / `[data-count]` inside) are measured by their visible
parts: counted whole, an empty `.bn` read as content, so HEAD and SPARSE passed a card that showed only a headline for 6 s. `MARKEDGE` a `.mark` side edge beside a line end it lights. `check_brand.py` runs alongside: banned words, em dashes, emoji, logo on the
first and last scene, highlight and gradient counts. (5) motion (`window.motionLint`): `SHIFT` an element already on
screen jumps > 8 px within 1/15 s (layout offsets, so entrances, camera and bob never count: a sibling entering re-flowed
the row, a count changed width; `data-shift-ok` accepts), `GROUND` an ink card on a light or primary-ground video, `CONTRAST` any text run, HTML or SVG (diagram labels too), under WCAG at its scene's settled end: 4.5:1 below 24 px (19 px bold), 3:1 above, against what is really behind it (translucent boxes and gradients composited down to the first opaque ground, gradients sampled where the text sits and only inside their painted tile, the text's and its ancestors' opacity applied; a light window on a primary-ground video still inherits the primary in its chrome). Fix by choosing the text colour for its ground (light type on primary or dark, dark type on light); never fade a label below readable to de-emphasise it, `PUSH` (shorts)
more than one camera push or a push under 1 s.

**Restraint** (reviewers found earlier, calmer versions more classy and later ones too zoomed in): the type scale
is the house video scale (16:9 hero 144 / title 96 / body 52 / eyebrow 28; 1:1 108 / 72 / 48; 9:16 96 / 76 / 48), auto-fill
grows `.kb` only to ~52% of the safe height at <= 1.2x (`data-fill-h`, `data-k-max` override), intro titles grow to 150 px
at most, icons keep a ~1/28 stroke (1.6-3 px at any size), Chip is one 3.5-unit stroke with flat fills (no name tag, no
floating "?" or sparkles). `window.idleRects(ts)` lists character and prop boxes for review G11.
