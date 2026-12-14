# Product-UI motion-graphics kit

Re-built vector product UI for stage scenes, animated by the engine's own attributes (frames stay a pure function of t).
CSS: `scripts/ui-kit.css` (the scaffold copies it to `<dir>/engine/`; link it with
`<link rel="stylesheet" href="engine/ui-kit.css">`). A working scene with every piece: `assets/layouts/reel/stage.html`
(the reel template).

Rules:
- **Original drawings, synthetic data.** Structure is modelled on the user's real product screens (the kit's defaults:
  white cards, hairline borders, 12-16 px radii, a search field with a scope pill, pills with counts, a node graph).
  Never copy frames, assets, logos, customer names or quotes from a reference video. Cite the real screen each mock is
  modelled on in beats.json `_source`. Characters: only the video's character (buddy by default, or the brand kit's own;
  its rules are in `assets/characters/`).
- **House scale.** UI text 22-26 px, labels 16-18 px mono (1.7-2.5% of a 1080 frame). Cards keep 28 px inside, pills 0.6 em
  on the sides, siblings >= 8 px apart (lints PAD / OVERLAP). Overlays (dimmer, modal, an edge SVG under nodes, a knob on
  its track) carry `data-layer`.
- **Never cut text.** A camera on the UI (`data-cam` on `.ui-cam`) is text-safe: the engine reads the layer's DOM text
  boxes and frames between lines, as it does for OCR'd stills. `.ui-cam.tall` (an explicit height taller than `.ui-view`)
  scrolls (fy) as well as pushes. The lint fails CUTTEXT when no framing is clean.

| Piece | Markup (abridged) | Animates with |
|---|---|---|
| View + camera | `.ui-view > .ui-cam[.tall][data-cam]` (`.ui-view` fills the safe box) | `data-cam` keys; on a reel they snap (0.6 s in-out) |
| Card | `.ui-card` (absolute; `left/top/width` inline) + `.ui-h` header (mono label + `.ic` icon) | `data-at` |
| Search bar | `.ui-card.ui-search > .ui-scope + .ui-row > .ui-q[data-fx="type"][data-caret] + .ui-mode + .ui-send` | typing (`data-cps`), caret blinks from `data-caret` until `data-caret-until` |
| Reasoning steps | `.ui-step > span[data-spin][data-done] + text` | spinner from `data-spin`, check draws at `data-done` |
| Answer table | `.ui-table > .ui-tr.th + .ui-tr*` (`--cols` grid), `.ui-badge[.acc]` | rows `data-at` staggered; a lit row `data-on` |
| Node graph (flow, dependencies) | `.ui-graph > svg[data-layer] path.edge[data-draw] + .ui-node*` (`.ui-node.hot[data-on]`) | nodes `data-fx="pop"`, edges `data-draw` |
| Modal | `.ui-dim[data-layer]` + `.ui-modal[data-layer] > h3 + .ui-stats > .ui-stat > .lb + .v[data-count]` | dimmer `data-fx="fade"`, modal `pop`, `data-count` |
| Before / after pair | `.ui-stat > .lb + .v[data-count] + .ui-bar[.was] > i[data-grow][data-v][data-ease="count"]`, two stats | the old number and its bar first, the new pair a beat later; each counts from 0 (rule below) |
| Slider | `.ui-slider > .tr + .knob#id[data-layer] + .stops > span*` | an `.s-cursor` with `data-drag="#id"` and `down` / `up` keys |
| Cursor | `.s-cursor[data-path][data-name][data-color][data-avatar][data-drag]` | engine.md "Motion graphics" |

**Numbers in a comparison** (a chart that starts at 31% reads as odd and hides the size of the change): each number is
its own element. A count-up starts from 0 with a fast ease-out (the engine always counts from 0) or the number appears whole
(`data-at`, no count); never from the previous figure: `data-from` on a `data-count` fails the lint (`COUNTFROM`). Prefer
two bars that grow from 0 beside the numbers (`.ui-bar`, the old value first, then the new one a beat later, the same ref
as each count and `data-ease="count"` so bar and number land together) so the jump reads at a glance.

**Cursor**: the `.s-cursor` arrow, pulse and motion are the one cursor spec of `references/cursor.md` (shared with the web
and desktop takes); agent cursors add their name pill to the same arrow.

Finding cursor targets: render the stage once and read the rects, e.g.
`node $SK/render.mjs stage.html 16x9 /tmp/x --eval "(()=>{window.render(14);const r=document.getElementById('n3').getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]})()"`.
A named cursor's pill sits 24 px right and 28 px below the tip (it flips left / up near the safe edge): click near a box's
lower right so the pill lands clear of it.

## Reel kit (the launch reel grammar, styles.md type 10 "Shot grammar")
`scripts/reel-kit.js` + `reel-kit.css` (copied to `<dir>/engine/` by the scaffold; the reel template links both and loads
the script AFTER engine.js). It wraps `window.setup / render / lint`, expands each component into the engine's own attributes
at setup (so pacing, HOLD, SHIFT and the review gates see it), and adds lint `RHYTHM`. engine.js is not modified.

| Piece | Markup (abridged) | What it does |
|---|---|---|
| (a) swap headline | `.rk-swap > .rk-l1 + .rk-l2 > em[data-swap="bar:6.25"]*` | line 1 inks in and holds; each payoff enters on its ref and leaves at the next; all payoffs share one grid cell, so the widest reserves the width (no SHIFT); each payoff counts as a shot |
| (b) half-written line | `h2.rk-half[data-at="R"][data-land="R2"][data-step="0.25b"]` with `<i class="rk-gap"></i>` at the break | the head inks in on R, a zero-width caret blinks on the beat through the pause, the rest inks in on R2 (land it on a downbeat) |
| (c) faint wall + cards | `.rk-wall[data-cols="7"]` + `.rk-cards > .rk-stat[data-at][data-on] > .v[data-v] + .lb` (or `.rk-quote > blockquote + .who`) | skeleton cards with no text, dimmed by a light scrim, never blurred (`data-layer`); a stat counts from 0 on its `data-at` with a bar growing beside it (COUNTFROM); `data-on` lights its ring. Quote cards only carry real, attributed words |
| (d) recap ring | `.rk-ring[data-at][data-step] > .rk-hub > .logo` + `.rk-node[data-i][data-on]*` (6-8) | chips placed on an ellipse on whole pixels and popped in turn; one icon tile per chip orbits the inner ellipse (`data-period`, default 48 s); text never rotates; `data-on` lights a chip |
| (e) warm sign-off | `.rk-signoff[data-at] > .rk-so + i.rk-heart[.focal]` | the line inks in, the heart pops after the last word and beats on every beat; `.focal` makes it the video's one highlight |
| (f) ground switch | `section.scene.rk-turn` / `section.scene.rk-light` | `rk-turn` = primary-colour (contrast) scene, mosaic + glow, corner iris in, sparse and compose accepted; `rk-light` = the light mosaic + glow ground |
| helpers | `.rk-head`, `.rk-chips .chip[data-ambient]`, `.rk-app`, `.rk-ul[data-fill]` | type-card headline, drifting chips, a product window, an underline drawn on the beat |

`window.rhythm()` returns the shot list (time, type, label, duration, ground), shots a minute and the share on the primary ground.

### Film pieces (the `film` look, styles.md type 10 "Film grammar"; template `assets/layouts/reel-film/`)
| Piece | Markup (abridged) | What it does |
|---|---|---|
| (g) headline rail | `.rk-rail > h2.rk-say[data-at]*`, each with `span` / `em` chunks, `data-d="0.5"` or `"2b"` per chunk | one slot at the top centre over the product (`.rk-under` holds the window inside the safe box); a line inks in chunk by chunk from its ref, leaves on the next line's ref, all lines share one grid cell (no SHIFT); each line is a shot (`rail`) |
| (h) activity wall | `.rk-marquee[data-at][data-speed="70"] > .rk-mq-row > .rk-chip > .ic + text` (3 rows) + `.rk-mq-mid[data-at]*` + 3 rows | rows are cloned to loop and scroll at a constant whole-pixel speed, alternate rows the other way, staggered so chips never line up; rows arrive with the scene (a dots dissolve reveals a full wall); status lines share one band and swap on their refs (use 2, or a count: the scroll itself does not count for HOLD). Reel-only moving text (`data-ambient`, skipped by G11). Chips crossing the frame edge fail CUTTEXT until the reviewer accepts them (styles.md "Film grammar") |
| (i) cast lockup | `.rk-cast[data-at][data-step][data-light="1b"] > .rk-hub > .logo (+ .rk-tag)` + 4 `.rk-group[data-corner="tl|tr|bl|br"] > .rk-av | .rk-tile > .ic` | hub centred on whole pixels, groups placed at the corners (`data-ix` / `data-iy`, defaults 0.2 / 0.16), hairline links drawn hub to group, groups and members popping 100 ms apart; once landed each group's halo lights in turn every `data-light` until the scene ends. Open on it (logo + rail claim on frame 0) and close on it with `.rk-tag` (the bookend) |
| (j) desktop | `section.scene.rk-desk > .rk-wave + .rk-toast[data-at] + .rk-dock > .rk-dk[.ink][data-label][data-on] > .ic` | primary ground + one highlight wave band (the scene's one gradient); the toast drops in top-right (avatar, name, source, message); a tile lifts on `data-on` and its label appears above it (a separate element on the scene, so PAD judges neither box). A cursor clicking a dock tile needs `data-overlap-ok` on the scene (the pill lands on the dock) |
| dots transition | `section.scene[data-tr="dots"][data-trd="0.9"][data-tr-cell="18"][data-tr-origin="0% 50%"]` | engine.js: the incoming scene appears through a growing dot screen while a solid edge sweeps from the origin side; starts its whole length early, so it is done when the scene's first element lands. Section changes only |
