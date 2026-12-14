# buddy

The plugin's default character: an original, brand-neutral procedural character drawn in SVG by `buddy.js`. A soft
rounded-square body on two stubby feet, two simple eyes with upper and lower eyelids, two brows, and a small floor
shadow. The eyes and brows carry the emotion; a glow behind the body carries the voice.

Open `preview.html` in a browser to see every state (slider = t; query overrides `?t=2.7&theme=dark&glow=dots&state=happy&voice=0`).

## Colours
Read once at mount from the CSS variables in scope of the host element, so the character follows the brand kit
(`brand.css` sets them on `:root`). Any CSS colour works; an empty or invalid value falls back to the plugin's neutral defaults.

| Variable | Used for |
|---|---|
| `--primary` | body (with a lighter top and darker base), feet, eyelids; brows are a darker shade (a lighter one on a very dark body) |
| `--secondary` | the voice glow, listening arcs, thought dots, scan line, particles (dark theme); on a light theme a pale secondary is pulled toward the primary so the glow stays visible |
| `--highlight` | the 'done' check badge, the 'surprised' alert mark, twinkles |
| `--ink` | pupils, particles (light theme), floor shadow |

`mount(el, {colors: {primary, secondary, highlight, ink}})` overrides any of them.

## Determinism
Every pose is a pure function of `t` (seconds): rendering the same `t` twice gives identical DOM and identical frames,
in any order. No CSS animation, `requestAnimationFrame`, timers, `Date` or `Math.random`; particles and confetti use a
seeded PRNG. States cross-fade over 0.25 s. One-shots (`curious` tilt, `focused` squint, `surprised` pop, the `done`
badge) hold their end pose.

## API (`window.Mascot`)
The global keeps its historical name so `engine.js` needs no change. `Mascot` is a ready instance; `Mascot.create()`
returns another. Every setter returns the instance, so calls chain.

| Member | What it does |
|---|---|
| `STATES` | the state names below, in order |
| `create()` | a new, independent instance (several characters on one page) |
| `mount(el, {theme, glow, size, colors})` | draws into `el`. `theme`: `light` (default) or `dark`; `glow`: `aurora` (default), `halo`, `ripple`, `dots`; `size`: px box when `el` has no inline `position` (default 260). Falls back to `el.dataset.theme` / `el.dataset.glow` |
| `schedule([{t, state}])` | state changes over time; an unknown state throws |
| `voice({fps: 100, v})` | speech glow from a loudness envelope (`window.MASCOT_ENV`, written by `scripts/envelope.py`) |
| `words([{s, e}])` | fallback speech glow from word timings (a soft bump per word) |
| `lines([{s, e}])` | spoken lines: a low resting glow holds through each line so it never strobes between words |
| `place([{t, x, y, scale, dur}])` | narrator moves: centre in stage px, eased over `dur` (default 0.9 s) |
| `render(t)` | draws the frame at `t`; returns `true` |
| `wire(timeline)` | narrator mode: mounts on `#mascot` and reads its `data-states` / `data-place` (called automatically) |

Loading `buddy.js` after `engine.js` wraps `window.setup` / `window.render` once, so the narrator renders with every frame.
The body group carries the class `m-body`; the engine's layout lint measures that box.

### Engine use
`brief.py` copies this file into each video as `engine/character.js`; the stage loads it after `engine/engine.js`.

```html
<div class="char" data-char="buddy" data-pose="idle" style="--cw:300px"
     data-poses='[["b3_1@reads","working"],["b4_0@written","allset"]]'></div>
```

Floating narrator (one per stage, before `#cap` so captions draw on top):

```html
<div id="mascot" data-states="b1_0:attentive; b2_0@five:thinking; b4_1+0.3:done"
     data-place="b1_0:420,560,1.6; b2_0:1700,780,0.8" data-theme="light" data-glow="aurora"></div>
```

Refs follow the engine (`b2_1`, `b2_1@word`, optional `+0.3` offset). After any re-voice or re-time, re-run
`scripts/envelope.py <videoDir>`: a stale `envelope.js` throws rather than drawing a wrong glow.

## States

| State | Reads as |
|---|---|
| `idle`, `neutral` | breathing, blinking |
| `listening` | slight lean, brows up, soft sound arcs on one side |
| `thinking` | eyes drift up, one brow raised, three thought dots pulse in turn |
| `acting` | small busy shuffle, eyes darting, brows set |
| `done` | small hop, smiling eyes, a check badge pops in (highlight) |
| `curious` | head tilt, one brow up (one-shot) |
| `happy` | hop, smiling eyes, twinkles |
| `focused` | eyelids half down, brows lowered, slight zoom (one-shot) |
| `surprised` | eyes widen, brows jump, an alert mark pops in (highlight) (one-shot) |
| `scanning` | a scan line sweeps side to side, eyes track it |
| `party` | bigger hop, smiling eyes, confetti |
| `allset` | small hop, smiling eyes, scattered dots settle into a calm ring over 2.2 s |
| `working` | dots drift round a tilted orbit, eyes follow |
| `attentive` | leans in, brows up, rows of dots travel past on a gentle wave |
| `sleeping` | eyes closed, slow breathing, a drifting "z" |

## Bring your own character
A brand kit can replace buddy with its own character: put a script in the kit and point `brand.json` at it.

```json
"character": {"script": "characters/our-character.js", "name": "Our character"}
```

The script must expose the same API on `window.Mascot` (at minimum `STATES`, `create`, `mount`, `schedule`, `voice`,
`words`, `lines`, `place`, `render`, `wire`), accept every state name above (unknown names may map to the nearest one),
keep every pose a pure function of `t` (no CSS animation, rAF, timers, `Date`, `Math.random`), mark its body with the
class `m-body`, and wrap `setup` / `render` the same way when loaded after `engine.js`. Copy `buddy.js` as the starting
point and redraw `build()`; the timing, voice and placement code can stay as is. Only use artwork the brand owns.
