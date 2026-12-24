# Review rubric: score every render before anyone sees it

A video ships only when every **gate** passes. Scores (1-5) on the craft rows guide the next iteration. Run
`python3 $SK/review.py <dir>` for the automated checks (it reads the render, timeline.json and the take logs), then look at the
frames it extracts for the rows marked *eyes*.

| Project | Command | Gates that apply |
|---|---|---|
| stage explainer | `review.py <dir>` (render `out/<dir>.mp4`; `--video` for another) | G3-G5, G7, G9 (data-cam keys), G10 (G1/G2/G6/G8 n/a) |
| web take | `review.py <dir>` (live.json) | all |
| desktop take | `review.py <dir> --config live_desk.json` | all |
| EDL / terminal | `review.py <dir>` (live.json whose raw is edl.json's out) | all; G2 from the source takes' logs |
| story | `review.py <dir> --story story.json` | all; every scene's project is reviewed too |

`--report x.json` writes the report elsewhere (review a render without touching the project); `--warn-ok` exits 0 on warns.

## Gates (any fail = not shippable)
| # | Check | How | Pass |
|---|---|---|---|
| G1 | Screen before speech | shot log vs timeline: every page change lands before the line that describes it | no navigation chain inside a line's first 70% |
| G2 | Named things visible | take log `OFFSCREEN` / `MISSING` / `MISSED` / `LATE` counts; spotlight windows vs the EDL; *eyes* on the frame at each named noun | 0 / 0 / 0; no spotlight < 2.5 s or inside a fast-forward / faster-than-real-time segment |
| G3 | Continuity | stitch join similarity; scene detection on the render; every hard change has a cause | joins >= 0.95 unless declared (`app-switch`, `section`), no uncaused change |
| G4 | Audio | integrated loudness, true peak, **dead air** inside a beat | -16 +- 1 LUFS, TP <= -1 dBTP, no dead air > 1.5 s |
| G5 | Captions + safe zone + layout | stage lint (engine.md "Lint"): every hard line fails: SAFE, HEAD, HEADONLY, SPARSE, CAPOVER, DUPCAP, CUTTEXT, BAND, EARLY, HOOK, CAPS, MARKEDGE, PAD, OVERLAP, SHIFT, GROUND, PUSH, EDGE, DIAGRAM-FILL, NODE-SIZE, ORPHAN-CHIP (`NOTE ...` lines, FOCAL included, are advisory); captions are the engine's own plan (`render.mjs --plan`); format-aware (brief aspect, stage data-caps): box/stroke <= 42 chars on 16:9, 26 on 9:16, 30 on 1:1 / 4:5, >= 1.2 s, one line; pop 1-4 words, <= 26 chars; stage text inside the format's safe box (engine lint SAFE); never over the focal UI | all blocks |
| G6 | Safety | never secrets, tokens or API keys; never auth / identity / admin screens (sign-in, sessions, users and roles, API keys, billing); no real people's personal data; no unfiltered list of customer / tenant / workspace names; no customer names in a customer video; synthetic data only; no hiding unless the user asked (`user_asked_redaction`) | all |
| G7 | Technical | no black stretches, no frozen picture > 4 s outside a declared hold, no frame > 5% sync-flash magenta, render finished (no hang); the first and last frame (cards) are not ink when the body's ground (frame corner at 25/50/75%) is light or the primary colour (a video that lives on the primary ground keeps primary cards) | all |
| G8 | Transitions | per click / scroll, the render's frame-difference profile over the next 0.6-1.3 s | no ABRUPT change; pops (only a change inside one frame counts: eased scrolls don't), multi-stage paints and jump scrolls warn |
| G9 | Camera calm | camera keys (`out/camera.json`, `out/camera_meta.json`; stage: each `data-cam` element is its own camera) through `camera.moves` (drifts excluded) | moves/min <= 3 (terminal / spotlights cameras), 4 elsewhere, 6 for stage shorts under 60 s; no push pulled back (or pull pushed again) within 10 s; no spotlight block or label pill cut by the view; terminal / spotlights cameras: one push warns, more than one or any push under 1.2 s fails (pushes on live text read as jitter) |
| G10 | Clipped text | OCR (`ocr_find --all`) on the frame at 75% of every line, the middle of every camera hold and every spotlight | no text line touching the frame edge or a colour container edge (crop window, card, framed page) |
| G11 | Text stability (reviewers see even slight text jitter) | OCR once a second (caption band out); a line whose words and box (within 4 px) match at both ends of a second; full-res frame diffs inside its box: a frame changes it when > 0.2% of its pixels move > 24 levels across >= half its 8 column bins (a cursor touches 1-2); boxes over characters / props (engine `window.idleRects`) skipped | < 3 unstable box-seconds (>= 40% of a second's frames changing): 1-2 warn. Calibrated: an earlier export with scene drift measured 58 unstable; settled text with the drift off is pixel-identical |
| G12 | Card layers (only TWO boxes: the ground and the window; a card inside a card reads as clutter) | a frame every 2.5 s: each red title-bar dot with its yellow neighbour (hue ratios, so a spotlight's dim still matches); scan left and up from it to the video ground | the dot sits <= 8 radii from its card's left and top edge (a window card: ~3.7 / 3.2; a window in a dark page panel: ~38 / 9). n/a without window chrome |
| G13 | Text sharpness (soft terminal text was the most-noticed resolution flaw) | same frames, OCR'd text boxes 10-40 px tall (caption band out): edge acutance = mean of the steepest 2% pixel steps / the box's 2-98% contrast; median per frame | window frames' median >= 94% of the app frames' in the same video (>= 3 of them), else of 0.83 (crisp app screens); < 97% warns. Calibrated: renders at device scale 2 without the sharpening fix measured 91-93% (fail) |

Without the OCR helper (Linux, or a Mac without the Xcode command line tools) G10, G11, G13 and Legibility are `n/a` and
review.py prints a note: check the frames by eye for cut or shaking text.

**Causes (G3).** A click, a cursor move that scrolls its target into view, a logged scroll, typing (web `type` steps, desktop
`type`), a keystroke or approval chip (`action` or `chip` on an EDL segment), a fast-forward chip, an app-switch slide, a
camera move, a spotlight, an intro or closing card entrance, a stage trigger. Terminal takes used through an EDL also count the cast's
keystrokes, the `events.jsonl` typing spans (`X_start` .. `X`) and **the agent's output** (a reply or a permission prompt
appearing is what changes a terminal). review.py finds the cast and events next to the EDL source, behind symlinks, or
through edl.json `"cast"` / `"logs"`.

**Dead air (G4), not silence.** A pause over 1.5 s inside a beat is fine while the screen visibly changes: a click and the
page it opens, typing, a scroll, a camera move, the cursor travelling. It fails only where more than 1.5 s is silent AND
still (frame difference under 0.2% of the picture and no click / typing / scroll / camera / move window). A navigation gap
sized to its clicks passes; a gap spent waiting on nothing fails. Pauses between beats are not judged.

**Freezes (G7).** ffmpeg's freezedetect can't see the post-drawn desktop cursor (18x22 px in a 2560 px frame), so a
stretch is frozen only where the picture is still AND the shot log shows no move, click, scroll or typing AND no declared
hold (intro / closing card, an EDL range at speed < 0.5) covers it.

## Craft metrics (printed, and in review.json `craft`)
Measured on an early battle-test round of renders, which set the thresholds in review.py:

| Metric | How | Round 1 (hard cuts, legacy cursor) | Aim |
|---|---|---|---|
| Transition pop | largest one-frame change in 0.6 s after a click, share of the framed 1080p picture | 0.08-0.15 (a nav click 0.14, a tab switch 0.15) | < 0.08 (soft transitions measured <= 0.07); >= 0.12 is ABRUPT (G8 fail) |
| Multi-stage paint | separate bursts of change (> 2%, then calm) within 1.3 s of a click | 2-3 on SPA tab / iframe loads | 1 |
| Jump scroll | vertical shift > 40% of the page height within 0.4 s (row-profile match) | none detected | none |
| Cursor peak speed | from the shot log and the motion model (legacy: 0.7 s ease-out whatever the distance) | 3363-4201 px/s on 600-1060 px hops | <= 3000 px/s (distance-scaled moves: ~2900 at 1000 px) |
| Whips | hops >= 600 px in < 0.8 s | 2 per video | 0 |
| Dwell before click | cursor at rest on the target before the press | 0.10 s (web), 0.15 s (desktop) | >= 0.25 s |
| Moves per minute | cursor moves incl. click travel / narration minutes | 15-17 | <= 20 |
| Unnamed idle moves | moves not followed by a click whose label is not spoken within -2.5..+1.5 s | 1-8 (noisy: label words vs narration) | look at each one |
| Named-text legibility | OCR height of the largest on-screen line sharing a content word with the narration line, % of the short side (caption band excluded) | an earlier terminal demo 1.9%; web takes at `--w 1280` 1.7-2.2% | >= 2.6% (`craft.legibility`; `under_2_6` lists the misses) |
| Camera moves vs drifts | `camera.moves`: a zoom slower than 0.012 z/s with no pan is a drift, not a move; pushes exclude drifts | an earlier terminal demo: 15 "pushes" were 10 + drifts | <= 4 moves/min (3 terminal), no in-out within 10 s |

Cursor metrics come from the shot log (the cursor follows it exactly: travel, dwell, `named`), not from tracking pixels;
n/a for stage and EDL renders; a story merges its scenes' cursor metrics.

**Frames for the critic.** review.py writes `out/review_frames.png` (a frame at 75% of every line, with its caption),
`out/review_strip.png` (first and last frame and both sides of every transition: beat boundaries, stitch joins, intro /
outro / section cards, before / during / after every camera move; at most 12) and `out/transcript.txt` (`[m:ss.s] line`, rewritten
every run so the critic never reads a stale one; skipped with `--no-frames`). Give the critic both plus the brief and this rubric. Shorts also print static stretches
(> 3 s without a visual change) under craft. A series: run `python3 $SK/distinct.py` on the sibling folders.

## Craft (scored by the critic, ship at >= 4 on every applicable row)
The rows (Hook, Story, Pacing, Camera, Cursor, Transitions, Brand, Legibility, Format fit, Distinctness), what a 2, 3, 4
and 5 look like with measurable criteria, the calibration anchor descriptions and the critic protocol live in
[critic.md](critic.md). Use that file verbatim every round: a different prompt or different inputs make scores
incomparable. Kokoro word timings are estimates (+-0.15 s), so per-line wpm on short lines reads high: judge the median.

**Critic protocol (short).** One fresh `sonnet` subagent per video per round, never the builder; inputs are critic.md (with
its anchor descriptions), brief.json, `out/review_strip.png`, `out/review_frames.png`, the transcript, review.json, and for a series
distinct.py plus the siblings' strips; every score under 5 cites a frame timestamp; output ends with one
`SCORES: H/S/P/Ca/Cu/T/B/BM/L/F/D/R` line.

## Report
Write `<dir>/review.json` (review.py does) and a one-line verdict per gate in REHEARSAL.md. Fix by the smallest unit
(feedback ledger); a gate that fails twice for the same reason is a skill bug: fix the script or the doc, not the video.

## Pairwise baseline (ship bar)
Gates say a video is not broken; the critic says how good it is; the pairwise test says it is not WORSE than what the user
already liked. Run `python3 $SK/compare.py pair <new.mp4> <baseline.mp4> --out <dir>/out/pair --project-new <dir>
--project-base <baselineDir>`; it measures both (type scale, density, fill, cuts, camera rate and max zoom, held drifts,
text stability, cursor) and prints a row verdict (ok / LOSS) plus a pair sheet. Any LOSS, or a critic PAIRWISE "worse"
on look, motion / zoom, cursor or text stability = not shippable. Voice is not compared.

**Baselines are the user's own liked videos.** Keep each export the user approved, with its project folder, and pick the
nearest one by kind. The first approved video of a kind becomes that kind's baseline; until one exists, say that the
pairwise test was skipped and let the gates and the critic rows decide.

| New video | Nearest baseline |
|---|---|
| web / desktop demo, slides-then-demo (demo half) | a liked web-app demo recorded at 1280x660 @2 |
| launch / product story, desktop app | a liked product story or launch demo |
| terminal / CLI tool (the user's own CLI) | the terminal scene of a liked CLI demo (~110 columns, one held framing) |
| concept explainer, humorous explainer, slides | a liked concept explainer (editorial layouts, thin-line diagrams) |
| reel (music-only teaser) | a liked reel |
| launch with a voice | a liked voiced launch |
| short / vertical (9:16, 1:1, 4:5) | type rows: the short-form band, not a 16:9 video (styles.md short-vertical "Type for phones": body 28-44 px, title <= 100 px; cards and pop captions out of the body median; `compare.py` applies it to any W <= H video); camera / stability / cursor rows and the by-eye sheet: a liked concept explainer or web-app demo |

Calibration (from the battle-test rounds): an over-scaled round lost on type scale (a stage title OCR 111 px vs 41-61, demo
UI 64 vs 34-41, terminal body 36 vs 22) and on text stability (16-67 unstable box-seconds); baseline demos pass G11 (0);
older stage baselines did NOT (176 and 524: they had a scene drift), so for text stability the bar is zero, stricter than
the baseline.
