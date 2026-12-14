# Characters and props

Two characters, two roles. The narrator explains; the agent is the one who gets it wrong. Never swap those roles.

| Character | `data-char` | Role | Size on 16:9 (`--cw`) |
|---|---|---|---|
| **buddy** (`buddy/`, default; a brand kit may supply its own) | `buddy` | the narrator, presenter or guide: hosts the hook, hands over the context, presents the proof, sits above the closing line. The default character of the `scenes` look | presenter 330-420 (left third or its column), guide / companion 170-220, card 220 (9:16: 260) |
| Chip (drawn in `scripts/engine.js`) | `agent` | the generic AI agent: the one that guesses without context, struggles, then reads the right answer | 330 standing alone, 230-300 on or behind a prop |

## The character (buddy, or the brand's own)
`buddy/buddy.js` is an original procedural character: a rounded-square body, two eyes with eyelids, two brows. Its
colours come from the brand kit (`--primary` body, `--secondary` glow and accents, `--highlight` for the 'done' and
'alert' accents), so it is always on palette. Full API, states and the bring-your-own contract: `buddy/README.md`.

A brand kit can ship its own character: `brand.json` `"character": {"script": "characters/x.js", "name": "..."}`. The
script exposes the same API on `window.Mascot`, so stages and the engine work unchanged. Without one, buddy is used.

```html
<div class="char" data-char="buddy" data-pose="idle" style="--cw:300px"
     data-poses='[["b3_1@reads","working"],["b4_0@written","allset"]]'></div>
```

| State | Reads as | Use on |
|---|---|---|
| `idle`, `neutral` | breathing, blinking | default; a calm presenter |
| `attentive` | leans in, brows up, dots travel past on a wave | the hook, listening to a question |
| `listening`, `thinking` | lean with sound arcs / eyes up with thought dots | a question being asked / worked on |
| `working`, `scanning` | dots orbit it / a scan line sweeps | reading, looking things up |
| `curious`, `surprised`, `focused` | tilt / eyes pop with an alert mark / eyes narrow (one-shots: they hold the end pose) | a reveal, a wrong answer, reading closely |
| `happy`, `done`, `allset`, `party` | hops with smiling eyes and twinkles / a check badge / scattered dots settle into a ring / confetti | the payoff, the closing card |
| `acting`, `sleeping` | busy shuffle / dozing with a "z" | rarely: a running job; "idle" jokes only |

Chip's pose names also work on the character (confident -> idle, cheer -> happy, sweat -> surprised, shrug -> curious,
read -> focused), so a template swaps characters by changing `data-char`.

Rules:
- **Role**: narrator, presenter or guide. In a humour script the agent who fails is Chip (or another generic agent).
- **Size and place**: presenter in the left third or its own column at ~1.6x (330-420 px box), companion / guide at
  ~0.8x (170-220 px); 80 px from the frame edge; never over the caption band, the logo slot or key text. It is one
  visual with its own column or cell (OVERLAP lint); the body is the middle ~55% of its square box, so on a
  left-aligned card pull the box back by 20% of `--cw` to line the body up with the text (`cards.py` does it).
- **Motion**: idle motion only on the character (it breathes, blinks, hops; G11 skips its box). No other element moves
  with it. A state change cross-fades over 0.25 s and counts as a visible cause (G3). Particle scenes stay inside the
  box, faded at the sides (base.css), so they never spill onto a card.
- **Voice glow**: `envelope.js` (narration loudness, from `scripts/envelope.py`) drives it; `build_video.sh` writes it
  after every re-time when the stage uses the character, and the stage loads it before engine.js. No file: the word
  timings drive it. `data-voice="off"` keeps it dark (a character that is not the speaker); `data-glow` = `aurora`
  (default), `halo`, `ripple`, `dots`.
- **Look**: the `scenes` look, cards and shorts. The `diagram` look (house look for concept explainers) has no
  character unless the user asks for one.

Narrator mode (a floating presenter that moves between places: presenter on the hook, then a corner companion): one
`<div id="mascot" data-states="b1_0:attentive; b2_0@five:thinking" data-place="b1_0:420,560,1.6; b2_0:1700,780,0.8"></div>`
before `#cap` (`data-place`: `ref:x,y,scale[,dur]`, centre in stage px). The character script wires it itself. Check
every placement against the frame's cards and the caption band in the stills: the lints do not see it.

## Chip and props
Chip is an original character drawn for Video Creation Skills: an outline robot, a rounded-rect head on a smaller rounded-rect body,
one thin indigo stroke throughout (~2 px at 150 px wide), white and indigo-tint fills, ink dot eyes, a cyan antenna
bulb. On 16:9 Chip is part of the scene, not an icon: `--cw` 330 standing alone (one scale per video, in a 380 px
column), 230-300 on or behind a prop (assets/layouts/compose/). Never inflate the type to match him. It lives in
`scripts/engine.js` (`CHARS.agent`, `PROPS`), so every project's private engine copy carries it; the stage only places it.

```html
<div class="char" data-char="agent" data-pose="confident" style="--cw:150px"
     data-poses='[["harder_1@still","sweat"],["answer_1","read"],["answer_2@written","cheer"]]'></div>
<i class="prop" data-prop="clock" data-time="9:00" style="--pw:140px"></i>
```

| Pose | Reads as | Use on |
|---|---|---|
| `confident` | hands on hips, small smile | the setup, "100% sure" |
| `sweat` | hand to head, one cyan drop, flat mouth, tilted brows | the wrong answer, "Still wrong." |
| `shrug` | palms up, worried brows | the missing context ("nobody told Chip") |
| `read` | holds a certified card (cyan check) | reading the right answer |
| `cheer` | arms up, open smile | the payoff |

Props: `desk`, `clock` (`data-time="H:MM"`), `tables` (a stack), `badge` (certified shield): Chip's indigo line, a
fixed 3 px stroke at any `--pw`, white / tint fills. A prop Chip stands on or behind overlaps him on purpose:
`data-layer` on the one in front. Motion: a slow bob and a blink, automatic; a pose switch squashes for 0.25 s. Layout
and margin rules: engine.md "Characters and props".
