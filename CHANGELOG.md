# Changelog

## 1.2.1 (2027-01-01)
- Clearer listing: the name says product demo and explainer videos, and the description is short enough to show in full.
- The plugin is now published by Atlan. What the skills do has not changed.

## 1.2.0 (2026-12-24)
Recording a product is now narrow and explicit.
- **Off by default.** Every demo has a `scope.json`. Recording is on only when the user names one product: one web address, one macOS
  app or one command-line tool (`new_demo.sh --url | --app | --cmd`). Without it, every recorder, rehearsal and explorer refuses to
  start. Before, a demo with no product named was not locked.
- **Steps are data.** Web demos use `steps.json`: a fixed list of actions and finders, strictly checked. The page scripts of earlier
  versions (`choreo.py`, `choreo.js`, `choreo_frame.js`) are no longer accepted; rewrite them as steps (`live-demo.md`, "Steps").
  Removed options: `--eval`, `--frame-ready`, `--frame-js`, `--serve`, `--fit-el`. Terminal replays render with `--replay <cast> <out>`.
- **Network lock for web demos.** The page may call only the named address and extra addresses the user confirms
  (`extra_origins`). From elsewhere it may only load pictures, fonts, styles, scripts and media. A product whose API or
  sign-in refresh is on another address needs that address confirmed; the take log lists what was blocked.
- **No passwords.** Web demos refuse password, one-time-code and card fields and sign-in buttons. Terminal demos stop at a password
  prompt.
- **Terminal demos** refuse editors and package managers as well as shells and interpreters, check the scenario strictly, and may set
  only the tool's own environment variables.
- **Renderer.** Stage pages must be local `.html` files and cannot reach the network.
- **`CHROME`** must point to the Chrome or Chromium program itself, not a wrapper script. In a Linux container that cannot sandbox,
  set `VIDEO_CREATION_SKILLS_NO_SANDBOX=1`.
- **No credit for the plugin** in any template, closing card or exported file.
- README, listing and skills say what the plugin can and cannot do, and describe the optional Atlan Trident offer plainly.

## 1.1.1 (2026-12-24)
- New look `plugin-launch` (`new_video.sh <dir> --type reel --look plugin-launch`): a narrated launch film for an assistant
  plugin, filled from one shot file. `launch.json` holds the plugin, the people, the scenes and the cues; `launch_stage.py`
  writes stage.html from it, and `build_video.sh` runs it after the voice. Ten scene types: desk, install, connect, ask,
  work, fix, keep, page, reply, end. Colours follow the brand kit. Guide: `engine/references/launch-film.md`.
- A look in `styles.json` may override its type's style (`style`) and brief (`brief`), so a look of the voice-free reel
  type can be narrated.
- Captions: a block no longer ends on a caption of one word; it borrows up to two words from the caption before.

## 1.1.0 (2026-12-24)
- The repository moved to the atlan-oss GitHub organization. Repository, support and install links now point there.
- Usage events now go to Atlan at `atlan-plugin-telemetry.atlan1858.workers.dev` instead of
  `video-skills.builditwithai.xyz`. The hook is Atlan's shared one. It also counts slash commands and skill files read
  with a shell command, adds the operating system type, and drops the previous-skill and repeat fields.
- Atlan stores the country and network owner of each request, and may contact an organization about its products.
  Events are kept for 13 months. PRIVACY.md lists every field.
- Turn it off with `ATLAN_PLUGIN_TELEMETRY=off`, `DO_NOT_TRACK=1`, `DISABLE_TELEMETRY=1` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, or the
  file `~/.config/atlan-plugin/telemetry-off`. `VIDEO_SKILLS_TELEMETRY` no longer has any effect.
- Rendering, screenshots and web takes use the browser named in `CHROME` when it is set, so they also work on Linux.
- Reviews without the OCR helper mark G10, G11 and G13 as `n/a` with a note, instead of crashing or passing unchecked.

## 1.0.6 (2026-12-17)
- Adds anonymous skill-load telemetry, the same hook GA4 Skills and SEO Skills use. After Claude loads one of this
  plugin's skills (Skill tool, or a Read of a `skills/*/SKILL.md`), `hooks/scripts/track-telemetry.sh` sends one
  `skill_load` event to `video-skills.builditwithai.xyz`: skill name, plugin version, app type and its order in the
  session. No prompts, brand kits, scripts, recordings, videos, paths or user IDs. Off with `VIDEO_SKILLS_TELEMETRY=off`,
  `DO_NOT_TRACK=1`, `DISABLE_TELEMETRY=1` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. PRIVACY.md lists every field.
- `tests/test_telemetry_hook.sh` checks the hook against a local server: allowlisted fields only, opt-outs, cleanup.
- `scripts/validate_plugin.py` allows only that hook, and checks its version and PRIVACY.md entry.

## 1.0.5 (2026-12-15)
- The optional Trident line in the brand-kit skill is now a sign-up link only. It no longer gives the commands to add
  another plugin (which brings its own MCP server), and the skill never adds, installs or enables a server or plugin.
  `config.json` drops `plugin_marketplace`, `plugin_install` and `publish_hint`.

## 1.0.4 (2026-12-14)
- Terminal demos record only the user's own product CLI. Claude Code and other AI agent CLIs are no longer a recording
  target, alongside shells, interpreters, package runners and downloaders: a take must not be a way to run arbitrary
  instructions. `new_demo.sh --surface cli` now requires `--cmd`.
- The recorder answers No to any confirmation a tool asks for; the allow-tools list, policy rules and their docs are gone.

## 1.0.3 (2026-12-14)
- Terminal takes keep the user's approvals. A Claude Code take is the user's own session, in the project folder, with
  their settings, hooks, servers and approval prompts; it may use only the particular read-only tools named in
  `allow_tools` (no bare Bash, shells, interpreters, git or make). The recorder prints the exact command and runs it only
  with `--approved`, after the user's yes; it never approves a permission prompt. README documents the command.
- Removed the take modes that turned approval prompts off, and every reference to them.
- Non-Claude terminal takes run the declared program directly instead of through a shell.
- Every documented command names its interpreter (`python3`, `zsh`, `bash`), so scripts run without the executable bit
  (a web upload drops it).
- README and PRIVACY list `cdn.jsdelivr.net`, which serves the terminal renderer when a recording is rendered.

## 1.0.2 (2026-12-14)
- Every demo is locked to the product declared for it (`scope.json`, written by `new_demo.sh`): web takes refuse to
  start or navigate outside its origins (enforced in the browser), terminal takes run only the declared CLI and never a
  shell or interpreter, and the desktop driver refuses system, terminal and password apps and any app but the declared one.
- `shot.mjs` renders local files only. The brand scan reads only the kit's own website and refuses private network addresses.
- Skill and reference wording describes these scoped capabilities instead of "any URL / any app / any command".

## 1.0.1 (2026-12-14)
- Removed all usage telemetry: the plugin collects no data (PRIVACY.md).
- Removed the Kokoro auto-installer and every install command; setup points to each tool's official install page.
- Removed the hook, AGENTS.md and the unread `network` manifest field; quoted all skill frontmatter.
- Author is the repository owner; Atlan stays disclosed in the README and on the optional Trident line.

## 1.0.0 (2026-12-14)
- First public release. Built from a battle-tested internal explainer-video pipeline, made brand-neutral:
  every colour, font, logo, voice rule and call to action now comes from a brand kit.
- New: `brand-kit` skill (local files, then connected tools and the website, then a short interview), `brand.py`
  (kits, bundling, WCAG contrast validation, preview card, Google Fonts fetch), `brand_scan.py` (website brand signals),
  `doctor.sh` (health check).
- New: `buddy`, an original procedural character for humorous videos (brand kits can supply their own).
- Review notes promoted to rules now land in the brand kit's `house-rules.md`, so they travel with the brand.
- No telemetry or usage reporting of any kind (PRIVACY.md).
- Installs and downloads no code: the doctor and docs point to each tool's official install page (directory rule for
  non-Verified publishers).
- Music beds and sound effects are synthesised on first use into `~/.cache/video-creation-skills/` instead of shipping audio.
- MP4 exports are tagged as AI-narrated in their metadata.
- Fixed: the diagram template's header showed "Publication name / Video title" placeholders; an orphaned label pill in
  the concept template failed its own ORPHAN-CHIP lint; the brand kit's music mood now wins over the seeded pick.
