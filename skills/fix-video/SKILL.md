---
name: fix-video
description: "Fix, re-voice or revise a video this plugin already made, from feedback in the user's own words: echo or muffled voice, pacing, a wrong word, cut-off text, jumpy zoom, captions, too quiet, off-brand colours, a new logo, \"make it shorter\", \"all our videos look the same\". Use whenever someone gives notes on a Video Creation Skills video, wants a new aspect ratio or language version, or wants to pick up an unfinished video."
---

# Fix a video

**Paths.** `SK="${CLAUDE_PLUGIN_ROOT}/engine/scripts"` (a literal path Claude Code fills in; not set in Bash).
Read `${CLAUDE_PLUGIN_ROOT}/skills/make-video/SKILL.md` once (rules and review steps).

0. **Ready check**: `zsh "$SK/doctor.sh" --quiet`.
1. **Find where it stands**: `python3 $SK/where.py <dir>`; open the reply with its YOU ARE AT line. No folder given: look
   for folders with a `brief.json` near the working directory and ask which, with the newest as the default.
2. **Log every note in the user's words** before fixing it: `python3 $SK/ledger.py <dir> add "<their words>" --units b3 --kind
   local|structural`. Two structural notes mean re-plan the beats rather than patching.
3. **Map the symptom to its fix**: `python3 $SK/ref.py fixing` (index) then the matching section. Brand changes (new
   colours, logo, font, CTA): update the brand kit, then `python3 $SK/brand.py bundle <kit> <dir>` and rebuild.
4. **Rebuild only what changed** (one line re-voiced, one beat re-rendered), then `python3 $SK/review.py <dir>` must exit 0, and
   close each note: `python3 $SK/ledger.py <dir> set fb-00N verified --render out/x.mp4 --at <seconds>`.
5. **Promote** taste that should hold for every video of this brand (make-video step 6 "Promote"): one question, the
   user's yes, then it lands in the brand kit's `house-rules.md`.
6. **Export** again (make-video step 7) and give the new MP4 path.
