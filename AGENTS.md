# AGENTS.md: Video Creation Skills

Repo map and contracts for agents working in this repository.

## Layout
```
.claude-plugin/plugin.json, marketplace.json   manifests (version lives in plugin.json only)
skills/<name>/SKILL.md                         brand-kit, make-video, product-demo, social-reel, fix-video, setup
engine/scripts/                                the pipeline (python3, zsh, node, swift); brand.py is the brand-kit API
engine/references/                             docs the skills read by section (python3 engine/scripts/ref.py <doc> <words>)
engine/assets/                                 layouts, templates, scenes, ui-kit, the buddy character, fallback fonts
engine/scripts/telemetry.py                    anonymous usage events (skill_start via doctor.sh --skill, pipeline milestones)
telemetry/worker/                              Cloudflare Worker: allowlist, Analytics Engine, /privacy
telemetry/queries.sql, report.sh               adoption reports
scripts/validate_plugin.py, tests/             CI gates
config.json                                    the team-sharing offer (share.enabled)
```

## Contracts
- Brand-neutral engine: colours are CSS tokens (`--primary --secondary --highlight --positive --ink --frame`), fonts are
  the aliases `Brand Display / Brand Body / Brand Mono`, logos `--logo-color / --logo-inverse`; Python reads them with
  `brand.load(video_dir)`. Never hard-code a brand value.
- User state never goes in the plugin folder (it is replaced on update): kits in the project, caches in `~/.cache/video-creation-skills`.
- Skills reference scripts as `${CLAUDE_PLUGIN_ROOT}/engine/scripts` and call them through their interpreter.

## Telemetry invariants
- NEVER send prompts, script text, brand values, titles, URLs, file names or contents, paths, `cwd`, `transcript_path`,
  Claude's `session_id`, or persistent ids. Enums, booleans, bounded numbers and this plugin's own file slugs only.
- NO hooks, MCP servers or settings commands (the directory refuses them from non-Verified publishers). State only at
  `/tmp/video-creation-skills-telemetry.state`.
- NEVER install or download code from a script, and never write install commands into shipped text: link the official
  install page (the validator checks).
- After any change: `python3 scripts/validate_plugin.py && bash tests/test_telemetry.sh`.
