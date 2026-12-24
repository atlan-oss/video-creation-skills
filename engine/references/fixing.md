# Fixing complaints

Read this when a review gate fails, a critic row scores under 4, or the user describes a symptom in their own words.
Find the gate or the row, apply the fix, re-render (or re-assemble), re-run `review.py`, then a NEW critic.

## Gates at a glance
Every gate must pass (`review.py` exits 0). Full method and thresholds: [review.md](review.md) "Gates".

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

## Complaint, cause, fix
The user describes the symptom in their own words; find the row.

| Complaint | Usual cause | Fix |
|---|---|---|
| "The highlight is off-aligned" (spotlight on a terminal or long reply) | the `find` text no longer matches THIS take (a re-take changed a count: "51 times" became "70 times"), and the old matcher boxed every row to the bottom of the screen; or a two-row sentence got a one-row box | assemble_live now stops with `last not found` / `the outline cuts through the row` (fatal; `"optional": true` skips a spotlight on purpose): copy `find` from the OCR of `out/spotN_frame.png`. Wrapped rows join automatically (`"wrap": false` to opt out). Check `out/spotlights_sheet.png` at full size before the critic |
| "Ensure text is readable based on the colour" (a diagram label dark on a dark or primary ground, green or amber text on the primary colour, a faint grey label on a tinted box) | the text colour was chosen for a different ground | stage lint `CONTRAST` (HTML and SVG text, 4.5:1 small, 3:1 large) names the text, its colour, the ground and the ratio; pick the colour for that ground, or move the scene to a light ground (dark grids are header-only) |
| "Text is not visible on the coloured background" (a url bar, a label in a light card on a contrast video) | the light card's chrome still reads the video's `--bg` / `--muted` (the primary colour) | stage lint `CONTRAST` names the text and its ratio; set the container's own tokens. base.css now keeps `.browser` chrome light on contrast videos; add class `mac` for the window dots |
| Abrupt change, "where did that come from?" (G3, G8) | a page swaps in one frame, or the screen changes with no visible cause | `"transitions": "soft"` in live.json (default) dissolves into the settled page; prewarm tabs; declare app switches as slides |
| Rushed, screen behind the voice (G1) | a chain of navigation clicks lands inside the spoken line | raise that beat's `gap` to the chain length + 1 s and start the chain earlier; desktop `bash $SK/deskdrive.sh rehearse steps.json --press` prints LATE before any take |
| "The screen has cut text", words cut at an edge (G10, CUTTEXT) | a crop or a push through a line | crop to whole lines (`textsafe.py crop <still> --aspect W:H --must "<text>"`, `clip9x16.py --must`), let the engine frame between lines (default), or a labelled `.textcard`; terminals: `"camera": "terminal"` |
| "Zoom in and out is painful", jumpy camera (G9) | pushes on every subject, in-out within 10 s, a 110-column terminal pushed to be legible | re-assemble with the current camera (`"camera": "auto"` web, `"terminal"` CLI); record at the natural 1280x660 @2 (a few gentle pushes <= 1.35x) or 90x24 so the camera stays calm |
| A push lands after its word | the camera keyed to the cursor's arrival | re-assemble: camera.py leads the cue (`tc` in the shot log) and the line's first word |
| Text tight to a card edge, a pill touching its card, a character over a card (PAD, OVERLAP) | no inner padding; a still cut without air; an illustration sharing a cell | pad the box (27 px cards, 0.6 em pills), re-cut stills with `textsafe.py cut --air 3`, give the character its own column |
| The illustration is a flat icon that never changes | a hand-drawn static figure | the character (buddy by default, or the brand kit's own; `$SK/../assets/characters/`) as narrator, guide or the agent who struggles, a state or pose per beat (`data-poses`), with props |
| "envelope.js is stale" at setup, or the character glows while nobody speaks | the voice or timing changed after `envelope.js` was written | `python3 $SK/envelope.py <dir>` (build_video.sh does it when the stage uses the character); a character that is not the speaker: `data-voice="off"` |
| A scene opens on a small label, or shows only its headline while the voice talks (HEAD, HEADONLY) | the headline or the visual enters on a later word or line | trigger the headline on the line itself (`data-at="b2_0"`); give the line a focal visual entering on its words (`$SK/../assets/scenes/`) |
| "0.0%" before a count, a push sliding over the browser bar, fonts wrong | an old private engine copy | refresh `<dir>/engine/` from `$SK` (engine.js, base.css) and re-run `python3 $SK/brand.py bundle <kit> <dir>` (bundle.css, brand.css, brand.json), then rebuild |
| Jittery, shimmering or "swimming" text | text on a layer that moves or scales continuously: the old scene push (`.kb` 1.0 -> 1.03), card / text-card / held-screenshot drifts, a live or terminal hold drift, a sub-pixel character bob | refresh `<dir>/engine/` from `$SK` (no drifts; bob and entrances on whole pixels) and re-render; live and terminal: re-assemble (`DRIFT_HOLD` / `"terminal_drift"` 0); remove any `data-cam-drift` / `data-kbz` on a picture with text; check two consecutive full-res frames: settled text must be pixel-identical (engine.md "Text never jitters") |
| Magenta flash, permission prompts, or text racing past in a terminal video | an old take or an old EDL | re-run `edl_cut.py` and `assemble_live.py` (refuse magenta and faster-than-real-time; skips over x4 become a "Jump" chip); a DECLINED line in the take log means the tool asked for confirmation: change the plan and re-take |
| Narration too fast or too slow, "audio speed seems off" | a `tts_speed` off 1.0 (Kokoro sounds stretched or rushed) | keep `tts_speed` 1.0; raise `"pause"` (after each line) or `gap` (after a beat), split long lines; then `voice.py <dir>` |
| "Pronunciations seem off" | Kokoro reads acronyms, ids, file names and hyphenated respellings literally | write the term plainly in `say` and add it to the brand kit's `voice.pronunciations` in brand.json (whole word -> respelling; generic tech terms live in `$SK/../assets/pronunciations.json`); never speak ids or file names (check_story SAY) |
| "Everything seems more zoomed in", "the font size had increased and the image size had increased", "earlier versions were more classy" (critic Restraint, pairwise LOSS) | over-scale: an 880x454 @3 app capture, 78-90 column terminals, stage titles 96-160 px, auto-fill growth, crops blown up | the house style (craft.md): 1280x660 @2 captures, 110x32 terminals, `--t-title` 64 px, no growth, the whole screen in its frame; run `compare.py pair` against the nearest baseline |
| Something "moved abruptly" when another element appeared (SHIFT) | a late sibling or a count changing width re-flows the row | reserve the final layout from the scene's start (ghost the late element, `font-variant-numeric: tabular-nums` and a fixed width for counts) or ease the move >= 0.4 s |
| A black closing (or intro) card in a primary-coloured or light video (GROUND, G7) | an ink card design | refresh the engine; live demos pass the frame colour to cards (assemble_live `card_ground`, default the frame), stage videos on light themes pick light / paper / sting cards, contrast videos paint the primary colour |
| A beat or spotlight about permissions, modes or setup (PLUMBING) | narration about tooling mechanics | cut it; narrate the viewer's question, the choice and why it matters |
| Terminal video "keeps zooming in" (G9) | spotlight or manual pushes on terminal footage | `"camera": "terminal"` holds one framing; spotlights outline only (`spot_push` off) |
| "Weird zoom ins" in a short (PUSH) | camera pushes on product cards | cut to a tighter crop and light lines with `.mark` bands; at most one push, eased >= 1 s |
| Random click, cursor wanders | a move or click the voice never names | delete the step or name its target in the line; review.py's "unnamed idle moves" lists them |
| The cursor whips across the screen | a fixed short move over a long distance | choreo_lib scales moves to distance on an eased arc and dwells 0.3 s (re-take; desktop re-assembles) |
| Named thing not visible (G2) | the target is off screen, below the crop or not loaded yet | scroll it in, a longer `"wait"` for late content, a spotlight >= 2.5 s; check `review_frames.png` |
| Render hangs or never finishes (G7) | an ffmpeg deadlock, stdin, or a foreground timeout | renders go through `ffrun.py` (stall watchdog); `-nostdin`; `run_in_background` |
| "All our videos look the same" | same type and seed reused | scaffold with `--type` and a new `--seed` (or omit it); `distinct.py` lists the pairs that look alike |
| Short looks empty, small text, nothing moving | an explainer layout at 9:16 | shorts scale (type ~2x, `data-fit-grow`), `data-motion="kinetic"`, a text-safe clip in a square `.shot` (`footage/`); fix every `STATIC` and `BAND` line |
| Two captions at the slides -> demo handoff | `demo_first.png` grabbed from the finished demo (burned caption) | use the demo's `out/first_frame.png` (uncaptioned) |
| A reel's music doesn't land with the picture (drop late, cut between sections) | beats and sections disagree, or seconds refs drifted | give beats the same bars as the sections (`beatmap.py show <dir>`), key changes to `sec:` / `bar:` refs; voiced videos: `"at"` anchors in music.json |
| Cursor name pill touching a card (OVERLAP "cursor pill") | the click lands where the pill (24 px right, 28 px below the tip) straddles an edge | click near the box's lower right so the pill sits clear, or inside with >= 8 px (`$SK/../assets/ui-kit/README.md`) |
| Captions too long or flashing past (G5) | a `cap` that splits into blocks over 42 characters or under 1.2 s | shorten the `cap`; G5 lists each bad block |
| Captions read like a meme on a light slide | stroke captions on a light ground | `data-caps="box"` (the scaffold does this; the `CAPS` lint fails it) |
| Too quiet, echo, sounds different from the sample (G4) | an old peak-capped or dynamic mix; `eleven_v3` on long beats | re-run `mux.py` or `assemble_live.py` (one linear gain to -16 LUFS, a limiter only on peaks; no re-voice); `eleven_v4` (default) |
| "Something got cut" | an element settles less than 1.6 s before its scene leaves | `build_video.sh <dir> lint`; trigger the element earlier or raise `gap` |
| "A lot of blank space": a small block in a corner, the right half or bottom third empty (COMPOSE) | content placed top-left at its natural size; a small character beside a row of small cards | compose the frame around one visual from `$SK/../assets/layouts/compose/` (stage, split, diagram, product) on one grid; the character at character size with a prop; never grow fonts to fill (an over-scaled round regressed exactly this way) |
| A truly empty scene: a headline alone, or < 20% of the safe box (SPARSE) | nothing on screen carries what the voice says | a restrained visual from `$SK/../assets/scenes/` (big number, before/after, step flow, statement + icon); the engine auto-grows `.kb` (`data-k` fixes it) |
| Vertical text hidden by app UI | content outside y 285..1520 on 9:16 | the lint prints `SAFE ...`; move it up or shrink it with `data-fit` |
| Can't click inside an embedded panel (an editor, a checkout, a docs widget) | it is an iframe in the app | `--frame <url-substring>` and steps with `"in": "frame"` ([live-demo.md](live-demo.md)) |
| Wrong number on screen | the script drifted from the source | re-check every figure in `say`, `cap` and the stage against the source |

Changing the stage costs nothing. Changing a `say` line re-bills only that beat on ElevenLabs, and paid clips are reused
while the text is unchanged: keep `clips/*.mp3` and `*.align.json` with the project.
