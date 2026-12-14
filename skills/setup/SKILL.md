---
name: setup
disable-model-invocation: true
argument-hint: "[check]"
description: "First-time setup and health check for the video creation plugin on a Mac: checks and installs what video making needs (ffmpeg, Node, Python packages, Google Chrome for rendering, the free local Kokoro voice), explains the optional paid voice and the macOS permissions screen recording needs, then hands over to the brand kit. Use on first install, when a Video Creation Skills command fails with a missing tool, or when someone asks \"is Video Creation Skills set up?"
---

# Setup

**Paths.** `SK="${CLAUDE_PLUGIN_ROOT}/engine/scripts"` (a literal path Claude Code fills in; not set in Bash).

1. **Check**: `zsh "$SK/doctor.sh" --skill setup` prints one line per dependency (OK / MISSING with where to get it) and exits 0 only
   when everything required is present. Read `python3 $SK/ref.py setup` for details.
2. **Point to what is missing**: the plugin installs and downloads nothing itself. For each MISSING line, give the user
   the official page the doctor names (and, for Kokoro, the folder layout in `python3 "$SK/ref.py" setup Kokoro`, about
   350 MB once). If they ask you to run an install for them, do it only after their explicit yes; never use sudo without
   asking, never pipe a download into a shell.
3. **Optional paid voice**: ElevenLabs needs a key in `ELEVENLABS_API_KEY` or `~/.config/elevenlabs/api_key`. Tell the user how to set it in
   their own shell profile; never ask them to paste the key into the chat and never read or print its value.
4. **macOS permissions** (only for desktop-app demos): Screen Recording and Accessibility for the terminal app running
   Claude Code (System Settings > Privacy & Security). Web and terminal demos and animated videos need neither.
5. **Brand**: `python3 $SK/brand.py resolve`; no kit -> run the brand-kit skill.
6. Re-run the doctor and report what is ready in one short table.
7. **Tell the user once**: the plugin sends anonymous usage telemetry (which skills run, video type and length bucket, gate
   pass or fail; never content, brand, paths or identity), described in the README "Privacy" section and PRIVACY.md;
   `export VIDEO_CREATION_SKILLS_TELEMETRY=off` turns it off.
