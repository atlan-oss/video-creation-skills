# Multi-surface product story (3-4 min)

For a product walkthrough that crosses surfaces: a positioning opener, a tour of several product areas in one app (web
or desktop), then the payoff in another tool (the object the tour introduced, used in a terminal, an editor or a second
app to make something real), then a thank-you. One-take demos follow `live-demo.md` alone; this file adds what changes
when the story spans takes.

## Shape (an example order for a budgeting app; keep it tight)
1. **Hook** over the intro card: the problem in two sentences, then "X is where it lives".
2. **Home**: one place for everything.
3. **Workspaces**: personal (private, safe to try) and a shared one.
4. **Reporting**: totals for the household, and for each person.
5. **Detail view, part 1**: what one budget depends on (accounts, rules); what it costs and how reliable it is.
6. **Detail view, part 2**: its history by version, who uses it, its checks.
7. **Distribution**: Export / Open in -> the tool the user works in -> the same object makes a real artefact. Carry the
   *same named object* from the app into the tool (e.g. the `groceries-2025` budget -> a CSV report built by a CLI).
8. **Close**: one-line takeaway card, thanks, feedback ask.
Target 3:00-4:00 (longer tours drag). Every section answers one viewer question (`q` in beats.json); a section
with no new question is cut.

## Narration
- No live counts ("205 budgets", "$1.62 a run"): they drift before the video ships. Say what the screen shows ("how often it
  ran, how reliable it is, what each run costs") and let the screen carry the numbers.
- One thread through the story: the object in step 5 is the one in step 6, which is the one used in step 7.

## Production: one take per surface, stitched
- Tour (steps 2-6): one desktop take on one narration clock (`deskdrive` + `assemble_live.py`, intro card on, outro off,
  `"music": null`).
- Distribution (step 7): AI steps take a variable time, so record **free-running** with a timestamped event log (menu
  opened, prompt sent, install done, artefact opened), then write and voice the narration to the events and cut the
  waits. A wait plays as a visible fast-forward ("Fast-forward x40"), never a cut: see "Continuity" below.
- Cut the free-running take onto the narration clock with `scripts/edl_cut.py edl.json` (segments of any sources: crop,
  pad, speed for silent slideshows, automatic fast-forwards over skipped time, declared app switches). It prepends the magenta
  sync frame, so `assemble_live.py` frames, captions and mixes it like any take; manual `zooms` push in on the one line that
  matters (the prompt naming the exact object).
- Close: the outro card on the last scene; long closing lines shrink to the title-safe width automatically.
- Distribution in a terminal: see "Terminal takes without a screen" below.
- Join with `scripts/stitch.py <story.json>`: scenes crossfaded, ONE music bed across the whole film ducked by the voice
  (sidechain), one loudness pass to -16 LUFS, and YouTube chapters written from the scene starts.

## Safe-to-share checklist (safety G6)
- Never record or show secrets, tokens, API keys, auth / identity / admin screens, real people's personal data, or an
  unfiltered list of customer or tenant names. Synthetic data only (a demo account, seeded records).
- Type into any account or workspace switcher's search immediately: an unfiltered list can show other customers' or
  internal workspaces.
- Logs, session and trace views often show raw prompts or personal data: never open them. Settings pages can show keys
  and client ids. Pages with open warnings or findings: pick a clean example.
- The published description carries a disclosure: "Demo data is used throughout. Some capabilities shown are in
  development." (when true) plus section bullets and the chapter list from stitch.py.

## Terminal takes without a screen (the user's own CLI or TUI; Claude Code is the worked example)
Works with the Mac locked, and nothing is drawn on the desktop.
1. **Record**: `scripts/term_record.py scenario.json` runs the real CLI in a pty at a fixed size: 110x32 by default (a normal terminal;
   78-90 column terminals read as zoomed in), 40
   columns for 9:16 deliverables (styles.md). The camera holds one framing; named lines get spotlights, never pushes (the
   old 1.9x pushes cut line ends and read as broken). It types prompts
   at about 40 chars/s, picks AskUserQuestion options (`choose`), and writes an asciicast v2 `terminal.cast` and
   `events.jsonl` (each permission and its answer, file-watch hits such as `package_installed` or `report_written`). The schema
   is in its docstring. `new_demo.sh <dir> --surface cli --slug <slug>` writes the scenario, the take folder and the commands.
   - **Permissions: no prompt on camera** (approval prompts distract from the story). `"permissions": "allowlist"`
     (default) runs Claude Code with `--permission-mode dontAsk --tools "" --allowedTools <allow_tools>`: only the
     read-only tools listed in the scenario's `"allow_tools"` (or a `"policy_file"` you write next to it) run, and Claude
     Code itself silently denies everything else (no Bash, no file reads or writes). Ruling: allowlist is the
     default rather than bypass because it shows the same screen (no prompts) while the read-only rule stays enforced by the
     CLI, not the recorder. `"bypass"` (bypassPermissions + `--tools ""` + the policy's `deny_tools`) only when the user asks
     for it explicitly. `"prompt"` is the old mode, for a video that must show approvals: prompts on screen, answered from
     the ordered regex `policy` (see "Prompt mode" below). The recorder owns `--permission-mode`, `--tools`, `--allowedTools`
     and `--disallowedTools`: don't put them in `cmd`.
   - **Take folder** `~/demo/<slug>`: the take refuses a cwd inside a git repo, under a CLAUDE.md, or on a path over 40
     chars (the session header shows it). Credential-like env vars (`*TOKEN*`, `*SECRET*`, `*PASSWORD*`, `*_KEY`, `AWS_*`,
     ...) and the parent's `CLAUDE_CODE_*` are stripped from the child (`ANTHROPIC_*` kept for sign-in; a leaked
     `CLAUDE_CODE_*` shows "transcript saving is off"). The take holds the recording lock (live-demo.md, "Machine sharing").
   - Run `claude --setting-sources project,local --strict-mcp-config --mcp-config <only the server needed>`. Otherwise the
     user's CLAUDE.md, plugins and hooks steer the demo (they made it stop and ask where to install).
   - Give the take its context off camera: the take folder's `CLAUDE.md` (loaded by `--setting-sources project,local`)
     names the workspace or project id, what not to run, and short answers (at most ~12 lines), so Claude never lists
     accounts or workspaces on screen (a raw list can show other customers' names) and replies fit the 110x32 window.
   - Put a logging `open` shim first on PATH so "open it" succeeds without launching a browser.
   - **Folder-trust dialog**: `{"do": "dialog", "match": "trust", "choose": "Yes, I trust"}`. The option is found with or
     without a number and reached with arrow keys from the highlighted row (newer builds list "No, exit" first, so a bare
     Enter quits). An option it can't find stops the take (exit 3), and a `type` step refuses to run while the dialog is
     still on screen (a paste's Enter on "No, exit" once ended the session).
   - What `--setting-sources` can't keep out: org-managed hooks and policy (a PreToolUse rewrite showed `rtk wc -c`), the
     status line ("manual mode on", "2 agents"; term_replay.html hides it at render, see Render below), the model banner, and ghost prompt suggestions in the empty prompt box
     after each turn (they read as typed). Check the first frame; cut the EDL before ghost text appears; never spotlight
     the empty input box.
   - A bracketed paste (`"paste": true`) shows nothing in Claude Code's box until Enter: paste and send are one visible
     event, so chip `⌘V ⏎` and narrate "paste it in and send".
   - Background jobs ignore SIGINT, so stop the driver with SIGTERM.
   - **Prompt mode** (`"permissions": "prompt"`): unmatched prompts are denied (Esc). The policy sees the prompt box's header
     line (`Create file <path>`, `Bash command`, `About the <server> -- <Tool title>`), its question line and the box's last
     900 chars, however long the box. Allow relative `Create file` paths before any keyword deny (deck HTML can contain
     "git"). MCP tools show their TITLE, not their id ("About the example-server -- Open a session"), so a keyword deny like
     "session" killed a server's mandatory first call: match by id with `{"tool": "mcp__initialise"}` (ids map to
     titles through `"titles"`), or put the rules in a `"policy_file"` next to the scenario. Every prompt prints `POLICY <server> --
     <title> -> allow|deny (rule k)`: read those lines before voicing anything.
2. **Render**: copy `scripts/term_replay.html` into the cast's folder, then `node scripts/record_headless.mjs
   'term_replay.html?cast=terminal.cast&title=...' choreo.js out.mp4 --serve <src dir> --profile <fresh temp dir>
   --w 1280 --h 660 --scale 1.375 --fit-el .win`, where `choreo.js` is
   `window.__choreo=[[<last cast ms + 1500>, () => {}]]; window.__go(9000);` (that one step only sets the take's length).
   `--serve` serves the cast's folder on a free port (no http.server to remember).
   **Two layers: the ground and the window** (three nested boxes read as clutter: old renders showed the frame ground,
   then a black rounded page panel, then the terminal window). The terminal window IS the card,
   like an app screen: term_replay.html renders it edge to edge (`edge=1`, the default: no page margin or backdrop, title
   bar and traffic lights kept, square corners), `--fit-el .win` resizes the viewport to the window, and the take's meta
   says `"card": "window"`. edl_cut never scales a window (alone it is the output: leave `"size"` out; next to a web take
   it sits centred, unscaled, on the web canvas) and assemble_live gives it the app screens' rounded corners and shadow
   directly on the ground, at the app screens' scale (1760 / 1280 frame px per CSS px), centred in the page box, captions
   in the same band. A web -> terminal app switch slides the whole page card out and the window card in. The font is
   sized against the 1280x660 house viewport at `fit=0.92`, as before, so the text keeps its normal terminal scale.
   `edge=0` (+ `--scale 2`, no `--fit-el`) is the old framed page. review.py G12 fails a window whose title-bar dots
   sit deep inside its card (a dark panel between the ground and the window).
   **Crisp text** (terminal text read soft next to app screens): `--scale 1.375` makes the capture the final
   pixels (one CSS px = 1.375 frame px on 16:9), so nothing resamples the glyphs; the font is snapped (within 0.6 px) so
   a cell is a whole number of device pixels; the take is 4:4:4 crf 10, edl_cut and the spotlight pre-pass 4:4:4, and an
   identity camera (held terminal) adds no resample pass. Measured edge acutance (review G13, top-2% pixel steps over
   contrast in OCR'd text): DSF 2 + a 0.69x downscale 0.80 (0.76 after the old chain), native 0.93, app screens 0.83.
   G13 fails terminal text under 94% of the app screens' acutance.
   **Claude Code's footer is hidden by default**: the rows under the prompt box (the permission-mode /
   status line "⏵⏵ don't ask on (shift+tab to cycle) · esc to interrupt", the effort and agents rows, token count) are
   covered with the window colour on every render, so only the transcript and the prompt box (rule, `❯`, rule) show.
   It is mode chrome the viewer doesn't need, not redaction of content: nothing the narration names lives there, and no
   redaction note is needed. The box is detected per frame (the last full-width rule whose upper rule is followed by a
   `❯` row; the older `╰─╯` box too), so the cover moves with it; no box on screen (a dialog) = nothing hidden. Add
   `&footer=1` to keep the footer (e.g. a tutorial that teaches shift+tab), and re-render old casts to drop it: the cast
   and every event time are unchanged, so the EDL, spotlights and review logs stay valid.
   The page flashes magenta at D-0.5 s and replays at real speed from D (an earlier version started at once, so
   video time ran 9 s off the cast). Trim at flash + 0.5 s and video time equals cast time, so the events need no
   conversion. Self-check: the first frame after flash + 0.5 s is the cast's first screen, and a probe frame at an
   event time shows that event. The recorder writes `<out>.log` next to the mp4 (keep it: review.py's G2 reads it).
   Render the cast with nothing heavy running: under load the screencast can drop a screen update for seconds. `&cut=a-b,c-d` drops waits inside the replay if you want a pre-cut take.
3. **Edit**: list the ranges to keep in edl.json; the waits between them become fast-forwards automatically. Prompts the
   narration calls a paste use `"paste": true` in the scenario so they land at once, as a real paste does.
   - Anchor segments to the narration, not to hand-computed speeds: `"until": "b2_1$"` (or `b3_2@summary-0.4`) sets the
     segment's speed so the next one starts on that word; a re-voice re-times the cut (hand-tuned speeds cost 20 minutes a round).
   - Every Claude-initiated change (a reply starting; in prompt mode, a permission prompt appearing) sits inside a
     fast-forward over the spinner, and in prompt mode every approval is a `"⏎ Yes"` chip at its real cast time (the cast's `"i"` records). review.py counts
     keystrokes, typing spans and output bursts from the cast as causes.
   - A skip under 0.5 s is a hard join; a fast-forward slower than x2 plays without a chip (no more "Fast-forward x0").
   - `"chip"` on a segment that continues the previous one shows a 1.6 s keystroke pill with no skip (copy, approve).
   - Readable speed: a fast-forward over x4 (`"ff_max"`) becomes a labelled jump ("Jump: N s later": the frame before held
     still, a cut, the frame after held still); a held (slowed) segment lends narration time to the fast-forward after it;
     a segment faster than real time (> 3%) is refused unless marked `"silent": true`.
   - No magenta: a segment that contains a source take's sync flash is refused (start it at `flash+0` or later). The
     output opens with 0.25 s of flash plus 0.25 s of its first frame held, so narration t=0 stays at flash + 0.5 s.
   - Chips are 44 px (~2.8% in the framed page) and placed by OCR in a clear row inside the text column (each OCR box
     widened by a glyph, half a chip height of air from any line, so a chip never touches a line end or straddles the
     window border), falling back to fixed corners. edl_cut writes `<out>.meta.json` (capture scale for assemble_live).
Focus (narration stays on what matters): no line or spotlight about how the take was made (permissions,
prompts, read-only tools, modes, flags); check_story PLUMBING warns and the critic caps Story at 3. Spotlights name what the
viewer came for (the search, the pick, the result).
4. **Assemble** with `"camera": "terminal"` in live.json: one framing for the whole take, held still (`"terminal_drift"`
   defaults to 0: a drift makes terminal text swim), spotlights outline only (review G9 caps terminal cameras at 3 moves/min).
   Spotlights are found by OCR on the take itself, so a re-render re-aligns them to their lines with no edits. An old
   take re-rendered as a window card keeps its cast and event times: re-render, point the EDL at the new mp4 (drop
   `"size"` for a terminal-only cut), re-cut, re-assemble, re-stitch.

## Screen before speech, and every named thing on screen
Two rules every take is checked against (reviewers found a desktop take where audio and video did not match and it felt
rushed, and "version by version" was said with no version visible):
- The page a line talks about is on screen when the line starts. Navigation (workspace switch, sidebar, search, open)
  happens in the gap before the line: per-beat `"gap"` in beats.json (free, clips reused), `"speed": 1.0` for desktop.
  `assemble_live.py` warns when more than two page changes land inside spoken lines.
- Every noun the voice points at maps to a cursor step on that word whose target is inside the video's view; deskdrive
  rehearsal fails on OFFSCREEN (desktop) and the frame check at 75% of each line confirms it.

## Text-heavy screens (terminals, long AI replies): talk about one line at a time
A terminal shows walls of text; a viewer can't tell which line the voice means. Three moves, together:
1. **Narrate what one line says**, in plain words, and say that it says it: "Its own note says so: read by exact ID, not by
   name." / "The checksum matches what the API returned." Not a summary of the whole reply.
2. **Spotlight that line** in `live.json`: `"spotlights": [{"from": "d2_0@note", "to": "d2_0$", "find": ["Source: I read",
   "no scripts"], "label": "Read by exact ID"}]`. `from`/`to` are narration refs (line id, `line@word`, `line$` = line end);
   `find` is the text of the first (and optionally last) line of the block, located by macOS Vision OCR
   (`scripts/ocr_find.swift`, compiled once to `~/.cache/video-creation-skills/`) on the raw frame at `from`. Everything else
   dims to 55%, the block (whole OCR lines) gets a secondary-colour outline, the optional label is a ~30 px brand pill placed in
   empty space beside it (dropped with a WARN if there is none). Keep each spotlight >= 2.5 s and outside fast-forwards (G2).
3. **Camera**: on a terminal use `"camera": "terminal"` (no pushes; a normal 110-column terminal, named lines lit by spotlights). Elsewhere
   `"zooms": "spotlights"` is calm: spotlights < 8 s apart share one framing that holds every block and label whole,
   anchored to the text column's left edge, >= 20 s between moves, and no move at all when the blocks are already legible.
Keep 2-4 spotlights per minute; a spotlight on every sentence reads as noise.
Spotlit text must hold still: the outline is fixed, so a streaming reply or a prompt box growing by a line puts it on the
wrong line (assemble_live re-finds the text near the window's end and prints `WARN spotlight i: the text moves`). Fix it in
the EDL by holding a static range under those lines (`"in": 84.0, "out": 87.5, "speed": 0.29` fills 12 s). OCR matching
ignores punctuation and rejoins split rows, so `find` can be copied from the screen as read. Spotlights render in their own
pre-pass (`out/spotlit.mp4`). ffmpeg 8.1 deadlocks on long renders with demuxed inputs that idle until late (outro PNG,
late narration wavs): stills are `movie=` sources and audio renders alone; every long call runs under `scripts/ffrun.py`
(see live-demo.md, pitfalls).

## The hand-off between surfaces (copy in one app, paste in the next)
Show the action that carries the object across, on screen and in the words, with no dead air:
- End the first scene on the source (an Open in or Share menu) and start the next scene on the same screen: a short bridge
  take that clicks the action ("Copy link", toast "Link copied"), then the destination empty, then the pasted result (a cut
  from the empty prompt to the full one reads as a paste). Narrate it: "Copy the link from Share... and paste it into the
  terminal."
- Trim the first scene to about 0.4 s after its last line (`"trim"` in story.json) and keep the stitch crossfade at
  0.4-0.6 s; the scene before shouldn't hold silence. Check the join with `silencedetect`: no gap over ~1 s.
- Headless clipboard writes fail; stub `navigator.clipboard.writeText` in the bridge choreography (recording only) so the
  app's own toast shows.
- **No copy / Open-in action on the page** (some apps have none, and the record id isn't even on screen): select the visible
  name (`selectText(leaf('Groceries'))`: the selection highlight is the proof), show a `"chip": "⌘C"` on a contiguous EDL
  segment, then the name appears in the next app's prompt; narrate the name.

## One take for scene + bridge (a 1.00 join from a web scene)
A fresh bridge take can't reproduce the scene's final state (cursor, tab, hover). Record both in ONE web take: choreograph
the scene on its narration clock and the bridge on (scene total + bridge clock), i.e. the bridge's steps at
`scene_total + at(...)`. Assemble the scene from the take as usual; the bridge's edl.json cuts the same take with
flash-relative times: `{"src": "src/web.mp4", "in": "flash+61.2", "out": "flash+66.0"}` = 61.2 s into the take's own
narration clock (edl_cut finds the magenta flash). Point review.py at the take's logs with `"logs": {"src/web.mp4":
"../web/raw/take3"}` (or symlink the source: review.py follows symlinks to the take's .shots.json / .log).

## Continuity: no unexplained screen change, ever
An abrupt screen change never happens. Every change of picture is caused by something the viewer
sees: a click, a keypress, typing, a paste, a declared fast-forward or a declared move to another app. The scripts enforce it.
- **Joins between scenes** (`stitch.py`): scene N+1 must open on the frame scene N closed on (similarity >= 0.95; a tab
  change in the same app already scores ~0.82, a real continuation ~1.0), or declare `"transition": "app-switch"`, which
  slides in instead of dissolving, or `"transition": "section"` for a declared section change (slides -> demo, -> a
  closing card): a 0.25 s dissolve, never refused, starts a chapter. Otherwise stitch refuses. stitch.py reads scenes as
  in-graph `movie=` / `amovie=` sources (the ffmpeg 8.1 deadlock rule) and takes `"format"` / `"fps"` for 9:16 or 1:1 stories. So a bridge take starts from the previous scene's final state:
  the tour ends on the detail view's History tab, the bridge starts on that tab and clicks Share there (not on a fresh
  Overview with the menu already open, which reads as a jump).
- **Inside a cut take** (`edl_cut.py`): skipped time in the same source plays as a fast-forward (`ff` s, taken from the
  segment before so the narration clock holds) with a "Fast-forward xN" chip; a change of source needs
  `"transition": "app-switch", "app": "Claude Code"` (slide + chip); going back in time is refused.
- **Edition parity**: a desktop edition's bridge is recorded in the desktop app, a web edition's in the web app; never join
  a desktop scene to a web recording of the same product.
- Crossfades hide jumps from frame-difference checks (a 0.4 s dissolve between two screens of the same app scored only one
  "cut" in scene detection), so judge joins by the frames on each side, not by scene-change scores.
