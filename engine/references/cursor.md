# The cursor

Two cursor shapes, one behaviour:
- **Real screens (web and desktop takes): the normal cursor.** The rounded macOS-style arrow, so a recorded product looks
  like someone using it. Drawn in-page by
  `scripts/choreo_lib.js` (the real pointer does not move under browser-tool clicks, and it is parked off the capture
  region) and in post for desktop takes by `scripts/post_layers.py`. Never put the reel dart on real footage.
- **Stage scenes (reels, re-built UI, motion graphics): the dart.** `engine.js` `.s-cursor`; reviewers found the first
  version slightly elongated, so it is a little shorter and wider (tail-to-wing-span 1.15). Agent cursors (`data-name`) use the
  dart in a brand colour plus their name pill.

History: the first demo cursor read as too big and dated; the 18x22 rounded arrow replaced it.
Motion, aim, dwell, scroll, intent, log and click pulse (the rows below) are shared by both shapes.

| Shape | Real screens (normal cursor) | Stage (dart) |
|---|---|---|
| Path | rounded arrow `M2.6 1.9c0-.8.9-1.2 1.5-.7l11.1 9.4...` (choreo_lib.js / post_layers.py `PATH`) | dart in a 24-unit box `M3 2L8.8 20.03L11.81 12.69L19.28 9.73z` |
| Size | 18x22 CSS px of the 1280 px capture (after the 1.39x inset and push-ins it stays modest) | 35 px of a 1080 frame for the 24-unit box (35/24 px per unit) |
| Fill / stroke | #111318, 1.4 px white stroke, rounded joins | the ink token (agent cursors: brand primary, secondary, highlight), 1.4-unit white stroke |
| Shadow | drop-shadow(0 2px 3px rgba(0,0,0,.28)) + a 1 px hairline at .35 | drop-shadow(0 2px 3px rgba(0,0,0,.18)) |
| Hotspot | the tip (2.6, 1.9) | the tip (3, 2) |

| Property | Value | Why |
|---|---|---|
| Motion | ease-in-out cubic along a slight arc (bulge 8% of the distance, max 40 px); duration 0.4 s + 1 s per 1400 px, clamped 0.45-1.1 s (~0.7 s for 400 px) | a fixed 0.7 s made 1000 px hops whip at 4000+ px/s; hands speed up and slow down and never move in straight lines |
| Aim | `move(el, 1.05, 0.5)` parks the tip 10 px right of the element's box (`fx > 1`: `(fx - 1) * 200` px past its right edge; `fy > 1` likewise below), so the arrow sits beside a label, never on it; `fx <= 1` aims inside the box (x offset capped at 240 px) | a critic scored a cursor parked on the named text Cursor 3 |
| Dwell | 0.3 s at rest on the target before every click (`click(el, {dwell})`) | the viewer sees where it will click (0.1 s was too short) |
| Late targets | `clickWhen(getter)` / `moveWhen(getter, fx, fy)` poll up to `o.wait` ms (default 6000) for anything that appears after a search, a load or a tab switch, then click / move; MISSED in the take log if it never comes | a list filtered 1.5-4 s after typing and a fixed-clock row click missed |
| Scroll | eased (in-out) at ~750 px/s, 0.35-1.4 s: `scrollSmooth(box, dy)`; deskdrive scrolls the same way | browser `smooth` and constant-speed wheel bursts read as jumps |
| Intent | move only to what the voice names; when the narration names a target by another word ("a named owner" for the owner's name), say so: `move(el, fx, fy, {as: 'owner'})`, logged as `named` | review.md "Craft metrics" |
| Log | every move / click logs `tc` (the narration time its step was cued, i.e. its word), click `travel` and `dwell`, and `named` | camera.py leads `tc`, not the cursor's arrival; review.py computes peak speed, whips, dwell, moves/min and unnamed idle moves from this log |
| Click | 140 ms press (scale .86, eased .12 s), primary-colour pulse 10 -> 34 take px (stage: x1.375), fill the brand primary at .18 alpha, border .55, 450 ms ease-out fade (agent cursors pulse in their colour) | a hard 3 px ring looked like a target reticle (an earlier stage ripple was one; it now uses this pulse) |

Where it lives: the normal cursor in `choreo_lib.js` (`CUR`, `glide`, `ring`) and `post_layers.py` (`PATH`, `TIP`,
`_cursor`), kept identical to each other; the dart in `engine.js` (`CUR`, `CUR_FILL`, `cursorPos` / `cursorFrame`; the
shadow and pulse in `base.css` `.s-arrow` / `.s-ripple`). Motion lives in all of them plus `deskdrive.swift` (`moveDur`,
`glide`, `DWELL`): change motion everywhere together. The stage path uses
the same motion as the takes: a `data-path` key is an arrival, a `click` / `down` key arrives 0.3 s early and dwells,
moves take 0.4 s + 1 s per 1400 take px (stage px / 1.375) on the same arc.

Desktop takes draw the normal cursor in post (`scripts/post_layers.py`, from the shot log: deskdrive logs each move's `dur`,
and post_layers draws the same in-out arc; takes logged by older versions keep the old 0.7 s ease-out).
A cursor change needs a new web take (it is baked into the recording); a desktop take only needs re-assembly; a stage
scene only needs a re-render. Preview a change before re-recording: render both on a cursor-free frame of the take (after the flash, before
`show()`), e.g. a throwaway `out/cursor_preview.html`.
