# Intake: the video brief

Every video starts with `brief.json`. Infer first; ask only what you cannot infer; never more than 3 questions, each with a
recommended default the user can accept with "yes". Everything downstream (scaffold, look, captions, voice, music, lint
hold, export names) reads the brief.

## 1. Infer from the request
```bash
SK=<plugin>/engine/scripts
python3 $SK/brief.py infer "<the user's request, verbatim>" --out /tmp/draft.json   # draft brief + 'inferred' / 'assumed' + up to 3 questions
```
It first checks whether the user named a type (styles.json `names`: "slides first, then the real product" =
slides-then-demo, "a how-to" = tutorial, "TikTok" = short-vertical; "a short video" is not a short), then routes on the
source when the request carries a readable path (1b), else scores the request against each style's trigger words) and reads aspect (or the platform's: LinkedIn feed 1:1, TikTok / Reels / Shorts 9:16), platform, audience ("leaders",
"head of", "VP" = exec, before any "team"), surface ("Claude Code", "terminal" = a recorded CLI tutorial), humour, length
and a source path. Soft words (the brand kit's `voice.soft`) come back as notes, not errors.
Treat its output as a draft: you read the request better than a keyword match. Fill or overrule from context:

| Field | Infer from | Default when silent |
|---|---|---|
| `type` | the verb and the artefact: "explain X" = concept-explainer; "show the product" = product-demo; "how do I" = tutorial; "slides then a demo" = slides-then-demo; "announce" = launch; "TikTok / reel" = short-vertical; "make it funny" = humorous-explainer; "old way vs new way" = before-after; deck -> app -> tool = multi-surface-story | concept-explainer |
| `look` | the visual language inside the type (styles.md "Looks"): `diagram` (the house look: one SVG diagram per scene, lit as named) for concept / framework explainers; `scenes` (composed scenes with Chip) for humour or when the user asks for a character | type default: concept-explainer = diagram, humorous-explainer = scenes |
| `audience` | who the user names; external platform = external | practitioner |
| `tone` | the style (styles.md) | style tone |
| `humour` | explicit words; short-vertical and before-after default light; everything else none | style default |
| `length_s` | explicit; else the style's range, lower third | style |
| `aspect` + `platform` | platform words; LinkedIn feed = 1x1 or 4x5; Reels/TikTok/Shorts = 9x16; docs/YouTube = 16x9 | style |
| `source` | a path or the page in context | ask |
| `external` | customer/prospect/exec or a public platform | true if public |
| `cta` | the brand kit's `cta`; never "learn more" | brand kit `cta` (empty = no CTA card) |

## 1b. Choosing the type: by intent ([intent.md](intent.md))
You choose the type from what the person wants, in any words, and record it in brief `intent`; a type they asked for is
always followed. The `type` that `infer` prints (keywords) and `brief.py route` (content signals) are hints only.

## 2. Ask only what changes the video
Priority: source of truth > type > audience > platform/aspect > humour. Skip a question when a wrong guess is cheap to fix
later (length, music, voice). Format:

> Three quick ones (defaults in brackets, reply "go" to accept all):
> 1. Source for the claims? [the playbook section open in this chat]
> 2. Who watches: practitioners, execs, customers? [practitioners]
> 3. Where is it posted? [LinkedIn feed, 1:1]

## 3. Resolve the look and scaffold
```bash
$SK/new_video.sh <dir> --from /tmp/draft.json --seed N --subject "<the one thing the demo shows>" --title "Your budget was *<that number>*" --hook-stake "31.8% right" \
    [--type <style>] [--look diagram|scenes] [--format 9x16] [--audience exec|customer|practitioner|internal] [--platform P] [--length S]
    [--source F] [--external|--internal] [--proof "A|B|C"] [--kicker K] [--cta C] [--surface web|desktop|cli]
```
`--look` overrides the type's default look (`--type concept` and `--type humour` are accepted shorthands). `--from` keeps what infer worked out (audience, platform, length, source, external, request); flags win over it. The kicker
defaults to empty (it is on screen at frame 0; never the style's name); an internal audience never gets a sales CTA ("Book a demo").
`--type slides-then-demo` scaffolds the whole project: `<dir>/brief.json` (the one brief), `<dir>/slides/` (stage;
`slides/brief.json` links to it), `<dir>/story.json`, and `<dir>/demo/` via `new_demo.sh --no-intro --brief ../brief.json`
when `--surface` is given (the slides are the intro; the demo keeps the slides' voice). `--seed` picks the series variant (intro card, outro card, signature transition, background, layout, theme, caption mode,
music bed, Kokoro voice) inside the style's allowed set; consecutive seeds differ on every dimension. Omit it and the seed is
(number of sibling videos with a brief) + 1, so a folder of videos never repeats a look back to back. `brief.py resolve
<brief.json> --seed N` re-rolls the look of an existing project; `brief.py check` lints the brief (banned words, em dashes,
two gradient frames).

## brief.json fields
`type, audience, tone, humour (none|light|bold), length_s, aspect, platform, source, external, external_ok (launch: false
until the claims are verifiable on the brand's public website), title (one *emphasised* span), subject (the one example the product scenes show; the hook names it too,
check_story THREAD; `"A|B"` lists aliases; `thread_ok: true` accepts), kicker, hook_stake (the number or stake frame 0
shows), proof[] (launch intro pills), cta, foot, slug, seed, surface, variant{intro, outro, tr, bgx, layout, theme, caps,
music, voice (the Kokoro voice; beats.json carries it as "kokoro_voice"), eleven_preset, wpm, tts_speed, gap, wm}, engine
(stage|live|story|slides+live), hold (optional lint settle seconds), final (optional path of the finished file for
export.sh), inferred[], assumed[], notes[]`.

## Brief rules
- One audience depth per video (exec, practitioner, expert); mixed depth reads evasive.
- One CTA, from the brand kit's `cta` unless the user gives one. Strong: "Book a demo at example.com/demo", "Read the
  docs at docs.example.com/...", "See it at example.com/<feature>". An empty kit `cta` means no CTA card: say so.
- External videos: synthetic data, no customer names unless approved, and the script checked against the brand kit's
  `tone.md` and `house-rules.md`. A launch of a product with no public page yet: claims sourced to the product UI shown,
  `external_ok: false` until the page ships (internal only until then).
- Brand words: banned words come from the brand kit's `voice.banned` (with the word to use instead) on top of a small
  generic default list in the scripts (AI-writing tells: "leverage", "unlock", "seamless", em dashes); `voice.soft` words
  are allowed but noted: prefer a plainer word when it is your word, not the user's.
- The style decides structure; the user's words decide content. If the request fights the style (a 30 s tutorial), say so
  and offer the closer style.
