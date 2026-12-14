# Contributing

Video Creation Skills is a Claude Code plugin: skills in `skills/<name>/SKILL.md`, a shared engine in `engine/` (scripts, assets,
references), and the telemetry Worker in `telemetry/worker/`. No hooks and no MCP servers.

## Checklist (CI runs all of it)
```
python3 scripts/validate_plugin.py        # manifests, skills, sizes, leftovers, script syntax, endpoint parity
bash tests/test_telemetry.sh              # telemetry: allowlists, no leaks, opt-outs, cleanup
python3 engine/scripts/test_intake.py     # intake routing
node --test telemetry/worker/test/worker.test.mjs   # Worker allowlist (copy PRIVACY.md to telemetry/worker/src/ first)
claude plugin validate .                  # if you have Claude Code
```
- Skill folder name == frontmatter `name`; `description` <= 1,000 characters, third person, says when to use it and
  which sibling skill to use instead; SKILL.md under 15 KB with its hard rules in the first screen.
- No file over 256 KB outside fonts; no audio, video or model binaries in the repo (music beds and voices are made or
  downloaded on the user's machine).
- No brand, company, person or customer names in the engine: every brand decision comes from the user's brand kit.
- A new network call needs a row in the README "Network and data" table. A new telemetry field needs the sender, the
  Worker allowlist, PRIVACY.md and the tests changed together (telemetry/README.md).
- Bump `version` in `.claude-plugin/plugin.json`, `PLUGIN_VERSION` in `engine/scripts/telemetry.py` and CHANGELOG.md for every
  release, then tag it (`claude plugin tag --push`). Users on the old version never see unbumped changes.
- Review notes that should hold for every brand belong in `engine/references/house-style.md`; notes for one brand go
  into that brand kit's `house-rules.md` (`ledger.py promote`), never into the plugin.
