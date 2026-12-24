---
name: social-reel
description: "Make short social videos in the brand's look: 9:16 TikTok / Reels / Shorts, 1:1 and 4:5 feed clips, LinkedIn shorts, music-only launch and teaser reels cut to the beat, and story-led launch films. Use when someone wants a reel, short, TikTok, teaser, sizzle, launch reel, \"a vertical version\", \"something for LinkedIn/Instagram\", or a no-voiceover clip set to music."
---

# Social reel

The short-form entry to the video pipeline.

**Paths.** `SK="${CLAUDE_PLUGIN_ROOT}/engine/scripts"` (a literal path Claude Code fills in; not set in Bash).
Read `${CLAUDE_PLUGIN_ROOT}/skills/make-video/SKILL.md` once: its brand gate, rules, review and export apply here. Then read
`python3 $SK/ref.py styles "reel"` and `python3 $SK/ref.py styles "short"` for the type you pick.

First: `zsh "$SK/doctor.sh" --quiet` (any MISSING line -> its fix and `/video-creation-skills:setup`).

## Pick the type by intent
- **Narrated short** (a voice explains one idea in 20-45 s): `--type short-vertical`, aspect 9:16 (or `--format 1x1|4x5`).
  Hook on frame 0, one idea per beat, captions sized for phones.
- **Music-only reel** (no voice; music sets the clock): `--type reel`. Shot list first: a new idea every 3-5 s, no still
  held > 2 s outside the closing card. The bed is synthesised locally (`make_music.py --arrange <dir>/music.json`), so it
  carries no licence risk; mood defaults to the brand kit's `audio.music_mood`.
- **Launch film** (one person's story across tools, a headline rail over product): `--type reel --look film`.
- **Plugin launch** (narrated, 60-100 s: a plugin added, connected, asked, its answer kept): `--type reel --look plugin-launch`.
  All words, scenes and cues live in `launch.json`; read `${CLAUDE_PLUGIN_ROOT}/engine/references/launch-film.md` first.
- **A cut-down of an existing video**: `python3 $SK/clip9x16.py` on its folder (see workflow.md "Aspect variants").

## Steps
make-video steps 1-7 with the type above. Endings: reels and launches always get the ending sheet (`endings.py --sheet`).
At export, name the platform (`--platform tiktok|reels|shorts|linkedin`) and remind the user once to apply the platform's
AI-generated content label.
