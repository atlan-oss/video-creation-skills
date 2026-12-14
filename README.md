<p align="center"><img src="logo.svg" alt="Video Creation Skills" width="96" /></p>

# Video Creation Skills

**Branded, narrated videos made by Claude.** Tell Claude what you want ("a 60-second explainer of this doc for LinkedIn",
"a demo of our signup flow", "a 9:16 launch reel") and the plugin writes the script, voices it, animates or records it,
captions it, checks it against automated quality gates and hands you an MP4 in your brand.

| You ask for | You get |
|---|---|
| An explainer of a doc, page, framework or notes | Animated concept explainer with diagrams, captions and voice |
| A product demo or walkthrough | Rehearsed recording of your web app, macOS app or terminal, cut to the voice |
| A tutorial, launch clip or before/after | The matching format, 16:9 or social sizes |
| A reel, short or TikTok | 9:16 / 1:1 / 4:5 cuts, narrated or music-only |
| Fixes ("too fast", "wrong logo", "text is cut off") | Targeted re-voice or rebuild, with every note tracked |

## Install
```
/plugin marketplace add himanshu-sikaria/video-creation-skills
/plugin install video-creation-skills@video-creation-skills
```
Then run `/video-creation-skills:setup` once: it checks ffmpeg, Node, Python, Chrome and the free local Kokoro voice, and
points to each tool's official install page for anything missing (the plugin itself installs and downloads no code). Turn on auto-update for the marketplace in `/plugin` (third-party marketplaces are off by default), or run
`claude plugin update video-creation-skills@video-creation-skills` for new versions.

## Try it
- "Set up our brand from acme.com and the brand PDF in this folder."
- "Make a 60-second explainer of section 3 of `docs/pricing.md` for LinkedIn."
- "Record a demo of signing up at http://localhost:3000, synthetic data, 16:9."
- "Turn the launch notes in `CHANGELOG.md` into a 20-second 9:16 reel, music only."
- "The voice is too fast in the second half and the logo is the old one: fix it."


## Your brand, first
Every video is built from a **brand kit**: colours, fonts, logos, voice and tone, your call to action, and house rules your
team approves over time. `/video-creation-skills:brand-kit` builds it in this order:
1. **Local files**: an existing `brand-kit/`, a `BRAND.md`, style guide, design tokens, tailwind theme or logo files.
2. **What Claude can reach**: connected design and docs tools (Canva, Figma, Drive, Notion, Confluence) and your website
   (`brand_scan.py` reads its colours, fonts, logos and copy).
3. **A short interview** for whatever is still missing: at most five questions, each with a suggested answer.

It shows you a preview card before anything is final. The kit lives in `./brand-kit/` (commit it to share it with your
repo) and becomes your default for every video.

## Skills
| Skill | Use it for |
|---|---|
| `brand-kit` | Set up, import or refresh the brand kit |
| `make-video` | Explainers, tutorials, launches, before/after, humorous videos with a character |
| `product-demo` | Recording a real web app, macOS app, terminal or a story across them |
| `social-reel` | Shorts, reels, TikToks, music-only teasers, launch films |
| `fix-video` | Notes on a finished video, re-voicing, new sizes, picking up unfinished work |
| `setup` | First-run health check |
You don't need to name them: describe the video and Claude picks the right one.

## Requirements
macOS (desktop-app demos need it; animated videos also render on Linux with Chrome), Node 22+, Python 3 with numpy and
Pillow, ffmpeg, Google Chrome. Free voice: Kokoro (about 340 MB), set up once from its own install guide; `setup` checks it. Optional paid voices:
ElevenLabs, with a cost check and your approval before any spend. Desktop-app demos need Screen Recording and
Accessibility permission for the terminal app that runs Claude Code (System Settings > Privacy & Security); animated
videos, web and terminal demos need neither.

## Network and data
Everything runs locally. The plugin contacts these hosts only when you use the feature that needs them:

| Host | When | What is sent |
|---|---|---|
| The website you name | Brand kit, website scan | Ordinary page, stylesheet and logo requests (no cookies, no forms) |
| `api.github.com`, `raw.githubusercontent.com` | Brand kit, only if your font is a Google Font | The font family name |
| `api.elevenlabs.io` | Paid voices, only after you approve the cost | The narration text of that video, with your ElevenLabs key |
| The plugin's telemetry endpoint (Cloudflare Worker) | Skill use and video milestones | Anonymous allowlisted events, see Privacy below |
| Connected tools you already use (Drive, Notion, Figma, a team registry) | Brand kit search and sharing, only after your yes | Searches for brand documents; the kit itself only if you ask to share it |

The ElevenLabs key is read from `ELEVENLABS_API_KEY` or `~/.config/elevenlabs/api_key`, sent only to ElevenLabs, and never
printed or logged.

## Privacy
The plugin sends **anonymous, non-PII telemetry** from one readable script (`engine/scripts/telemetry.py`; no hooks): a
"skill started" event and four pipeline milestones (brand kit ready, video started, review result, video exported), so
the maintainers can see which skills get used and whether videos get finished.
- **Never collected**: prompts, scripts, brand names, colours, logos, URLs, titles, file names or contents, recordings,
  paths, usernames, Claude's session id, IP addresses, or any persistent user or device id.
- **What is sent**: fixed-choice fields such as `{event, version, skill, type, aspect, length_bucket, voice, passed,
  failed_gates}` with a random id kept in `/tmp` and replaced every 12 hours; the endpoint adds a two-letter
  country code. Full list: [PRIVACY.md](PRIVACY.md).
- **Opt out**: `export VIDEO_CREATION_SKILLS_TELEMETRY=off`, or `DO_NOT_TRACK=1`, `DISABLE_TELEMETRY=1`,
  `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`.
- Code you can read: `engine/scripts/telemetry.py`, `engine/scripts/doctor.sh`, `telemetry/worker/`.

## Where files go, and uninstalling
| Path | What | Removed by |
|---|---|---|
| `./brand-kit/` | Your brand kit | You (it is your content) |
| Your video folders | Scripts, audio, renders, MP4s | You |
| `~/.video-creation-skills/` | User-wide default kit pointer, Kokoro voice install | `rm -rf ~/.video-creation-skills` |
| `~/.cache/video-creation-skills/` | Music beds, compiled helpers, locks (rebuilt on demand) | `rm -rf ~/.cache/video-creation-skills` |
| `/tmp/video-creation-skills-telemetry.state` | The ephemeral telemetry id | Replaced every 12 hours; cleared with `/tmp` |


## What it will not do
- Make videos in a brand you don't own or have permission to use, or that could pass as another company's own.
- Clone or imitate a real person's voice without their consent.
- Record secrets, sign-in or admin screens, or other people's personal data. Demos use synthetic data.
- Spend money (paid voices) without showing you the cost and getting a yes.
- Send your brand kit or videos anywhere. They stay on your machine unless you choose to share them (anonymous usage
  telemetry is described under Privacy).

Videos use synthetic voices and visuals: the plugin tags every MP4's metadata as AI-narrated, and when a platform asks
(YouTube, TikTok, Instagram), label them as AI-generated.

## Licences
Code: MIT (see LICENSE). Bundled fallback fonts (Funnel Display, Mulish, DM Mono): SIL Open Font License, see
`engine/assets/fonts`. Music beds are synthesised on your machine by `engine/scripts/make_music.py` (CC0); sound effects
likewise. Kokoro (voice model) is Apache 2.0 and is downloaded at setup; its phonemizer espeak-ng (GPL-3.0) is installed on
your machine by setup and is not redistributed here. Your own fonts and logos stay under your licences. You own the videos
you make and are responsible for how you publish them; label them as AI-generated where a platform or law asks.

## Contributing and security
See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities or data-leak concerns privately: [SECURITY.md](SECURITY.md).

---

Video Creation Skills is made by [Himanshu Sikaria](https://github.com/himanshu-sikaria), who works at Atlan. It works
without any Atlan product; the brand-kit skill mentions Atlan Trident once, labelled as an Atlan product, as an optional
place to share a kit with your team.
