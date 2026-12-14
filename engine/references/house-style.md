# House style: the plugin's default craft rules

**A brand kit's `house-rules.md` wins over these defaults.** Then come these rules, then the other references and any
script default. Colours, fonts, logos, the CTA, banned words and pronunciations always come from the brand kit
(`brand.json`, `tone.md`, `house-rules.md`); this file only says how they are used. Most rules are enforced by the
scaffold and the checks; the code in brackets names the lint or review gate. New rules found in review go into the
active brand kit's `house-rules.md` through the promote step (`python3 $SK/ledger.py <dir> promote`), never into this file.

## Brand use
`scripts/base.css`, `scripts/cards.py` and `scripts/check_brand.py` enforce these with the kit's tokens
(`engine/brand.css`, loaded after `base.css`).
- **Closed palette.** Ink, primary, secondary and highlight, plus the kit's neutrals and `positive`. Brand tokens only,
  never a raw hex in a stage. A closed palette is what makes a set of videos read as one brand.
- **Three faces.** The display face for titles, the body face for body text and captions, the mono face for eyebrows
  and code. The kit's fonts are copied into each video (`engine/fonts/`), so a video renders the same forever, offline.
- **Logo and title on frame 0** of every intro card; the wordmark on every outro card. A viewer who sees one frame knows
  whose video it is.
- **One hero gradient per video** (intro `gradient` or outro `pill`, never both); the highlight `.focal` at most once per
  video. One accent that appears once is an accent; twice it is decoration.
- **Music**: the self-made beds (`make_music.py` synthesises them on first use into `~/.cache/video-creation-skills/music`; CC0) or music the user has a licence for. Never
  downloaded from the web.
- **The character keeps its own colours** (buddy by default, or the brand kit's own); the frame around it stays in the
  palette.
- **Live-demo frame**: the backdrop around a recorded screen is the kit's `frame` colour (`--frame`; empty = the primary
  darkened 12%). A slightly darker ground than the primary keeps the recording, not the backdrop, in front.
- **The CTA** is the kit's `cta`. Empty means no CTA card, and the outro carries only the wordmark.

## Captions
- 38 px plain white body face, Medium (500), on 16:9. Not bold, no current-word highlight. One line, at most 42
  characters and at least 1.2 s per block. Short-form pop captions use SemiBold (600) at most, unless the user asks for
  bold. 9:16 sizes are in [engine.md](engine.md). Bold, highlighted or two-line captions compete with the picture.
- Style by ground: stroke captions (white, ink outline) only over ink grounds or footage; on light or plain themes the
  solid ink pill (`brief.py` turns stroke into box); on the primary (`contrast`) ground plain white with no outline
  (`data-caps="plain"`), because an outline on a coloured ground reads as a stray black border. [CAPS]

## Recording and safety
- **No blur, hiding or redaction** unless the user asks for it. Keep sensitive things off screen by choosing what to
  visit; a blurred box tells the viewer something is being hidden.
- **Terminal takes keep the user's approvals.** `term_record.py` shows the exact command first and runs only after the
  user agrees. A Claude Code take uses the user's own settings and hooks and may use only the read-only tools named in
  `"allow_tools"`; any other tool brings up the normal prompt, which the recorder declines. Plan takes so none appears.
- **Safety** [G6]: never record or show secrets, tokens or keys, auth / identity / admin screens, real people's
  personal data, or an unfiltered list of customer or tenant names. Switch accounts or workspaces in the off-camera
  prep. Synthetic data only.
- Made-up queries, answers and figures are not labelled "illustrative" on screen or in the voice: the label distracts and
  the data is already synthetic. Real figures keep their source line.
- Never read, print or log the ElevenLabs key (`$ELEVENLABS_API_KEY`). Free ElevenLabs plans carry no commercial licence:
  say so before anything that ships outside the team.

## Craft
- **Continuity**: no unexplained screen change, ever. Each change has a visible cause: a click, a keystroke, a slide, a
  fast-forward or jump chip, a camera move. Unexplained changes read as glitches.
- **Screen before speech**: the page a line talks about is on screen when the line starts (navigate in the gap before
  it), and everything the voice names is visible in that frame.
- **The house scale is the baseline.** Reviewers found that enlarged fonts and blown-up screenshots made videos worse even
  when each element looked better. Apps at a normal desktop screen (1280x660 @2), terminals at ~110 columns, stage titles
  ~64 px and body ~32 px on 16:9, nothing enlarged to fill, the named thing pointed at rather than blown up. Numbers:
  [craft.md](craft.md) "House style". Every video must be at least as good as its nearest liked baseline side by side
  ([review.md](review.md) "Pairwise baseline").
- **Nothing jumps**: an element on screen never re-flows when another arrives [SHIFT]; cards inherit the video's ground,
  no ink card on a primary or light video [GROUND, G7]. A number sliding sideways mid-sentence pulls the eye off the point.
- **Text never jitters**: settled text is pixel-still [G11]; no drift on anything with text. Moving text is hard to read.
- **Narration stays on what matters**: no beats or spotlights about permissions, modes or setup unless the video is about
  them [check_story PLUMBING]. Terminals hold one framing; shorts cut and light lines instead of pushing.
- **Never cut text.** A crop or a camera push never cuts through a line: crops snap between lines (`textsafe.py`,
  `clip9x16.py`), the stage camera frames between lines on its own [CUTTEXT, G10]. When the named lines can't be whole at
  a legible size, show the real screen, then the same words verbatim in a labelled `.textcard` ([engine.md](engine.md)).
- **Margins**: nothing touches or overlaps. Cards keep 27 px (2.5% of the short side) inside their edges, pills 0.6 em on
  the sides, siblings >= 8 px apart, a screenshot's text 27 px from its card edge; the character never overlaps a card
  unless marked `data-layer` [PAD, OVERLAP].
- **Calm camera**: at most ~4 moves a minute (3 on terminals), never in and straight back out within 10 s, held framings
  hold still (no drift), and a push starts before the word it serves. Terminals hold one framing per stretch.
- **No magenta sync flash** on screen [G7]. **Readable fast-forwards**: nothing faster than real time unless silent;
  waits play as a labelled fast-forward up to x4, longer skips as a "Jump: N s later" chip over held stills.
- **Frame 0 carries the stake** or the number when the story has one (brief `hook_stake`) [HOOK]. Nothing sits empty
  while the voice speaks: a card showing only its headline for > 2 s fails [HEADONLY].
- **The source is the authority**: no new claims, no rounded-up numbers, no dropped caveats.
- **Readable text on its colour**: every label, HTML or diagram SVG, is coloured for the ground it actually sits on: WCAG
  4.5:1 under 24 px, 3:1 above [CONTRAST, fails the build].
- **Diagram look chosen per scene**: annotated / product / shapes / boxes, by what the scene has to explain
  ([engine.md](engine.md) "Choosing a diagram look").
- **The type is chosen by intent**, not keywords: a type the person asked for in any words wins, else the viewer's goal;
  record it in brief `intent`. `brief.py infer` and `route.py` are hints. Keyword matching alone picks the wrong type
  about half the time on the blind eval (`scripts/intent_eval.py`, [intent.md](intent.md) section 5).
- **Process**: ffmpeg runs with `-nostdin` (long runs through `scripts/ffrun.py`, a stall watchdog). Renders and takes
  run in the background (~2-3 s per second of video); wait for the notice, never poll in a foreground loop.

## Motion
The default motion language is in [brand-motion.md](brand-motion.md); a brand kit may override timing.
- Enter / Exit / Shift curves, 80-120 ms stagger in reading order [STAGGER], tilt <= 4 deg [TILT], typewriter on body
  text only [TYPEHEAD], shimmer grounds <= 50% [BGLOUD], grid-dark / ambient grounds on header slides only [GRIDLOOK].
  Captions keep the caption rules above.
- **Iris lead**: an iris transition eases in slowly, so it starts its whole length + 0.15 s before the beat and is
  complete before the first word. A late wipe reads as if the voice had been moved ([engine.md](engine.md)
  "Transitions").
- **Count from 0**: count-ups always start from 0 (`data-from` ignored) and a `.ui-bar` grows from 0 beside each number
  (`data-ease="count"`) [COUNTFROM]. A count that starts mid-way hides the size of the change.

## Cards and copy
- **No empty placeholders**: cards and text appear whole on their beat; never ghost boxes waiting on screen (empty boxes
  look broken, and ghosted text gets read before the voice reaches it). Fix EARLY by entering with the scene or placing
  absolutely.
- **Readable cards and openers**: cards left-aligned with an icon tile, a short bold title and one line (never centred
  multi-line titles); the opening card is logo + claim + one line.
- **One example thread**: the hook, problem and proof name the same example the product scenes show (brief `subject`)
  [check_story THREAD]. A hook about one thing and a demo about another feels like two videos. Sample titles and template
  copy are placeholders, never the subject.
- **Confident launches**: a launch or sign-up video says what the product does for the viewer; never argue a settled
  premise or lead with research, which gets one proof beat at most. Viewers of a launch want the answer, not the debate.
- **Social proof from the user's own material first**: their decks and readouts before the web; anonymize customers
  ("a global food-service brand") and keep the source's caveat; before/after numbers count from 0 with bars; surface any
  "ask the account first" note to the user.

## Footage and cursor
- **Footage frames on the primary ground** (`contrast`) are white and borderless with a soft shadow, never ink-backed with
  a hairline; trim 2-8 px off each edge when cutting a finished video into a tile so its own progress bar or edge line
  never shows as a notch.
- **Cursor: two shapes, one behaviour.** Web and desktop takes use the normal rounded arrow (it is what a real screen
  shows); the dart (tail/span 1.15, 35 px of a 1080 frame) stays for stage scenes and reels. Same motion everywhere:
  eased arcs, a dwell, a soft primary-colour click pulse; agent cursors keep their name pill ([cursor.md](cursor.md)).

## Reel exemptions
Type `reel` only ([styles.md](styles.md) type 10). A music-only teaser may use:
1. faster camera moves (a 0.4-0.7 s snap, pushes up to ~2x) on re-built vector UI only, never on recordings or stills;
2. moving headline chips (`data-ambient`, whole pixels; G11 skips them);
3. no captions when there is no voice (`data-caps="none"`);
4. a glow on light scenes (`data-ground="... glow"`), not counted as the hero gradient.

Everything else above still holds for reels (logo and claim on frame 0, wordmark outro, no cut text, margins, no shimmer
on body text, no layout shift unless declared, no blur unless the user asks, the brand palette with the character in its
own colours, every lint and gate). The lint fails GLOW / AMBIENT / CAMFAST on any other type.
- **HOLD**: in a reel nothing holds still > 2 s outside the closing card; a long still reads as a stall [HOLD, measured
  again on the render by review G7].
