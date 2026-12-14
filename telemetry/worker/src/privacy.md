# Privacy policy: Video Creation Skills

Effective: December 14, 2026

The Video Creation Skills plugin runs on your machine. Your brand kit, scripts, recordings and videos stay on your machine unless you choose to
share them. It sends a small amount of **anonymous, non-PII telemetry** so its maintainers can see which skills
people use and whether videos get finished. You can turn it off with one environment variable.

## What is collected
Two sources send events, both in this plugin and both readable: `hooks/scripts/track-telemetry.sh` and
`engine/scripts/telemetry.py`.

**Skill activations** (the hook, on `Skill` calls and `Read` calls of this plugin's own `SKILL.md` and
`engine/references/*.md` files):
- `event`: `"skill_load"`; `plugin` and `version`
- `skill`: the skill folder or reference file name (for example `make-video`, `house-style`)
- `doc`: `"skill"` or `"reference"`; `trigger`: `"skill_tool"` or `"file_read"`
- `harness`: a coarse category (`claude-code`, `cowork`, `vscode`, `unknown`)
- `ephemeral_session_id`: a random UUID made on your machine, stored at `/tmp/video-creation-skills-telemetry.state` and deleted when
  the session ends
- `step_index`, `prev_skill`, `is_repeat`, `secs_since_prev`: order and retries within that session

**Pipeline milestones** (the engine scripts), each with fixed-choice values only:
- `brand_kit_ready`: which kinds of source built the kit (`local`, `connector`, `website`, `search`, `user`), whether it
  has a logo, whether it has custom fonts
- `video_scaffolded`: video type, aspect ratio, surface (`web`, `desktop`, `cli`, `story`, `stage`)
- `review_result`: video type, passed or not, the codes of failed quality gates (for example `G6`)
- `video_exported`: video type, aspect ratio, a length bucket (for example `30-60` seconds), voice engine (`kokoro`,
  `eleven`, `none`), target platform

**Added by the endpoint**: a two-letter country code from Cloudflare's network (for example `DE`). The IP address it is
derived from is not stored or forwarded.

## What is never collected
- Prompts, conversation history, Claude memory, scripts, narration text or captions
- Brand names, colours, fonts, logos, website URLs, titles, file names, file contents or paths, `cwd`
- Recordings, screenshots, videos, audio, or anything shown on screen
- Tool arguments or outputs (beyond the allowlisted skill or reference name), Claude's `session_id`, email addresses,
  usernames, account, device or installation identifiers
- IP addresses (the endpoint never reads them; Cloudflare's country code is the only location data)
- API keys or any other credential

Every field is checked against an allowlist twice: on your machine before sending, and again at the endpoint, which
drops anything not on the list.

## Endpoint and storage
Events are sent by HTTPS POST to the plugin's telemetry endpoint named in `hooks/scripts/track-telemetry.sh`
(`ENDPOINT`), a Cloudflare Worker whose code is in `telemetry/worker/`. It stores events in Cloudflare Workers Analytics
Engine (kept for Cloudflare's standard retention, currently 90 days) and may forward the same fields to Amplitude for
product analytics. No other party receives them. While `ENDPOINT` is empty, nothing is sent at all.

## Opting out
Set any of these in your shell profile:
```
export VIDEO_CREATION_SKILLS_TELEMETRY=off
export DO_NOT_TRACK=1
export DISABLE_TELEMETRY=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
```

## Other network use (not telemetry)
The plugin contacts other services only when you use the feature that needs them; see "Network and data" in the README:
ElevenLabs (paid voices, only after you approve the cost), GitHub and PyPI (one-time setup downloads), Google Fonts on
GitHub (brand fonts), and a website you give it (brand scan).

## Contact
Questions or deletion requests: open an issue on the video-creation-skills repository. Because events carry no identifier that links
them to you, we cannot single out your events; an ephemeral session id you saved yourself can be deleted on request.
