# Workflow, in full

The detail behind SKILL.md's seven steps: every flag, path and worked example. SKILL.md has the short version and the
commands; read the step you are on here when the short version is not enough. Gate fixes: [fixing.md](fixing.md).
House style (the default rules; a brand kit's `house-rules.md` wins): [house-style.md](house-style.md). Types and looks: [styles.md](styles.md).

Seven steps. Each step names the one reference to read before doing it. On an unfinished video, run
`python3 $SK/where.py <dir>` first: it prints the step you are at (stale when a file it was built from changed later), the
exact next command and the human check; open your reply with its YOU ARE AT line.

### 1. Intake: infer, then ask at most 3 questions ([intake.md](intake.md))
```bash
python3 $SK/brief.py infer "<the user's request, verbatim>" --out <parent>/draft.json   # <parent>: the folder that will hold <dir>
```
It prints the guesses and up to 3 questions; `draft.json` keeps them (`inferred` / `assumed`). Correct the guesses from
context (flags in step 2 override the draft). Ask only what it could not infer and only what would change the video (source, type,
audience, platform), at most 3 questions, each with a default the user can accept with "go". If the request is clear,
ask nothing. The limit is for intake only: the story review, the voice pick and any spend are separate checkpoints.

**How the type is chosen: by intent, not keywords** ([intent.md](intent.md): a keyword can name the wrong
type; the viewer's goal does not). You decide, from the request, the conversation and the source:
1. **Asked, in any words**: "walk new users through connecting their bank account" is a tutorial, "just music and the UI moving,
   nobody talking" a reel, "something for Instagram" a vertical short. A type they asked for is always followed.
2. **Otherwise the viewer's goal**: understand an idea = concept-explainer; see the product do one thing = product-demo;
   get why, then see it work = slides-then-demo; do the steps = tutorial; know what's new = launch; feel old vs new =
   before-after; follow one thing across tools = multi-surface-story (full table and tie-breaks in intent.md).
Record it in brief `intent` and scaffold with `--type`. `brief.py infer`'s type and `brief.py route` (route.py content
signals) are hints that can be wrong: keyword matching scored 13/24 on the intent cases. Ask about the type only when two
goals are genuinely plausible. After editing intent.md, re-run the blind eval (`python3 $SK/intent_eval.py`, intent.md
section 5); `python3 $SK/test_intake.py` covers the hint functions only.

### 2. Pick the path and scaffold ([styles.md](styles.md))
Pick the type with [styles.md "Types at a glance"](styles.md); its "Built as" column names the path. Rule of thumb: recording
the real product means a demo path; everything animated is a stage path.

| Path | Scaffold | Read next |
|---|---|---|
| Stage | `zsh $SK/new_video.sh <dir> --from draft.json [--look diagram\|scenes] --title "Split the *bill* in one tap" --hook-stake "31.8% right" [--cta "..."]` | [engine.md](engine.md), [craft.md](craft.md) |
| Short | `zsh $SK/new_video.sh <dir> --from draft.json --type short-vertical` (`--format 4x5` or `1x1` for the LinkedIn feed) | engine.md, "Product footage" |
| Slides then demo | `zsh $SK/new_video.sh <dir> --type slides-then-demo --surface web`: one `brief.json` at `<dir>`, `slides/` (stage), `demo/` (no intro, same voice), `story.json` for `stitch.py` | styles.md, type 2 |
| Web demo | `bash $SK/new_demo.sh <dir> --surface web` (the user's own product at `--url`; its origin becomes `scope.json`; also an app inside an iframe) | [live-demo.md](live-demo.md), [cursor.md](cursor.md) |
| Desktop demo | `bash $SK/new_demo.sh <dir> --surface desktop` (the user's own macOS app, by name or bundle id; system apps refused) | live-demo.md, "Desktop app demo" |
| Terminal | `bash $SK/new_demo.sh <dir> --surface cli` (the user's own CLI via `--cmd`, never a shell; a real Claude Code session is a good example) | [story-demo.md](story-demo.md), "Terminal takes" |
| Story | `bash $SK/new_demo.sh <dir> --surface story`, then one sub-folder per surface | story-demo.md |

- A concept explainer scaffolds the `diagram` look: `gen_stage.py` (edit it, then `python3 gen_stage.py`; never hand-edit its
  `stage.html`), `cards.json` and `engine/diagram.py` + `diagram.css`. `--look scenes` gives the composed-scene stage instead.
- `--type` defaults to the draft's type, else `concept-explainer` (`concept` and `humour` are accepted shorthands); pass it for tutorial, launch, humorous-explainer or
  before-after. `--from` keeps what intake inferred (audience, platform, length, source, external); flags (`--audience --platform
  --length --source --external|--internal --proof --hook-stake --kicker`) win over it. `--title` takes one `*emphasised*`
  word; `--cta` is the call to action on the last card (default: the brand kit's `cta`; empty means no CTA card, so say so). `--format` defaults to the platform's aspect (LinkedIn 1:1,
  TikTok / Reels / Shorts 9:16). `--seed N` is optional: leave it out and each new video in a folder gets a different
  look. The kicker defaults to empty (never the style's name on screen).
- `new_video.sh` writes `brief.json`, the type's `beats.json` skeleton, `stage.html` with the intro and outro cards, and
  a private engine copy in `<dir>/engine/` (the brand kit bundled by `brand.py bundle`: bundle.css, brand.css, brand.json, fonts;
  refresh it from `$SK` to pick up engine fixes). No brand kit yet: run the brand-kit skill first (`python3 $SK/brand.py resolve`
  exits 3 when there is none); without one the video renders in neutral defaults.
  `new_demo.sh` writes the script, the demo plan and `live.json` with current defaults and prints the next commands
  (`--no-intro --brief ../brief.json` for the demo half of slides-then-demo).

### 3. Script, then a story review before any voice ([craft.md](craft.md))
- `beats.json` holds beats of lines. `say` is spoken, `cap` is the caption, `gap` is the hold after the beat.
- Story contract first: every beat gets `q` (the one question it answers for the viewer), `value` (why the answer matters
  to them) and `next` (why the next beat follows). A beat that can't fill all three has no job: cut it. Technical terms
  get a `plain` translation. `python3 $SK/check_story.py <dir>` lints this (every build runs it).
- Diagram look: each diagram beat also records `dlook` (annotated | product | shapes | boxes) and `dlook_why` (the scenario
  that picks it), written with the beats, before any stage work; the stage scene uses the same look (`scene(..., look=)`).
  engine.md "Choosing a diagram look"; check_story DLOOK warns on a beat without one.
- Write for the ear: short sentences, a hook in the first 5 s, numbers as spoken in `say` and exact in `cap`, the source
  in `_note`.
- Story review: give the `say` lines and each beat's `q` to a subagent that has not seen the source. Ask what it learned
  per beat, what was unclear and where it would stop watching. Fix the script until that review is clean, then show the
  user the script. No voice yet.

### 4. Voice ([voice.md](voice.md))
```bash
$SK/voice.py <dir>                                         # free Kokoro; re-voices only changed lines
$SK/voice.py <dir> --engine eleven --voice <id>            # ElevenLabs: prints the cost and a hash, voices nothing
$SK/voice.py <dir> --engine eleven --voice <id> --approve <hash>   # only after the user agrees to that cost
```
Rule: internal videos use Kokoro, synthesised at 1.0 (any other speed makes pronunciation and pace sound off; af_heart
reads ~150 wpm at 1.0); pace comes from `"pause"` after each line (per type: tutorial 0.55, explainers 0.45, shorts 0.3)
and `"gap"` after a beat, never from speed. The voice is `"kokoro_voice"` in beats.json, the one key everywhere. Write
`say` in the written form (SQL, API, CLI): `$SK/../assets/pronunciations.json` plus the brand kit's `voice.pronunciations`
respell it for Kokoro, captions keep it. voice.py
refuses a `say` with a raw id, a file name, snake_case, a path or an acronym the dictionary doesn't know (check_story SAY):
say what it is, or add the term to the dictionary.
Anything an outside viewer sees, social posts included, uses ElevenLabs on a paid plan, with the user's OK on cost. For
ElevenLabs (`eleven_v4` by default), voice 3-4 candidate voices on one short line and let the user pick by ear (you can't
hear audio); the pick gives `<id>`, and the first `--engine eleven` run prints the cost and the `<hash>` to approve.
Mark approved beats `"locked": true`. `zsh $SK/build_video.sh <dir> video` voices stage videos itself (Kokoro by default;
`TTS=eleven VOICE_ID=<id> APPROVE=<hash>` for ElevenLabs).
No voice (a `reel`, beats.json `"voice": false`, or `build_video.sh <dir> video --no-voice`): skip this step. The music sets
the clock: `music.json` (bpm, sections in bars), beats in bars, `bar:` / `beat:` / `sec:` refs in the stage, and the
arranged bed (`make_music.py --arrange`, built on demand) as the soundtrack (engine.md "Music-timed builds").

### 5. Build or record
Run the exact next commands `new_video.sh` / `new_demo.sh` print; the bullets below say what each path does. Machine
sharing: takes hold a recording lock. Before a heavy render outside the scripts run
`bash $SK/wait_idle.sh --for render`, before a take `--for take`; `--status` shows what holds the machine. Never `pgrep -f`.
- **Stage** ([engine.md](engine.md)): `zsh $SK/build_video.sh <dir> stills` renders one preview per beat into
  `<dir>/out/sheet.png`; `zsh $SK/final_sheet.sh <dir>` shows every scene in its finished state, where labels collide. Fix
  the layout (`zsh $SK/build_video.sh <dir> lint` prints every hard line), then `zsh $SK/build_video.sh <dir> video` in the
  background. Templates: `$SK/../assets/layouts/diagram/` (the diagram look: `gen_stage.py` on `python3 $SK/diagram.py`), `$SK/../assets/layouts/compose/` (the scenes look: composed 16:9 frames: stage, split, diagram, product; lint COMPOSE), `$SK/../assets/scenes/` (one focal visual each), `$SK/../assets/characters/` (the character: buddy by default, or the brand kit's own, with props). Product
  stills are OCR'd on every render: the camera frames between lines and held framings hold still; `NOTE CAM` prints push and text
  size. Crop stills with (s-1)/2 margin for a push of s, and with air for PAD (`textsafe.py cut --air 3`).
- **Motion graphics** (engine.md "Motion graphics"; reels, or any stage that needs them): the stage cursor (`.s-cursor`,
  eased moves, click ripple, drag, named agent cursors), word ink-in, a giant word settling into its slot, the corner iris,
  the mosaic ground, and the product-UI kit (`$SK/../assets/ui-kit/README.md`: search with typing, reasoning steps, answer table,
  node graph, modal + dimmer, count-ups) drawn originally with synthetic data.
- **Web / desktop** ([live-demo.md](live-demo.md)): explore, write the choreography (web) or steps (desktop)
  keyed to spoken words, rehearse until no MISSING / OFFSCREEN / LATE, take, then `python3 $SK/assemble_live.py <dir>`. Web takes:
  `node $SK/record_headless.mjs <url> choreo.js raw/takeN.mp4 --w 1280 --h 660 --scale 2 --delay 9000` (the defaults;
  `--prewarm <url>`, `--frame <sub>`). `clickWhen` / `moveWhen` for late content; point beside a label (`fx 1.05`).
  `"camera": "auto"` makes <= 4 moves a minute, leads each line's word and holds between moves.
- **Shorts and squares** (only when the short shows a product; a doc-based short is a plain stage): footage cut text-safe (`python3 $SK/clip9x16.py <take|still> --out footage/x.mp4 --size 1840x1840 --must
  "<named text>"`, stills with `python3 $SK/textsafe.py cut`) in a `.shot` card; record narrow for 9:16 (UI ~520 CSS px x DSF 2,
  Claude Code at 40 columns; styles.md); light lines with a `.mark` band (`textsafe.py mark`). Lints `STATIC`, `BAND`.
- **Terminal and story** ([story-demo.md](story-demo.md)): `term_record.py` records in the project folder at 110x32 (a normal terminal),
  after the user approves the printed command, using only the tools in `"allow_tools"`; render the cast with `record_headless.mjs 'term_replay.html?cast=terminal.cast'
  ... --serve <src dir> --w 1280 --h 660 --scale 1.375 --fit-el .win` (the window is the card on the ground, two layers only, rendered at the final pixels for crisp text; G12/G13 check both; it hides Claude Code's footer / status line under the prompt box by default; `&footer=1` keeps it); assemble with `"camera": "terminal"`. `edl_cut.py` retimes it to the
  voice (fast-forwards <= x4, labelled jumps, chips where no text is); `stitch.py` joins scenes under one music bed.

### 6. Review: gates, then an independent critic ([review.md](review.md))
```bash
$SK/review.py <dir>          # add --video out/x.mp4, --config live_desk.json or --story story.json as needed
```
Every gate must pass (exit 0). The fix for each is in [fixing.md](fixing.md).

| Gate | Checks |
|---|---|
| G1 | Screen before speech: no navigation inside a spoken line |
| G2 | Named things visible: no MISSING / OFFSCREEN / LATE in the take logs; spotlights >= 2.5 s, never inside a fast-forward |
| G3 | Continuity: every screen change has a cause (click, keystroke, typing, chip, slide, camera move, card, agent output) |
| G4 | Audio loudness -16 LUFS +- 1, peaks <= -1 dBTP, no dead air (silent and still) inside a beat |
| G5 | Captions + layout: <= 42 characters on 16:9 (26 on 9:16, 30 square), >= 1.2 s, one line; every hard stage lint line (SAFE, HEAD, HEADONLY, SPARSE, FOCAL, CAPOVER, DUPCAP, CUTTEXT, BAND, EARLY, HOOK, CAPS, MARKEDGE, PAD, OVERLAP; meanings in engine.md "Lint") |
| G6 | Safety: no secrets or tokens, no auth / identity / admin screens, no real people's personal data, no unfiltered customer / tenant list, synthetic data only, no undeclared redaction |
| G7 | Technical: no black stretch, no frozen picture, no magenta frame, the render finished |
| G8 | Transitions: no page that pops in within one frame |
| G9 | Camera calm: <= 4 moves/min (3 on terminals and spotlight cameras), no in-out within 10 s, no spotlight or label cut by the view |
| G10 | Clipped text: OCR finds no text line cut by a frame, crop or container edge |
| G11 | Text stability: settled text is pixel-still (no shimmer or creep while its words stay; characters excluded); G7 also fails an ink intro or closing card on a light or primary-coloured video |
| G12 | Card layers: a window's title-bar dots sit at its card's corner (two layers: the ground and the window; no dark page panel between) |
| G13 | Text sharpness: terminal text edge acutance >= 94% of the app screens' (same video, else 0.83) |

Review also prints craft numbers (wpm, named-text height, camera moves and drifts, cursor) and writes
`out/transcript.txt`. Then a critic by the fixed protocol in [critic.md](critic.md) (prompt verbatim: send the output of `review.py <dir>
--critic-prompt`, which fills every path and bundles the text inputs in `out/critic_inputs.md`; don't read critic.md to copy it): a fresh
`sonnet` subagent that did not build the video scores twelve rows and a PAIRWISE line from the strips, transcript, review.json and the pair sheet, Automatic
caps first, citing a frame for every score under 5. **A video ships only when every gate passes, it is at least as good as its nearest baseline side by side
(`python3 $SK/compare.py pair`, review.md "Pairwise baseline"), and every applicable row
scores >= 4.** A cause seen in two videos is a house-rule candidate (promote it to the brand kit); otherwise fix by the smallest unit.

On a failed gate or a row under 4: fix, re-render (or re-assemble), re-run `review.py`, then a NEW critic. Log every user
note: `python3 $SK/ledger.py <dir> add "<their words>" --units b3 --kind local` (`local` = one line, element or timing,
`structural` = wrong order, unclear value, padded runtime); close it with `python3 $SK/ledger.py <dir> set fb-001 verified
--render out/x.mp4 --at 41.2` after checking that frame. Two structural notes mean stop patching and re-plan the beats.

**Endings** (launch and reel by default; any type on request): `python3 $SK/endings.py <dir> --sheet` renders the five ending
templates for this video into `out/endings_sheet.png`; show the sheet, ask which one, then `python3 $SK/endings.py <dir> --pick
<name> --apply` and rebuild. Templates and the brief fields they read: styles.md "Endings".

**Promote review notes to rules** (end of every review round: a note fixed once should not have to be given twice).
`python3 $SK/ledger.py <dir> promote` lists this video's verified notes with no decision yet, each with a suggested rule sentence.
Show the list as ONE question, "make these permanent?": each note in the user's own words, the suggested rule, and a
default. Never promote without their yes. Yes: `python3 $SK/ledger.py <dir> promote fb-003 --rule "<rule>"` appends the rule
to the active brand kit's `house-rules.md` (the kit `brand.py resolve` finds, or the video's `engine/brand.json` `kit`)
and marks the note promoted; no: `python3 $SK/ledger.py <dir> promote fb-004 --no` (local to this video). Promote never writes
into the plugin's own files: they are read-only once installed. A kit's house rules win over
[house-style.md](house-style.md) for every later video made with that kit.

### 7. Export
```bash
$SK/export.sh <dir> <out-folder> [--video out/final.mp4] [--platform linkedin]
```
Writes `<slug>-<platform>-<aspect>.mp4`, a poster and a transcript into `<out-folder>` (any folder). It takes the newest finished MP4 unless `--video` names one; the platform defaults to the brief's.
Same name means overwrite: no version suffixes. Give the user the MP4 path. Embed it in a page only if asked.
