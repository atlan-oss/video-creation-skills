# Contributing

Video Creation Skills is a Claude Code plugin: skills in `skills/<name>/SKILL.md`, a shared engine in `engine/` (scripts, assets,
references). One hook (`hooks/`) sends anonymous skill-load events (see PRIVACY.md). No MCP servers.

## Checklist (CI runs all of it)
```
python3 scripts/validate_plugin.py        # manifests, skills, sizes, leftovers, script syntax, no installs
bash tests/test_telemetry_hook.sh         # telemetry hook: allowlisted fields only, opt-outs, cleanup
python3 engine/scripts/test_intake.py     # intake routing
bash tests/test_recording_lock.sh         # demos: off by default, one product, data-only steps, network lock (needs Chrome, Node)
bash tests/test_no_credit.sh              # no credit for the plugin in any template or export
claude plugin validate .                  # if you have Claude Code
```
- Skill folder name == frontmatter `name`; `description` <= 1,000 characters, third person, says when to use it and
  which sibling skill to use instead; SKILL.md under 15 KB with its hard rules in the first screen.
- No file over 256 KB outside fonts; no audio, video or model binaries in the repo (music beds and voices are made or
  downloaded on the user's machine).
- No brand, company, person or customer names in the engine: every brand decision comes from the user's brand kit.
- Demos stay narrow: step files are data for a fixed runner. No option, file or variable may carry script to run in a page, and
  every recorder reads `scope.json` first. The validator and `tests/test_recording_lock.sh` check this.
- A new network call needs a row in the README "Network and data" table and in PRIVACY.md. The only usage reporting
  is the skill-load hook, a shared Atlan file: do not edit it here. A new event or field needs PRIVACY.md updated first.
- Bump `version` in `.claude-plugin/plugin.json` and CHANGELOG.md for every
  release, then tag it (`claude plugin tag --push`). Users on the old version never see unbumped changes.
- Review notes that should hold for every brand belong in `engine/references/house-style.md`; notes for one brand go
  into that brand kit's `house-rules.md` (`ledger.py promote`), never into the plugin.
