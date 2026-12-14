# Brand motion (the default motion language)

The plugin's own motion system, mapped to what the engine does: curves, stagger, tilt limits, text entrances and dynamic
grounds. It is the default for every brand; a brand kit may override timing later (its `house-rules.md` wins over this
file, as over [house-style.md](house-style.md)). The house style wins where the two differ; the differences are listed at
the end.

## Principles (use them to judge a scene, critic row "Brand motion")
| Principle | Means on a stage | Engine support |
|---|---|---|
| **Surface the hidden** | motion reveals structure that is already there (a node lights, a path draws, a layer lifts); nothing is invented to fill time | draws, `data-on`, iris on a layer |
| **Nothing moves alone** | one element moving makes its neighbours respond; changes ripple outward | `data-cascade`, automatic peer cascade, grid ripples |
| **Alive by default** | a held frame breathes (a pulse, a shimmer), it is never a dead frame | shimmer grounds, hotspot pulse, mosaic |
| **Bigger than the frame** | grids and camera moves imply a world past the edges | full-bleed grids, a slow push |

Product moments are quick and exact; brand moments (intro, outro, a launch turn) are cinematic. Every animation earns its moment.

## Curves (engine.js `BR_ENTER`, `BR_EXIT`, `BR_SHIFT`)
| Motion | cubic-bezier | Used for |
|---|---|---|
| Enter | `(0.33, 1, 0.68, 1)` | every `data-at` entrance (except `spring`, `iris`), scene transitions in |
| Exit | `(0.32, 0, 0.67, 0)` | `data-until` exits, the outgoing scene of a transition |
| Shift | `(0.33, 0, 0.67, 1)` | camera keys (default `data-cam-ease="shift"`), `data-fx="settle"` |

The camera's lead is half its move (0.8 s for the 1.6 s default), so the move's midpoint lands on its word: a push still
leads its word (Calm camera ruling). `data-cam-ease="out"` is the old cubic-out with a 0.4 s lead. Reels keep `snap`.
`html[data-ease="legacy"]` restores the engine's older curves: use it only to re-render a video already shipped.

## Stagger (lint `STAGGER`)
Elements entering together stagger **80-120 ms** in **reading order**.
- Automatic: peers (same parent, tag and first class: cards in a row, list items, diagram nodes) that would enter at the
  same instant cascade 0.1 s apart in DOM order. Exempt: frame 0 (the intro builds whole: HOOK), logos, draw-on edges,
  kinetic words (they follow the voice).
- Explicit: `data-cascade="0.1"` on the parent (0.08-0.12; `"0"` turns the automatic cascade off for that parent).
- `STAGGER` fails peers < 80 ms apart that are not the same instant (two words close together), and a later sibling
  entering before an earlier one inside 150 ms. Fix: `data-cascade`, or trigger each on its own word.

## Perspective tilt (lint `TILT`)
Products are physical objects: panels angled in space, stacked in layers, lit from the side. **Max 4 deg.**
- `.tilt-l` / `.tilt-r` (base.css: rotateY 3, rotateX 1.5, side shadow) on a **wrapper** around a product frame. Never on
  the element carrying `data-at` (its entrance rewrites `transform`, so the tilt silently disappears). Footage only:
  tilted type rasterises soft, so never a text card.
- `TILT` fails any element tilted out of plane > 4 deg, or a product frame (`.browser .shot .phone .textcard .bleed
  .panel`) rotated in plane > 4 deg.

## Text entrances (lint `TYPEHEAD`)
| Name | Tone | `data-fx` |
|---|---|---|
| The Settle (default) | fade + translate into place, from any edge | `up` (default), `down`, `left`, `right` |
| The Emerge | blur-to-sharp focus pull, hero moments only | `blur` |
| Typewriter | per character, **body text only, never headings** | `type` (+ `data-cps`) |
| Sharp Cut | instant, staggered per word | `data-kt` kinetic type (each word on its spoken word) |
The engine's own `data-fx="settle"` is a giant word settling into its slot (a Shift), not The Settle above.
`TYPEHEAD` fails `type` on h1-h3, `.ttl/.title/.headline/.hero/.big`, or anything >= 44 px.

## Dynamic backgrounds (`data-ground`, lints `GROUNDNAME`, `BGLOUD`, `GRIDLOOK`)
Shimmer-cell grids standing for the system behind the product. A canvas drawn as a pure function of t: rounded cells, three ripple
fronts from seeded origins (activity spreads through neighbours), a few cells always breathing.
| `data-ground` | Field | Use for |
|---|---|---|
| `grid-dark` | a deep shade of the primary colour, secondary-coloured cells, centre a little quieter | **header slides only** (intro, chapter, outro `.vcard`) |
| `grid-light` | the scene's own light ground, faint primary cells | content-heavy scenes: diagrams, product frames |
| `ambient` | diffused secondary-coloured light over the primary; cells at the edges only, the centre quiet for titles | **header slides only**: a centred title card, the launch turn card |
- `data-ground-opacity` (max **0.5**), `data-ground-speed` (**1-4x**; faster when the foreground is calm, slower under busy
  foreground motion). `BGLOUD` fails values outside the range (the engine clamps; set what you mean).
- `grid-dark` and `ambient` switch the scene to light type (white titles, secondary emphasis, the inverse logo), so any card design
  reads on them. **Header slides only** (behind content it competes with what the viewer must read): `GRIDLOOK`
  fails `grid-dark` or `ambient` on any scene that is not a `.vcard` (intro, chapter, outro). Content slides (diagrams,
  product frames, kinetic type, stats) take `grid-light` or no ground: the dark primary field kills contrast and SVG labels escape
  the CONTRAST check.
- `ambient` is a hero gradient: it counts toward one-per-video (check_brand.py).
- `GROUNDNAME` fails an unknown token (it would draw nothing).
- review.py G7 sees a shimmer as change, so a dead foreground over a grid passes G7: the critic's Brand motion row judges it.

## Logo (not built yet: next round)
Planned: a **converge** build (fragments converge, the secondary colour settles last) for hero intros, launches, keynotes;
a **wordmark build** (an oversized first letter, the rest build out, then the tagline) for standard outros. Final logo frame held >= 1.5 s; never flash the logo < 1 s; no
social handles or QR codes on the closing card. Today the engine's logo is a hard cut + spring (`data-fx="spring"`) and the
outro is the wordmark card; keep the closing card clean and its hold >= 1.5 s until the animations exist.

## Where the house style differs from a typical brand motion page (the house style wins)
- **Captions**: many brand motion guides specify karaoke captions (each spoken word recoloured on a translucent bar).
  The plugin keeps its caption rule (38 px plain white body face, weight 500, one line; [house-style.md](house-style.md)):
  karaoke colour changes pull the eye off the picture.
- **Dark cards on a light video**: a brand may allow a dark grid on intros; the GROUND rule still fails a dark card on a
  light video. On a light video use `ambient` or `grid-light` for the intro.
