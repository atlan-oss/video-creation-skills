---
name: make-video
description: "Make any narrated, branded video end to end as an MP4 with word-synced captions. Concept explainers from a doc, page, framework or notes; tutorials; launch clips; before/after comparisons; humorous explainers with a character; slides then a demo; social cuts in 9:16, 1:1 and 4:5. Free local voice by default, paid voices only after a cost check, automated review gates before anything ships. Use whenever someone wants a video, explainer, walkthrough, tutorial, launch video, narrated summary or animated version of a document, even if they don't say \"explainer\". For recording a real product use product-demo; for music-only reels and shorts use social-reel; to fix an existing video use fix-video."
---

# Make a video

One pipeline for every narrated video: brief, script, voice, picture, review, export. Each video is rebuilt from files in
its own folder (`beats.json` for the script, plus `stage.html` for an animated video or a demo plan for a recording), so
it can be re-voiced or fixed one line at a time. Output: `<slug>-<platform>-<aspect>.mp4`, a poster and a transcript.

**For people.** You don't run these commands. Run setup once (`/video-creation-skills:setup`), then tell Claude what video you want and
where the source is ("a 60-second explainer of section 3 of this doc, for LinkedIn"). Claude makes sure your brand kit
exists, asks at most 3 questions, shows you the script, asks before spending money on a voice, and hands you an MP4. Give
feedback in your own words. The rest of this file is written for Claude.

**For Claude.**
- **Paths.** `SK="${CLAUDE_PLUGIN_ROOT}/engine/scripts"` and `REF="${CLAUDE_PLUGIN_ROOT}/engine/references"` in every
  command (literal paths Claude Code fills in; they are not set in Bash). Run scripts through their interpreter. `<dir>` is the video's own folder (new and empty; the scaffold
  creates it), reused by every later command.
- **Context budget.** Read references by section: `python3 $SK/ref.py <doc> [heading words]` (no words: the index with
  sizes); never `cat` engine.md, styles.md or live-demo.md whole (a shell read truncates near 30K, silently dropping later
  sections). Lint prints grouped by code, the full list in `out/lint.txt`.
- **Terms.** *Beat*: one scene; its *lines* are the sentences spoken in it. *Stage*: the animated HTML video (as opposed
  to a screen recording). *Take*: one recording of a demo; *rehearse*: a dry run that prints MISSING (target not found),
  OFFSCREEN (outside the frame) and LATE (lands after the voice names it). *Prep*: off-camera set-up before a take. *Gap*:
  seconds held after a beat. *EDL*: the cut list that retimes a recording to the voice.

## 0. Ready check, then brand
`zsh "$SK/doctor.sh" --quiet` once per conversation: any MISSING line -> tell the user the one-line fix and to run
`/video-creation-skills:setup`, and stop. Then the brand:
`python3 $SK/brand.py resolve` must print a kit folder before step 2. Exit 3 (no kit): run the **brand-kit** skill now
(it looks locally, then searches, then asks), then continue. With a kit, read its `tone.md` and `house-rules.md` once:
they set the voice of every script line and win over the defaults below. Every scaffold bundles the kit into
`<dir>/engine/` (`--brand <kit>` picks a different one). Brand changes later: `python3 $SK/brand.py bundle <kit> <dir>`
and rebuild.

## Rules
Precedence: the user's words in this conversation > the brand kit's `house-rules.md` > the defaults below > references.
Most are enforced by the scaffold and the checks; reasons and numbers: [house-style.md](../../engine/references/house-style.md).
- **Brand**: the kit's colours only (`primary`, `secondary`, `highlight` once per video as `.focal`, `ink`, `positive`);
  its display / body / mono faces; logo + title on intro frame 0, logo on every outro; one hero gradient; self-made or
  licensed music; a character keeps its colours.
- **Captions**: 38 px plain white body face 500, one line, <= 42 chars, >= 1.2 s; stroke only on ink or footage, ink pill
  on light, plain on the primary ground (lint CAPS).
- **Readable text on its colour**: WCAG 4.5:1 under 24 px, 3:1 above, for every label on the ground it sits on (lint
  CONTRAST fails the build).
- **Truthful and safe (G6)**: synthetic data only, never labelled "illustrative"; never record or show secrets, tokens,
  auth / identity / admin screens, real people's personal data or an unfiltered customer list; no blur or redaction
  unless the user asks: choose what to visit instead. Never read a voice API key's value.
- **Honest voices**: the narrator is a stock synthetic voice. Never clone or imitate a real person's voice, and never
  present a synthetic voice as a named real person, unless that person has consented and the user confirms it.
- **Only brands the user may use**: see the brand-kit skill. No fake announcements, ads or endorsements in someone
  else's name; customer names only with permission (anonymise: "a global retailer").
- **Continuity**: every screen change has a visible cause. **Screen before speech**: the page is there when the line starts.
- **House scale is the baseline**: 1280x660 @2 apps, ~110-column terminals, titles ~64 px.
- **Nothing jumps** (SHIFT, GROUND); **text never jitters** (G11); **narration stays on what matters** (PLUMBING).
- **Never cut text** (CUTTEXT, G10); **margins** 27 px, nothing touches (PAD, OVERLAP).
- **Calm camera**: <= ~4 moves a minute, no in-out within 10 s, holds hold still, a push leads its word.
- **No colour flash**; fast-forwards readable (<= x4, longer skips as a "Jump" chip).
- **Frame 0 carries the stake** (HOOK); no headline alone > 2 s (HEADONLY). **The source is the authority.**
- **ffmpeg `-nostdin`**, renders and takes in the background; never poll in a foreground loop.
- **Cursor**: the normal rounded arrow on real screens, the dart on stage scenes (cursor.md).
- **One example thread**: hook, problem and proof name the brief `subject` the product scenes show (check_story THREAD).
- **Count-ups start from 0** with a bar beside each number (COUNTFROM).
- **No still hold > 2 s** in a reel outside the closing card (HOLD, G7).
- **Transitions finish before the first word** (start their length + 0.15 s early).
- **The type is chosen by intent**, not keywords (intent.md).
- **No empty placeholders**: cards and text appear whole on their beat; never ghost boxes waiting on screen.
- **Readable cards and openers**: cards left-aligned with an icon tile, a short bold title and one line; the opening card
  is logo + claim + one line.
- **Confident launches**: a launch or sign-up video says what the product does for the viewer; never argue a settled
  premise; research gets one proof beat at most.
- **Social proof from the user's own material first** (decks, case studies) before the web; keep their caveats.
- **Motion** (brand-motion.md): enter / exit / shift curves, 80-120 ms stagger in reading order, tilt <= 4 deg,
  typewriter on body text only (lints STAGGER, TILT, TYPEHEAD, GRIDLOOK, BGLOUD).
- **Diagram look chosen per scene**: annotated / product / shapes / boxes, by the scenario (engine.md).
- **Reel exemptions** (type `reel` only): snap camera on re-built UI, moving headline chips, no captions without a voice.

## Workflow
Seven steps. Each names the one reference to read first; [workflow.md](../../engine/references/workflow.md) has every flag,
path and worked example. On an unfinished video run `python3 $SK/where.py <dir>` first: it prints the step you are at, the
exact next command and the human check; open your reply with its YOU ARE AT line.

**1. Intake** ([intake.md](../../engine/references/intake.md), [intent.md](../../engine/references/intent.md)). Infer, then
ask at most 3 questions (source, type, audience, platform), each with a default; ask nothing when the request is clear.
`python3 $SK/brief.py infer "<the user's request, verbatim>" --out <parent>/draft.json`. Choose the type by intent: a type
they asked for in any words wins, else the viewer's goal. Record it in brief `intent`; `brief.py infer` / `route` are hints.

**2. Scaffold** ([styles.md](../../engine/references/styles.md)). Recording the real product is a demo path (product-demo
skill); everything animated is a stage path. Stage, short, slides then demo: `zsh $SK/new_video.sh <dir> --from draft.json
--type <type> [--look diagram|scenes] --title "Ship the *report* once" --hook-stake "3 hours a week" [--cta "..."]`
(the CTA defaults to the brand kit's). Set brief `subject`.

**3. Script, then a story review** ([craft.md](../../engine/references/craft.md)). Every beat in `beats.json` gets `q`,
`value`, `next` (`python3 $SK/check_story.py <dir>`); write for the ear, in the kit's voice (`tone.md`, `voice.banned`). A fresh
subagent that has not seen the source reads the `say` lines and each `q`; fix until clean, then show the user the script.
No voice yet.

**4. Voice** ([voice.md](../../engine/references/voice.md)). Default: `python3 $SK/voice.py <dir>` (Kokoro, free, local; pace from
`pause` and `gap`, never speed). Paid voices (ElevenLabs) only when the user wants them: 3-4 candidate stock voices, then
`python3 $SK/voice.py <dir> --engine eleven --voice <id>` prints the cost and a hash; `--approve <hash>` only after the user agrees
to that cost. Ask once whether their ElevenLabs plan is free or paid: free plans carry no commercial licence and require
crediting ElevenLabs, so say so before a free-plan voice goes into anything public. Stock voices only: a cloned or custom
voice of a real person needs that person's consent, confirmed by the user. Reels skip this (music sets the clock).

**5. Build** ([engine.md](../../engine/references/engine.md), [cursor.md](../../engine/references/cursor.md)).
`zsh $SK/build_video.sh <dir> stills` (look at `out/sheet.png`, `zsh $SK/final_sheet.sh <dir>`), `zsh $SK/build_video.sh <dir> lint`,
then `zsh $SK/build_video.sh <dir> video` in the background. Before heavy work outside the scripts:
`bash $SK/wait_idle.sh --for render|take`. Recordings are off until the user names one product: see the product-demo skill.

**6. Review** ([review.md](../../engine/references/review.md), [critic.md](../../engine/references/critic.md),
[fixing.md](../../engine/references/fixing.md)). `python3 $SK/review.py <dir>` must exit 0 (gates G1-G13; fixes in fixing.md).
Then a fresh critic subagent by the fixed protocol, its message the output of `python3 $SK/review.py <dir> --critic-prompt` (the
verbatim prompt, inputs bundled in `out/critic_inputs.md`), and `python3 $SK/compare.py pair` against the nearest earlier video
the user liked, when there is one. A video ships only when every gate passes and every applicable critic row scores >= 4.
Log every user note: `python3 $SK/ledger.py <dir> add "<their words>" --units b3 --kind local|structural`; close it with
`python3 $SK/ledger.py <dir> set fb-001 verified --render out/x.mp4 --at 41.2`. Two structural notes mean re-plan the beats.
- **Endings** (launch and reel by default, any type on request): `python3 $SK/endings.py <dir> --sheet` renders the five ending
  templates (wordmark, made-with, loop, try, recap) into `out/endings_sheet.png`; show it and ask which;
  `python3 $SK/endings.py <dir> --pick <name> --apply`, then rebuild (styles.md "Endings").
- **Promote** (end of every review round): `python3 $SK/ledger.py <dir> promote` lists the verified notes not yet decided, each
  with a suggested rule. Ask the user ONE question, "make these permanent for <brand> videos?", each note in their own
  words with the suggested rule and a default. Never promote without their yes. Yes: `python3 $SK/ledger.py <dir> promote fb-003
  --rule "..."` (writes it into the brand kit's `house-rules.md` with their words and the date); no: `promote fb-004 --no`.
  If the kit is shared with a team, say that the new rule should be re-shared so everyone gets it.

**7. Export.** `zsh $SK/export.sh <dir> <out-folder> [--video out/final.mp4] [--platform linkedin]` writes the MP4, poster
and transcript; same name overwrites, and tags the MP4 metadata as AI-narrated. Give the user the MP4 path. For ads,
testimonials and civic or political topics, also put a short "Voice: AI-generated" line on the closing card by default. Where the platform asks for it (YouTube, TikTok, Meta),
remind the user once to tick its "AI-generated / altered content" label: the voice and visuals are synthetic.

## Choosing the type
By intent: understand an idea = `concept-explainer` (the `diagram` look); see the product do one thing = `product-demo`;
why, then see it work = `slides-then-demo`; do the steps = `tutorial`; know what's new = `launch`; feel old vs new =
`before-after`; follow one thing across tools = `multi-surface-story`; a phone or feed clip = `short-vertical`; "make it
funny" = `humorous-explainer` (the `scenes` look with the character: the kit's own, else the built-in buddy); music only,
no voice = `reel` (a new idea every 3-5 s, shot list first); a launch told as one person's story across tools (a headline
rail over product that stays put, one hard cut, a cast lockup that opens and closes) = `reel` with `--look film`. Length,
aspect, tone, opening, looks, the character and series variation (`--seed`): styles.md "Types at a glance".

## Read next
| When | Read |
|---|---|
| first run on a Mac | [setup.md](../../engine/references/setup.md) |
| any step needs more than the paragraph above | [workflow.md](../../engine/references/workflow.md) |
| a default rule's reason | [house-style.md](../../engine/references/house-style.md) |
| a gate fails or the user names a symptom | [fixing.md](../../engine/references/fixing.md) |
| type, look, ending, character, reel exemptions | [styles.md](../../engine/references/styles.md) |
| stage markup, lint codes, motion graphics | [engine.md](../../engine/references/engine.md) |
| curves, stagger, tilt, text entrances, shimmer grounds | [brand-motion.md](../../engine/references/brand-motion.md) |
| recording a real product | the product-demo skill, [live-demo.md](../../engine/references/live-demo.md) |
