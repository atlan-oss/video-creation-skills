# Live web product demo

A narrated recording of a real web app, driven by the agent on the narration's clock. Use it when the user says
"don't mock", "demo the product", or "screen recording". The user's own web product at the address they give (`--url`, which becomes the demo's `scope.json`) works: a budgeting app, an
onboarding flow, an admin-free settings page.

## What makes a demo good (research)
- **Promise in the first seconds.** The steepest drop is at the start (Wistia "nose": -4.9% on 1-2 min videos, -17% on
  5-10 min). Open on a narrated slide that states the stake, then show the product.
- **Short.** 1-2 min for a landing page or share link, 30-60 s for social, 3-5 min only when the viewer opted in.
  Vidyard: 66% finish under 1 min, 56% at 1-2 min, 50% at 2-10 min.
- **Minimum screens.** Cut login, loading and navigation that doesn't prove the promise.
- **Zoom with intent.** Push in on the one thing being said (a paragraph, a menu), not constantly. Long lists stay at full frame.
- **Captions on.** Many viewers watch muted. One caption line at a time, never overlapping.
- **Real product, real state.** Never fabricate a screen. Keep internal-only status off screen by choosing what to show.
Sources: wistia.com/learn/marketing/engagement-graph-learnings; marketingprofs.com (Vidyard 2023 benchmarks);
supademo.com/blog/demo-video; vidpros.com/saas-explainer-video; captions.ai/use-cases/product-demo-videos.

## Pipeline
0. **Scaffold**: `scripts/new_demo.sh <dir> --surface web|desktop|cli|story --url|--app|--cmd <the one product> [--brief <brief.json>] [--no-intro]` writes
   scope.json, beats.json, intro/, steps.json (or steps.py / scenario.json + edl.json), brief.json, live.json with the current defaults (Kokoro at tts_speed 1.0, pause 0.45, gap 1.2, no
   redaction, prewarm, soft transitions, limiter auto, spotlights) and prints the next commands.
1. **Read the page**: `node scripts/explore.mjs <url> <prefix> [steps.json] --w 1280 --h 660 [--frame <url-substring>]`
   (headless, demo profile: screenshot + visible text after load and after each step; the same step file as a take, without
   times; `"pause"` = seconds to wait after a step; killed after `--timeout` s). Always pass the take's `--w/--h` (explore and rehearse default to 1280x660, the take default): layout changes with width.
   Tabs, sections, menus, exact labels. **Iframe apps** (a reports module served from `api.example.com/reports/ui` inside
   `app.example.com/.../reports`): explore through the app with `--frame reports/ui`; each snapshot gets a FRAME
   section and steps with `"in": "frame"` run inside it. The frame's address is another origin: add it to `extra_origins` after the user confirms. The frame's standalone URL fails ("could not get a token from the
   sign-in service": it takes its token from the host app). Many lists take a query parameter (`&q=groceries`): try it before
   typing into a search box. Write `beats.json` from what the page says. If the product has an API or a connector in this
   session, use it to pick a good example record (e.g. which budget has the most categories) before you click through hundreds.
2. **Voice first**: `scripts/voice.py <dir>` (free Kokoro; `--engine eleven --voice <id>` for ElevenLabs behind the spend
   gate). It voices `<dir>` and `<dir>/intro` and writes timeline.json with its `clips`. The narration fixes the clock.
   Voice the opening-slide hook separately in `<dir>/intro/` so re-recording never shifts the take. voice.md has the
   Kokoro setup and per-line `tts_speed`.
3. **Steps**: write `steps.json`, plain data keyed to spoken words (`"at": "t3_1@bind"`). The format, the fixed actions and
   the finders are under "Steps" below; `node scripts/demo_steps.mjs <dir>/steps.json` checks the file and prints each
   step with its time. `move`/`click` scroll a target inside `main` that sits within 70 px of the bottom or 60 px of the top
   to ~230 px from the top first (logged as a `scroll` shot); `"scroll": false` points at it where it is (a scroll once
   changed the scene's final frame).
   **Iframe apps**: give the frame's steps `"in": "frame"` and record with `--frame <url-substring>`: the recorder hands them
   to the iframe on the same narration clock as soon as the frame is ready (LATE if it isn't by its first step) and
   merges both shot logs. Hand the cursor over: `hide` in the top page as the frame opens, `place` + `show` as the
   frame's first steps. Same-site and cross-site frames both work.
   Steps with negative times run in the pre-roll before the flash: visit every tab once there so each renders instantly on
   cue (record with `--delay 14000`). `"page": {"prewarm": ["Details", "History"]}` does the same: each tab waits until no
   skeleton, spinner or `aria-busy` shows and no resource loaded for 0.7 s, and the page must settle again before the flash,
   else the take log says `prewarm: ... NOT SETTLED`.
4. **Rehearse** without recording: `node scripts/rehearse.mjs <url> steps.json --w 1280 --h 660 [--frame <sub>]` runs every step on a compressed clock, prints
   what each move/click hit (MISSING = fix the target) and screenshots every click into `out/rehearsal/`. Exit 1 on any
   miss. Fix every miss and log runs in REHEARSAL.md.
5. **Capture**: `node scripts/record_headless.mjs <url> steps.json raw/takeN.mp4` ("Headless take" below). The user keeps their screen.
6. **Assemble**: write `live.json` (raw, bg, margin, intro, zooms) and run `scripts/assemble_live.py <dir>`. It finds
   the magenta flash, trims onto the narration clock, insets the page on the brand kit's `frame` colour with equal margins, adds the
   narrated title slide with a crossfade, burns non-overlapping captions, applies zoom keyframes, and mixes the voice
   with the explainer audio chain (tail_cut included).
7. **Check**: sample frames across the timeline (slide, each push-in, the end) and look at them.
   Then `export.sh <dir> <web-dir>`.
8. **Clean up**: delete rejected takes and cut the kept take before anything that is not the product (the terminal comes
   front when the user returns).

## Scope: what a demo may touch
Recording is off by default. The user turns it on for one demo by naming one product; `new_demo.sh` writes it to
`<dir>/scope.json`: `{"recording": "on", "surface": "web", "product": "https://app.example.com", "extra_origins": []}`.
Every recorder, rehearsal and explorer reads that file first. No file, `"recording"` not `"on"`, another surface or another
product: it refuses (exit 4) and opens nothing. Never edit scope.json to get past a refusal: tell the user what was refused and ask.
- **Web**: the address must be on the product's origin. The page may call only that origin and `extra_origins`. From
  anywhere else it may only load pictures, fonts, styles, scripts and media that it asks for itself. Pages, frames,
  form posts, data calls, sockets, workers and new tabs elsewhere are blocked and listed in the take log.
  **An app whose API, sign-in token refresh or embedded page is on another address breaks until that address is in
  `extra_origins`**: read the blocked list, show the user the exact addresses, add only the ones they confirm.
  Shared workers and service workers are switched off in a take; an app that needs one falls back or is not recordable.
  Test servers count too: `http://localhost:3000` must be the product. Local files (`file://`) are not recorded.
- **macOS app**: only the named app; system, terminal, password and Finder windows are refused.
- **Command-line tool**: only the named program, run directly (story-demo.md).
- **Passwords**: the web runner refuses to type into password, one-time-code and card fields and to click a sign-in button, and
  the terminal recorder stops at a password prompt. In a macOS app nothing in code recognises such a field: never plan a step that
  signs in or types a password there.

## Steps (web): the fixed list of actions
`steps.json` is data: `{"page": {...}, "steps": [...]}`. No script, expression or function is accepted; an unknown key, action or
finder is refused with the allowed list (exit 4). Example: `assets/template_live/steps.json`.
- **When**: `"t"` (narration seconds; negative = pre-roll) or `"at"`: a line `t2_0`, its end `t2_0$`, a spoken word `t2_0@name`
  (`"nth": 1` for its second use); plus `"offset"` seconds. Times come from timeline.json beside the file.
- **Where**: `"in": "frame"` for the `--frame` page, else the top page.
- **Target**: `{"find": "<finder>", "text": "<label>"}`, with `"nth"` when several match, `"css"` to narrow to elements matching a selector.
  Finders: `btn` (buttons, links, button-like toggles), `tab` (top tab bar), `roleTab`, `navItem` (left nav), `menuItem`, `acc` (accordion), `row` (row or card by
  title), `fileRow`, `leaf` (exact text), `text` (exact text, any element), `has` (contains), `node` (graph), `jsonKey`, `main`, `css`.

| `do` | Keys | What it does |
|---|---|---|
| `show` / `hide` / `place` | `x`, `y` for `place` | the drawn cursor |
| `move` | `target`, `fx`, `fy`, `scroll`, `as`, `wait` | eased move. `fx > 1` parks the tip right of the element: point beside a label, never on its text. `as`: the word the voice uses for it (cursor.md) |
| `moveRow` | `section`, `row` | move to row n of an open accordion |
| `click` | `target`, `scroll`, `dwell`, `wait`, `then` | move, 0.3 s dwell, one click. `then`: steps to run right after it, e.g. a scroll that must follow a tab switch |
| `type` | `target`, `text`, `every` (ms per key), `wait` | types into a normal text field |
| `key` | `key` | Escape, Enter or an arrow |
| `scroll` / `scrollTo` | `by` px, `target`, `speed` / `target`, `pad` | eased scroll; `scrollTo` puts the target `pad` px under the top: no half-cut line above it |
| `select` | `target` | selects its text (a hand-off without a copy action) |
| `open` | `hash` | a `#...` address of the same page |
| `settled` / `wait` | `max` / `secs` | wait for the page to finish loading / a fixed time |

A target that is not there yet (after a search, a load, a tab switch) is waited for: `"wait"` seconds, default 6, then MISSED in the log.
`page` keys: `main` (selector of the scrolling column), `prewarm`, `home`, `accent` (cursor pulse colour), `fake_copy` (a
"copy" button works without touching the clipboard), and, only when the user asked for hiding, `hide_text` /
`hide_after_heading` with `"user_asked_redaction": true` (without it they do nothing; `assemble_live.py` warns).

## Headless take
One-time setup: open a dedicated profile visibly and let the user sign in themselves
(`Google Chrome --user-data-dir=~/.config/explainer-demo-chrome --use-mock-keychain <url>`), then close only that instance.
Each take: `node scripts/record_headless.mjs <url> steps.json raw/takeN.mp4 [--prewarm <url>,<url>] [--frame <sub>]`
(defaults `--w 1280 --h 660 --scale 2 --delay 9000 --tail 4`): the natural app scale (reviewers found smaller viewports
looked zoomed in and unpleasant; 880x454 @3 looked browser-zoomed). A 14 px label reads ~1.8% at full view and
~2.4% after a gentle push; scale 2 leaves 1.45x of headroom without upscaling. It writes `raw/takeN.log` itself (review.py reads
MISSING / MISSED / LATE from it), `raw/takeN.shots.json` and `raw/takeN.meta.json` (`w`, `h`, `scale`: assemble_live takes
the capture scale from it; without it, it guesses and says so), visits `--prewarm` URLs first and waits for
network idle before arming. It also writes `raw/takeN.steps.json` (the steps as performed) and lists every request the
scope lock blocked. The take holds the recording lock and first waits up to `--wait-busy` s (900) for heavy renders to end
(see "Machine sharing"). This runs the steps
in headless Chrome with the same profile and captures frames over CDP. There is no debugging bar, no Dock, no pointer
parking and no hands-off window. Then run `assemble_live.py` as usual.
Known limits:
- Sharpness: the recorder launches with `--force-device-scale-factor` = `--scale` and PNG frames. Without the flag,
  screencast frames come back at CSS size (JPEG) and look pixelated once upscaled into the frame and push-ins.
- Frames can arrive slightly out of order, so the recorder sorts them.
- Screencast sends frames only on change; the recorder holds the last frame until it stops, so the final hold is covered.
Never enter credentials for the user. If the page lands on a login screen, the recorder stops and says so.

## Machine sharing (takes and renders)
A take records on the wall clock; a heavy render running beside it makes frames late and the take drifts off the narration.
Takes (record_headless, term_record) hold `~/.cache/video-creation-skills/recording.lock`; `scripts/ffrun.py` waits for
it before every long ffmpeg run and counts rising CPU time as progress (a slow first frame is not a stall). Before a heavy
render outside ffrun: `scripts/wait_idle.sh --for render`; before a take by hand: `--for take`; recorders call
`--take-begin "<what>"` / `--take-end`; `--status` prints the lock holder and the renders running. Never wait with
`pgrep -f <script>`: it matches other agents' own wait loops (three agents once waited on each other with nothing recording).

## Desktop app demo (Tauri / WKWebView / native window): deskdrive
Use when the product to show is a desktop app: the user's own macOS app by name or bundle id (`--app`, e.g. `com.example.notes`, written to scope.json; system, terminal and password apps are refused).
A project holds steps.py, live.json and REHEARSAL.md.
The machine must be free for the take (the app has to stay frontmost); nobody touches it until the take ends.
1. **Explore**: `scripts/deskdrive.sh windows` (marks the window holding the AXWebArea), `deskdrive.sh dump [--all]` (labelled
   AX elements, window-local px), `deskdrive.sh press <AXRole|*> "<label>" [--exact]` (one guarded, verified press). Labels
   are the AX title/description, or the control's child text. Run them in the demo folder, or add `--demo <dir>`: without a
   scope.json that names the app they refuse.
2. **Steps**: write a `steps.py` keyed to spoken words (`at('t3_1@bind')`, a helper in the scaffold) that prints steps.json, the plain data deskdrive reads:
   `prep` (no clock: **switch accounts or workspaces here**, navigate, `ensure` tabs/accordions open, visit tabs once so they render on
   cue; the take then opens on the demo workspace's page and the switcher list is never on camera), `steps`
   (`move` / `click` / `key` / `scroll` / `wait` / `type` (`text`, `by` s per key) / `ensure`, targets by role + label,
   `match` prefix|exact|contains, `nth`, `within`; `"fast": true` skips a click's 0.7 s after-shot, e.g. type straight
   after opening a picker),
   `redact` (role + label boxes to blur, `grow` [l,t,r,b], `down` to the window bottom, `card`).
   **Every noun the narration points at must be visible at its word.** For each thing the voice names ("version by
   version", "every tool it called"), there is a step (`move` or `click`) on that word whose target is inside what the
   video shows. Set `"view"` in steps.json to the assembler's `crop` (e.g. `[0, 0, 1280, 660]`): deskdrive scrolls targets
   into the middle of that view and reports `OFFSCREEN <idx> <role> "<label>"` for any target still outside it (below the
   crop, under the title bar, zero-size). The AX tree holds elements the video never shows, so "found" is not "seen".
3. **Rehearse**: `deskdrive.sh rehearse steps.json --press --gap 0.6` presses every click with verification on a short
   clock and prints MISSING lines (exit 1), and **projects LATE onto the narration clock** from each step's measured
   duration and each click's measured latency (`LATE 7 23.40 AXRadioButton "History" +1.3 s (projected ...)`), so
   timing is fixed before a take, not after; without `--press` it only resolves targets (rows inside closed sections then
   show MISSING). It also lists how many of each redaction target the current view shows.
4. **Take**: `deskdrive.sh take steps.json raw/takeN.mp4 --tail 4`. One process records the window (ScreenCaptureKit, window
   only: no other apps, notifications or the real pointer in frame) and drives the app on the same host clock, so there is
   no magenta flash: `takeN.sync.json` holds `t0_in_video`. It writes `takeN.shots.json` (choreo_lib's format plus `pt`,
   the cursor tip, and `aim` entries for a click's travel), `takeN.redact.json` (boxes every 0.33 s) and `takeN.log`.
   **Screen before speech** (reviewers found a desktop take where audio and video did not match and it felt rushed). A web take
   jumps to pages by URL; a desktop take must click its way there (workspace switch, sidebar, search, open: ~3-4 s), so a
   narration timed for the web makes every line describe a screen that hasn't arrived. Give the desktop take its own copy
   of the narration (same paid clips): `"speed": 1.0`, and a per-beat `"gap"` in beats.json sized to the navigation that
   follows it; put those steps in the gap (`at('t4_0', -3.8)` ... `at('t4_0', -0.6)`). Inside a line, only click what the
   voice names, on its word. `assemble_live.py` warns when more than two page changes land in the first 70% of a line.
5. **Assemble**: live.json (or a second config: `assemble_live.py <dir> live_desk.json`) as for web takes plus `"cursor": "post"`, `"redact": "post"` and, for a 1280x777 window,
   `"crop": [0, 0, 1280, 660]` (equal margins + caption band need the web viewport's aspect). `post_layers.py` draws the
   cursor (cursor.md) and the click pulse from the shot log and blurs the logged boxes, both before the camera.
Timing (measured over four takes): a press has 0.8-1.6 s of intrinsic latency (the AX tree must change); leave >= 1.5 s between a
move and the next click, start a tab click >= 2.5 s before its line, and prefer one click on the motivating word over long
silent gaps (G4 now fails only dead air, so a gap with clicks in it passes). Search fields filter ~1.6 s after typing.
Open list rows by their name `AXStaticText` (exact): the row link's label also carries the description.
How a click works: the drawn cursor travels (0.45-1.1 s by distance, eased arc) from the step time, rests 0.3 s, then `AXPress`; the driver waits for the web area's
AX tree (or the control's expanded/selected/value state) to change, retries once, then tries focus+Space, and aborts the
take (exit 6) if nothing changed. After a press it hands focus back to the document (AXPress leaves a keyboard focus
ring a mouse click never shows), except for pop-up triggers (moving focus closes the menu). The real pointer glides along
the drawn cursor's path with mouseMoved events (never clicks), so the page shows real hover states.
Safety: every press, key and scroll re-checks that the app is frontmost and the recorded window has not moved (exit 4);
presses on controls whose own name (first text inside the control, not its description) matches
delete|remove|publish|release|save|archive|import|create|new|... and on any `AXMenuItem` are refused (move to menu
items; close menus with Escape, key 53). A tab and a toggle can share a name ("Source 1" tab vs "Source" file view): use
the label with its count and `match: exact`. Crop height 660 whatever the window height (1280x777 or 1280x800).

## Polish layer (adapted from explainroo, MIT; github.com/vincentsch/explainroo)
Set in live.json; all of it runs at assembly, so it costs no re-take.
- `"camera": "auto"`: `scripts/camera.py` plans the shots from `<take>.shots.json`. The choreography logs, for every
  move or click, the target box, the card around it, up to 400 landmark boxes (headings, tabs, buttons, links, text
  lines), `fs` (the target's text size, CSS px) and `tc` (the narration time the step was cued). The rules:
  - the subject fills 88% of the view (explainroo uses 72% for drawn elements);
  - **a settled shot never cuts a landmark or the subject in half**: it slides axis by axis, else backs off the zoom;
  - **calm plan** (reviewers found frequent zoom in / zoom out painful to watch): at most 4 moves a minute and no push
    pulled back within 10 s; the plan is re-run without the shortest-held push until both hold (review G9);
    - a push is wanted only for legibility (the named text, from the shot's `fs`, would read under 28 px at the frame
      scale, now 22 px) or a framing that holds >= 10 s; no push is forced by legibility (`LEG_PX` 0) and every push is gentle (`camera.MAX_PUSH` 1.45x, the baseline's deepest);
    - at the natural scale the auto camera often plans NO push when pages or tabs change < 10 s apart (`ZOOM_GAP`,
      `to_reset`): one take got 0 moves and the named UI read ~1.4-1.8%. Then write manual `"zooms"` keyed to the
      lines (one gentle push per page, <= 1.45x, a 1 s move starting 0.4 s before the line; <= 4 moves a minute), with a
      `_zooms_note` in live.json saying why;
    - each shot frames everything the next 10 s will visit (up to the next page change), so it needn't move again for it;
    - a push also needs: >= 1.3x closer, a framing valid >= 5 s, no page change within 10 s, 10 s since any zoom change
      (resets included), 20 s since the last push, 2.5 s since the last page change;
    - a bare control (tab, button, heading, JSON key with no card around it) may pan the camera, never push it;
    - inside a big card (graph, table) the targets the cursor visits are framed, not the whole card;
    - a beat stays put while every target it points at is in view;
    - shots whose element vanished ([0,0,0,0] after navigation) or sits off-screen are ignored;
  - at least 2.2 s between moves;
  - a click that swaps the page (tab, menu item, link, row: logged as `nav` by choreo_lib) or a click near the top
    resets to the full page; the next move may start 1.2 s after a nav click (the soft transition has settled), while its
    framing still comes from a shot >= 2.5 s after it;
  - **moves lead their word**: each move starts 0.6 s before its cue (`tc`; takes made before `tc` was logged: estimated
    from travel + dwell), and the first subject cued within 1.5 s of a line's start anchors to the line's first word, so
    the push is under way as the voice names it (pushes keyed to the cursor's arrival ran 0.4-0.9 s late);
  - smootherstep easing; **held framings hold** (`camera.DRIFT_HOLD` 0, against text jitter): a drift resamples the
    page text every frame and it swims (the page title changed on 29 of 29 frames a second under a 1.5% drift);
    `"hold_drift"` > 0 brings the old breathing back for footage without text;
  - zoom is capped at capture px / inset px, so the capture is never upscaled.
  The plan is written to `out/camera.json`, and `out/camera_meta.json` (mode, viewport, every spotlight's block and label
  box) feeds review G9; the assembly prints moves/min, in-out flips and any spotlight the view cuts. Manual `"zooms"`
  still work.
- `"sfx": true`: soft click on each logged click (-26 dB) and a pink-noise whoosh into the page (-22 dB), generated
  locally into `~/.cache/video-creation-skills/sfx/`. They stay well under the voice.
- `"music": {"file", "under_lu": 12, "duck_db": -8}`: the bed is set 12 LU under the measured voice and ducks 8 dB
  over merged speech spans (0.2 s attack, 0.5 s release), with 1.5 s in and 2.5 s out fades. ElevenLabs `/v1/music`
  (`force_instrumental`) produced a usable 105 s bed.
- `"limiter": "auto"` (default): one linear gain to -16 LUFS, plus a fast true-peak limiter only when the peaks need it,
  re-measured so the mix lands on -16 (voice.md, "Mixing"). `true` always limits; `false` is the old peak-capped gain,
  which left Kokoro and ElevenLabs mixes 4-7 dB short.
- `"transitions": "soft"` (default; `"hard"` turns it off): for every nav click (or any click that changes > 25% of the
  picture) the assembler finds where the page starts changing and where it settles (0.33 s still), holds the pre-click
  frame (with its click pulse) >= 0.12 s after the click and dissolves into the settled page over `"transition_d"`
  (0.22 s). Skeletons and staged paints never show; the swap reads as caused by the click. It prints one line per
  transition, and leaves a click hard (says why) when the cursor moves before the page settles or the page never settles
  within the window (>= 3.2 s). A scroll the click itself triggers (`then`, within 1.2 s) belongs to the swap: the dissolve
  lands on the page after it. A static skeleton held longer than 0.33 s counts as settled: prewarm it instead.
- Spotlights (story-demo.md "Text-heavy screens"): the outline covers whole OCR lines (`"whole_lines"`, default on), sits
  clear of the glyphs at the sides and hugs the block vertically. `"near": [x, y]` (viewport points) or `"nth": k` when the
  text appears more than once; by default the match nearest the cursor wins (a table name can also sit inside a
  formula). `from` / `to` accept `+/-s` offsets (`"b2_1$-0.6"`); under 2.5 s on screen warns (review G2 fails it). The label
  pill is ~30 px in the framed page (`"label_px"`), placed by OCR in empty space next to the block and 3.5% clear of the
  edges (`"label_at"`: above, above-right, below, below-right, right, left is tried first); with no room it is dropped with
  a WARN.
- The intro title shrinks to the title-safe width (a 4-word title ran off both edges); 2-4 short words read best.
- **verify** (always): integrated loudness, true peak and black stretches are printed after every assembly, with
  WARN lines when off target. A take with magenta (sync flash) frames inside the narration is refused (an EDL segment cut
  from inside another source's flash). The "redaction present" warning reads the take's own
  `<take>.steps.json` and live.json.

## Look
- Frame colour: the brand kit's `colors.frame` (`--frame`; empty = the primary darkened 12%), page inset with equal top
  and side margins.
- **Intro, closing and section cards** come from `scripts/cards.py`, the same markup the stage templates use: the design
  is `intro.design` / `outro.design` in live.json, else the brief's `variant.intro` / `variant.outro` (a `cold` intro maps
  to `ink`, a `loop` outro to `wordmark`), else gradient / ink. The brand kit's logo on every intro, its wordmark on every outro, titles
  shrink to fit, any format; rendered as short animated MP4s and read in-graph (`movie=`). One hero gradient per video
  (a gradient intro turns a pill outro into ink). The closing card takes over 0.4 s before the line named in `outro.at`,
  which is spoken over it (no caption), and holds `hold` s after the voice ends; `outro.cta` overrides its text.
  `"sections": [{"at": "t4_0", "n": 2, "title": "Now, *review*", "hold": 2.2}]` lays chapter cards over the page.
- **Format and fps**: from the brief (`aspect`, `fps`) or live.json `format` / `fps`. On 9:16, 1:1 and 4:5 the page sits in
  the format's safe box with the caption band under it (26 / 30 characters per block); crop a tall region of the take
  with `"crop"`. For product footage inside a stage short, use `clip9x16.py` instead.
- **Handoff frames**: every assembly writes `out/first_frame.png` and `out/last_frame.png`: the framed page at narration
  t=0 and at the end, with no captions and no cards. A slides-then-demo handoff zooms into `first_frame.png`; stitch.py
  joins on them.
- **Captions**: the body face at 500 (`caption_weight`, default Medium; bold read as heavy), 38 px
  (`caption_size`; 48 px read as too big). One line per block, at
  most 42 characters (`caption_chars`), at least 1.2 s, split after punctuation and timed by the spoken words; two stacked
  lines in the band read as cramped. A brand kit's house-rules.md may override these.
- **Safe zone**: 80 px margin (16:9 safe zone); the closing card carries the brand kit's inverse logo bottom-right,
  60 px inset, 48 px tall (`"wordmark": false` to drop it). Hero gradient on the intro only.
- **Music**: fades in over 1 s and out over 1.5 s; ducks 6 dB under the voice (base 40-60%, duck to 25-30%).
- **Verify** also writes `out/after_clicks.png` (the page 0.6 s after every click) and warns when the page is still changing
  1.8 s later, and lists feedback-ledger items not yet verified.
- Fonts come from the brand kit (bundled OFL fallbacks in `$SK/../assets/fonts/`); the hero gradient appears once per video (the intro), never over footage.

## Pitfalls seen (each cost a take)
| Symptom | Cause | Fix |
|---|---|---|
| Whole page hidden | redaction climbed from a heading into the main column | `hide_after_heading` hides only later siblings |
| Next tab blank | inline `display:none` persisted on containers the SPA reuses | tracked hides, undone on other views |
| Cursor far right of a row | aimed at a fraction of a full-width row | x offset capped at 240 px |
| Render sits at 0% CPU forever, mp4 has no moov (hung 51 min, 8 h, 15 h) | ffmpeg 8.1 scheduler deadlock: a demuxed input that idles until late in the timeline (the outro PNG, the last narration wav) ends with its demuxer parked in `tq_send` and its decoder in `tq_receive`; the filtergraph waits forever. 9 of 9 `sample` dumps of hung runs show exactly that pair (inputs first used at 74.3 s and 74.7 s) | the main render has ONE demuxed input (the take): stills are in-graph `movie=` sources, captions are one ffconcat track per section, audio renders alone (`amovie=` sources) and is muxed after. Every long ffmpeg call goes through `scripts/ffrun.py` (kill after 90 s without progress, one retry, then a loud error). Writing a new graph: no `-loop 1 -i still.png` or per-cue `-i clip.wav` inputs in a long render |
| Ending cut off | fixed capture length started early | capture runs past the last step, measured from the flash |
| Zoom drifts to the wrong side | `crop` keeps the iw it was configured with | positions computed from z and the capture size |
| Zoom trims header or nav | zoom too wide for long content | zoom only short, focused moments |
| Zooms in and out every few seconds | tiny targets pushed to max zoom; a reset then an instant re-push; framing from a half-rendered page | camera rules above: bare controls never push, 10 s between zoom changes, 20 s between pushes, <= 4 moves/min, settle after a page change |
| Every zoom, spotlight and auto-camera frame 1/3 off | the assembler guessed scale 2 for a `--scale 3` take | the take's `<take>.meta.json` gives the capture scale (live.json `"scale"` overrides) |
| Click pulse lands beside the control | the target's position was read 350 ms into a smooth scroll | `move`/`click` wait until the element stops moving, then re-aim before clicking if it moved |
| Jitter in zoomed shots | scale+crop rounds to whole pixels; a slow drift steps 1-2 px at irregular frames | sub-pixel `perspective` camera (fractional corners, t = in/30); held framings hold still (no drift on text) |
| Caption lines overlap | next line starts before the previous caption ends | captions clamp to the next line's start |
| Take replays an old choreography / steps missing | a leftover headless Chrome (interrupted run) still holds the demo profile; the new run attaches to it | `record_headless.mjs` refuses while the profile is in use; stop it with `pkill -f explainer-demo-chrome` |
| Narration over a loading skeleton (a History tab, 3 s) | first visit to a tab fetches its data on cue | `"prewarm": ["History"]` opens it once in the pre-roll, before the flash; check each tab's first frame |
| AX calls to the app fail with -25211 (kAXErrorAPIDisabled) although the terminal is trusted | the app's updater replaced it on disk; tccd cannot resolve the running binary's path ("proc_pidpath_audittoken failed") | quit and relaunch the app; `deskdrive.sh windows` lists its window again |
| CGEvent clicks did nothing in the WKWebView; lookups hit the wrong window | synthetic mouse clicks are unreliable in the web view; `windows[0]` was a second, smaller app window | `AXPress` with effect verification; the window is the largest one holding an AXWebArea |
| Blue focus rings on every pressed accordion and tab | AXPress focuses the control and the page shows :focus-visible | the driver focuses the AXWebArea after each verified press (not for pop-up triggers) |
| No push-ins at all on a desktop take (2 keyframes) | blurred panels still counted as landmarks, so no zoomed framing could avoid cutting them | landmarks inside an active redaction box are dropped before camera.py |
| Camera pushed in, then out, around a tab click | the click's cursor-travel shot was logged as a `move` beat before the `nav` click | travel before a press is logged as `aim`: cursor only, the camera ignores it |
| Stale blur over the next tab for ~0.3 s | redaction boxes are sampled every 0.33 s and padded 0.4 s at both ends | boxes end at the first sample they are gone from, or 0.25 s after a nav click in between |
| Menu highlight stuck on the first item while the cursor moves down | AXPress opens a Radix menu as if by keyboard, focusing the first item | a Down key (125) 0.35 s into each move to the next item |
| A 1280x777 window leaves no caption band (assert) | equal margins on a tall aspect | `"crop": [0, 0, 1280, 660]` (targets and redactions all sat above y 660) |
| Desktop: every deskdrive command exits 8 "the screen is locked" | The Mac locked; a locked console also hides every AX window | Unlock, keep it awake (`caffeinate -dimsu` or lock set to Never), bring the app front, re-run |
| Desktop: `deskdrive windows` says no AX windows though the app is open | An update is pending ("Version x is ready"); the AX server is stale | Quit and reopen the app before exploring |
| Desktop: clicking a search field stalled ~5 s then typed a space | A text input's press changes nothing in the AX tree, so the press/retry/Space ladder ran | Fixed in deskdrive: text inputs are focused directly and focus is verified |
| Desktop: skeleton placeholders on cue (Summary, Usage, History, Settings) | The app fetches on first visit; nothing prewarmed it | Visit every page and tab once in `prep` (the web take's pre-roll does the same) |
| Narration names a thing that isn't on screen ("version by version") | the target (Versions list, y 769) existed in the AX tree but sat below the 660 px crop; rehearsal only checked "found" | `"view"` = the crop in steps.json; rehearsal fails on OFFSCREEN. Point the cursor at the in-view element that shows it (a `v1 · Live` header), or scroll it in during a gap |
| Desktop render fails: "Failed to configure input pad on overlay", "Cannot allocate memory" | the post-drawn cursor path was one nested if() per move; a 110 s take with 46 moves was too deep for ffmpeg | `post_layers._expr` builds a flat sum of disjoint time windows (same path, verified to 1.6 px) |
| Page lands seconds into the line it should precede (+3.1 s and +1.7 s on two pages) | a chain of 3-4 navigation clicks packed into a 4 s gap: each costs ~1.5 s (0.75 s travel, 0.7 s after-shot, page load) and the delays compound | Size from the measured chain, not a per-click guess: a 4-click route (workspace pick, sidebar, search, open) took 7.4 s, about 1.9 s per click with typing. Read the rehearsal's `LATE` lines, set the beat's `gap` to the chain length + 1 s, start the chain that far back from the line (`at('t4_0', -7.8)`), and re-take; fewer clicks beat bigger gaps |
| Desktop: a menu item reported OFFSCREEN though it is plainly on screen | the app's AX frame for a menu item runs past the window edge ("Copy link": 864 px wide from x 848 in a 1280 px window) | `seen()` judges vertical containment plus a horizontal overlap of at least 40 px, not the whole AX box |
| Desktop: `ABORT: refusing to press AXMenuItem` on a harmless menu item | deskdrive never presses menu items (they can open other apps or act on data) | List the exact label in the plan's `"allow_press": ["Copy link"]`; the destructive-label deny list still applies |
| Desktop take used as an EDL source plays with no cursor, clicks happen untouched | edl_cut takes the raw take; the cursor is drawn only by assemble_live | `scripts/desk_render.py take.mp4 src/x.mp4 --crop 0 0 1280 660` bakes the post-drawn cursor in, trimmed to narration t=0 |
| The app's confirmation (a "Link copied" toast) sits below the crop, so the action seems to do nothing | toasts render at the window bottom (y ~720) under a 660 pt crop that the join with the previous scene needs | `desk_render.py ... --reveal <t> 140`: a 0.5 s ease-out camera tilt down as the toast appears; never widen the crop mid-story |
| edl_cut summary crashed with `KeyError: 'speed'` | a per-segment `"ff"` length collided with the internal fast-forward flag | internal flag renamed `_ff` |
| A page the narration describes never opens; the voice talks over the previous list | a click on a row of an unfiltered list: the row wasn't rendered that day | Search before picking a row by name (a `type` step after the list page has loaded); `record_headless.mjs` prints `MISSED n step(s)` at the end of a take; treat it as a failed take |
| Desktop: a whole page blurred | `card: true` on a heading picks the main column as its card | Use `grow` from the heading to cover just its list; check frames after assembly |
| Desktop: wrong workspace or agent picked | A typed prefix or label prefix also matches other entries ("Budget" -> "Budget archive 2023") | Type full names; match a longer prefix ("Budget 2025 household") |
| An embedded module's content can't be driven, shot-logged or rehearsed | it is a cross-origin iframe (`api.example.com/reports/ui?embed=app`) inside the app; the finders ran in the top document only | `--frame reports/ui` + steps with `"in": "frame"` (record_headless, rehearse, explore), its address in `extra_origins` |
| A scroll scheduled after a tab click ran before the click and the tab switch reset it | a click fires ~1 s after its step (travel, dwell) | put the scroll in the click: `"then": [{"do": "scroll", "by": 260}]` |
| "The details show" over the Overview tab | the tab sat at y < 60, so `click` scrolled the page up first; the voice ran ahead | tab clicks go in the gap before the line (raise its `gap`), not on the word; bars outside `main` never scroll |
| Desktop: a menu item never gets pressed, the menu closed first | menus close before a separate process can press their items | open the menu with `deskdrive press`, then arrow keys (key code 125) and Return in the same command; confirm dialogs persist, so a separate press works there |
| Desktop: a picker opens downward and its option is clipped off the window | pickers open below the field near the window bottom | type into the picker's search field first, then press `Select <name>`; a greyed option (no permission) accepts the press and does nothing |
| Desktop: the drawn cursor aims at the middle of a huge box | AX can report a menu row hundreds of px tall | aim at the row's top (the label), not its centre |
| Desktop: Accessibility is granted but presses still fail after a Claude Code update | the permission belongs to the embedded `claude.app` under `~/Library/Application Support/Claude/claude-code/<version>/`, which changes per version | re-add that path under Accessibility and Screen & System Audio Recording |
| Desktop: pressing Home right after a workspace switch aborts | The switch already lands on Home, so the press changes nothing | Don't press a nav item the previous step already reached |

## Safe to share
**No blur, redaction or hiding unless the user asks for it**: blur reads as something to hide.
Keep sensitive things off screen by choosing what to visit, not by covering them (safety G6): never record or show
secrets, tokens, API keys, auth / identity / admin screens, real people's personal data, or an unfiltered list of
customer or tenant names; type a filter at once; synthetic data only (a demo account, seeded records). Only when the user asks: desktop takes blur in post from AX
boxes (`redact` in steps.json plus `"redact": "post"` in the config; `out/after_clicks.png` is made from the raw take and
is not redacted), web takes use DOM redaction in the recording, never on the server. Tell the user exactly what was hidden. Name the owner field and
any personal names you leave in.
