# Composed scene layouts (16:9): the `scenes` look

The default look for humorous explainers only (styles.md "Looks"). Concept and framework explainers use the `diagram` look
(`assets/layouts/diagram/`, engine.md "Diagram look") unless the user asks for a character.

Why these exist: reviewers found scenes with a lot of blank space weak, and enlarging everything to fill them (an
over-zoomed round) was worse. The answer is composition, not scale: keep the baseline type (title 64, body 32, label 24,
eyebrow 20) and let ONE visual own the frame. The reference pattern is a concept explainer where every scene is one
diagram across the safe width, and a humorous explainer that uses all four layouts with Chip.

Rules every layout keeps:
- One grid: 96 px side margins (`--sx`), the eyebrow and title on the same top-left line in every scene, the set below
  them filling y ~300..900 (the caption band starts ~960).
- One focal visual sized to own the stage: a diagram, a chart, a product card, or a character at character size: the
  character (buddy by default, or the brand kit's own: narrator / guide, `--cw` 200-380) or Chip (the generic agent, `--cw` 250-340, with a prop: desk, stack of
  tables, calendar). Whitespace frames it; it is not leftover. Roles: assets/characters/README.md.
- The COMPOSE lint (engine.md "Composition") must pass: content spans >= 80% of the safe width and >= 50% of its height,
  and everything but the eyebrow/title covers >= 25% of the safe area.

| File | Layout | Use for |
|---|---|---|
| `stage-character.html` | title over a full-width set: Chip + prop left, one visual right | the agent doing / suffering the thing (bars, a chat thread, a calendar) |
| `split-visual.html` | text column (title, one body line, source at the foot) beside a chart, the character presenting | a number scene; a claim with its evidence |
| `diagram-wide.html` | title over one SVG 1728 units wide | mechanisms, flows, before/after structures |
| `stage-product.html` | Chip -> connector with the character as guide -> a real product card at native pixel size | the payoff: the product doing the thing |

Paste a section into the stage, rename the refs (`B_0@word`) and the words. Classes are in base.css with a `c-` prefix
(generic names collide with base components: `.term` is the dark terminal box, `.split` the two-pane card).
