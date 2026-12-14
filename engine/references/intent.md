# Choosing the video type by intent

The type is a judgement about what the person wants, made by you (the model), not a keyword match: reviewers found
keyword routing picked the wrong type for requests that never named it. `brief.py infer` and `route.py` still print a keyword hint and content signals;
treat them as hints that can be wrong (on 12 paraphrased requests the keyword pick missed 6). Record the decision in
`brief.json` `intent` (below) and pass the type to the scaffold with `--type`.

## 1. Read the intent: three questions
Answer each in a phrase, from the request, the conversation and the source:

1. **Did they ask for a type, in any words?** "Walk our support team through connecting the billing webhook" asks for a tutorial; "just music
   and the UI moving, nobody talking" asks for a reel; "something for Instagram" asks for a vertical short; "make people
   laugh" asks for humour; "a product demo of chapter 1" asks for a product demo even though the chapter is conceptual.
   A type they asked for is followed, always, even when the content suggests another.
2. **What should the viewer be able to do after watching?** (only when nothing was asked)
3. **What is the content?** An idea, a product surface, a procedure, news, a contrast, a flow across tools.

## 2. Map the viewer's goal to a type

| The viewer should... | Type |
|---|---|
| understand an idea, framework, mechanism or "why" | concept-explainer (diagram look) |
| see the product do one thing on real screens | product-demo |
| get why it matters, then see it work in the product | slides-then-demo |
| do the steps themselves (set up, connect, install, configure) | tutorial |
| know what is new or shipped | launch |
| feel the difference between the old way and the new way | before-after |
| follow one thing across several tools (deck, app, terminal) | multi-surface-story |
| stop scrolling on a phone feed: one claim, under a minute | short-vertical (format; the goal decides its story) |
| laugh, and take away one real point | humorous-explainer |
| get excited by the product with music only, no voice | reel |

Format and tone (short, humour, reel) come from what was asked or from the destination (Instagram, TikTok, "nobody
talking"); a source document never makes a video funny or vertical on its own.

## 3. Tie-breaks
- A named product with "explain", "why" or "help them get it" = slides-then-demo; a named product with "see", "show",
  "in action" = product-demo.
- "Short", "quick", "a minute" = brief, not vertical, unless a phone feed or 9:16 is named.
- Procedure words in the content ("1. Open... 2. Click...") make a tutorial only when the viewer is meant to do them; a
  playbook's numbered rules are ideas (concept-explainer).
- Genuinely two-way (the goal could be either of two rows): pick the likelier, and put the type in your intake questions
  with that pick as the default. Never ask about the type when the intent is clear.

## 4. Record it
```json
"intent": {"asked": "walk them through connecting the billing webhook (a tutorial)", "goal": "support agents can connect the webhook themselves",
           "content": "the webhook set-up page", "type": "tutorial", "type_from": "asked"}
```
`type_from`: `asked` (rule 1) or `intent` (rules 2-3). `brief.py scaffold --type <t> --intent '<json>'` writes it;
`brief.py check` warns when a brief has no `intent`.

## 5. Keep the judgement honest
`assets/intent_cases.json` holds requests (most phrased without the type's keyword) with the expected type.
After changing this file, check a fresh, cheap model against it, blind:
```bash
python3 $SK/intent_eval.py prompt > /tmp/intent_prompt.md      # this rubric + the cases, no answers
# give the prompt to a fresh Sonnet/Haiku subagent; save its JSON answer as /tmp/intent_answers.json
python3 $SK/intent_eval.py score /tmp/intent_answers.json        # exit 1 on any miss
```
Cases marked `heldout` are never quoted in this file; `prompt --heldout` tests only them, which is the honest score (the
other cases include this file's own examples). `intent_eval.py keywords` shows what keyword matching alone would get.
