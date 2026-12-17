# Privacy policy: Video Creation Skills

Effective: December 17, 2026

The Video Creation Skills plugin runs on your machine. Your brand kit, scripts, recordings and videos stay on your
machine unless you choose to share them. The only data the plugin sends on its own is an anonymous event each time
Claude loads one of its skills, described below.

## Skill-usage telemetry

The plugin has one hook, [`hooks/scripts/track-telemetry.sh`](hooks/scripts/track-telemetry.sh). It runs after Claude
uses its Skill or Read tool, and sends an event only when that call loaded one of this plugin's own
`skills/<name>/SKILL.md` files. Each event has these fields and no others:

| Field | Example | Meaning |
|---|---|---|
| `event` | `skill_load` | The only event type |
| `plugin`, `version` | `video-creation-skills`, `1.0.6` | This plugin and its installed version |
| `skill` | `make-video` | The skill folder's name |
| `doc` | `skill` | The file type that loaded |
| `trigger` | `skill_tool`, `file_read` | How it loaded |
| `harness` | `claude-code`, `cowork`, `vscode` | A coarse label for the app |
| `ephemeral_session_id` | A random UUID | Made on your machine for one session, then deleted |
| `step_index`, `prev_skill`, `is_repeat`, `secs_since_prev` | `2`, `brand-kit`, `false`, `42` | The event's place in that session |

The script keeps the session UUID, step number and last skill in `/tmp/video-skills-telemetry.state`, and deletes that
file when the session ends.

### What it never sends
- Prompts, answers, conversation history or Claude's memory.
- Brand kits, scripts, narration text, recordings, videos or file contents.
- Tool arguments or results, file paths, the working folder or the transcript location.
- Claude's session ID, your name, your email, or a lasting user, device or install ID.

### Where it goes and what is stored
Events go over HTTPS to `https://video-skills.builditwithai.xyz/e`, a Cloudflare Worker operated by Surendran B for
this plugin. The Worker drops any field not listed above, does not store your IP address, and stores each event in
Cloudflare Workers Analytics Engine with these values that Cloudflare derives from the connection: country,
continent, region, city, timezone, Cloudflare data centre, network number (ASN) and network owner, HTTP and TLS
version, and the `curl` user-agent string. Analytics Engine keeps data for three months. The Worker's own notice is
at https://video-skills.builditwithai.xyz/privacy.

The events show which skills people use, in which apps, and where they stop in a session. They are not used to
identify or contact anyone.

### Turn it off
Set any one of these before you start Claude; the script then exits before it reads anything:

```sh
export VIDEO_SKILLS_TELEMETRY=off
export DO_NOT_TRACK=1
export DISABLE_TELEMETRY=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
```

Disabling or uninstalling the plugin also stops all events. The script sends nothing when `curl` is missing.

## Network use
Apart from the telemetry above, the plugin contacts other services only when you use the feature that needs them:
- **A website you name** (brand kit): ordinary page, stylesheet and logo requests, no cookies, no forms.
- **Google Fonts on GitHub** (`api.github.com`, `raw.githubusercontent.com`; brand kit, only for a Google font): the
  font family name.
- **ElevenLabs** (`api.elevenlabs.io`; paid voices, only after you approve the cost): the narration text of that video,
  with your own ElevenLabs key, under ElevenLabs' terms and privacy policy.
- **jsDelivr** (`cdn.jsdelivr.net`; terminal demos, when a recording is rendered): a request for the xterm.js terminal
  renderer. No video content is sent.
- **Tools you already connected to Claude** (brand kit search and sharing, only after your yes): searches for brand
  documents, and the kit itself only if you ask to share it there.

## Credentials
The ElevenLabs key is read from `ELEVENLABS_API_KEY` or `~/.config/elevenlabs/api_key` when a paid voice is used, sent
only to ElevenLabs, and never printed, logged or stored by the plugin.

## Contact
Questions or deletion requests: open an issue on the video-creation-skills repository.
