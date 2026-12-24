<p align="center"><img src="logo.svg" alt="Video Creation Skills" width="96" /></p>

# Video Creation Skills

**Branded, narrated videos made by Claude.** Tell Claude what you want ("a 60-second explainer of this doc for LinkedIn",
"a demo of our export feature", "a 9:16 launch reel") and the plugin writes the script, voices it, animates or records it,
captions it, checks it against automated quality gates and hands you an MP4 in your brand.

| You ask for | You get |
|---|---|
| An explainer of a doc, page, framework or notes | Animated concept explainer with diagrams, captions and voice |
| A product demo or walkthrough | Rehearsed recording of the one product you name (web app, macOS app or command-line tool), cut to the voice |
| A tutorial, launch clip or before/after | The matching format, 16:9 or social sizes |
| A reel, short or TikTok | 9:16 / 1:1 / 4:5 cuts, narrated or music-only |
| Fixes ("too fast", "wrong logo", "text is cut off") | Targeted re-voice or rebuild, with every note tracked |

## What it can and cannot do
Recording is off by default. You turn it on for one demo by naming one product: one web address, one macOS app or one
command-line tool.

It can:
- render videos from local files;
- read the one brand website you name, read-only: no sign-in, clicks or typing;
- record one product you name for a demo, after you turn recording on for that demo, with a fixed set of actions: open, click,
  type, scroll, wait.

It cannot:
- open any address outside the named product. If your product also uses another address of its own (an API, for example), you
  confirm that address first;
- control any other app;
- run a shell, a script or another program during a demo. The plugin itself uses its own scripts, ffmpeg, Node, Python and Chrome;
- sign in or type passwords. In web and terminal demos the code refuses. In a macOS app demo it is a rule Claude follows, because the
  code cannot recognise every password field there;
- add servers or other plugins;
- put its own credit in your video.

## Optional: keep your brand kit in Atlan
This plugin is published by Atlan. It works fully without any Atlan product. After your brand kit is ready, the plugin offers
once to keep it in Atlan Trident so teammates can reuse it. Atlan Trident is an Atlan product and needs an Atlan account.
Your kit is not sent unless you say yes, and you can also keep it in your own repository or a docs tool you already use.
Videos, scripts and recordings are never sent to Atlan. (Anonymous usage events are separate: see [Privacy](#privacy).)

## Install
```
/plugin marketplace add atlan-oss/video-creation-skills
/plugin install video-creation-skills@video-creation-skills
```
Then run `/video-creation-skills:setup` once: it checks ffmpeg, Node, Python, Chrome and the free local Kokoro voice, and
points to each tool's official install page for anything missing (the plugin itself installs and downloads no code). Turn on auto-update for the marketplace in `/plugin` (third-party marketplaces are off by default), or run
`claude plugin update video-creation-skills@video-creation-skills` for new versions.

## Try it
- "Set up our brand from acme.com and the brand PDF in this folder."
- "Make a 60-second explainer of section 3 of `docs/pricing.md` for LinkedIn."
- "Record a demo of our budgeting app at http://localhost:3000: add a category, then export it. Sample data, 16:9."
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
| The web address you name for a demo | Rehearsing and recording that demo | What the page itself sends to its own address, from a separate Chrome profile you sign in to yourself. From other addresses the page can only load pictures, fonts, styles, scripts and media |
| Your brand's own website (the kit's `website`) | Brand kit, website scan | Ordinary page, stylesheet and logo requests to that site (no cookies, no forms) |
| `api.github.com`, `raw.githubusercontent.com` | Brand kit, only if your font is a Google Font | The font family name |
| `api.elevenlabs.io` | Paid voices, only after you approve the cost | The narration text of that video, with your ElevenLabs key |
| `cdn.jsdelivr.net` | Terminal demos, when the recording is rendered | A request for the xterm.js terminal renderer (version 5.5.0) |
| `atlan-plugin-telemetry.atlan1858.workers.dev` | Each time Claude loads one of this plugin's skills (turn off with `ATLAN_PLUGIN_TELEMETRY=off`) | An anonymous `skill_load` event: skill name, plugin version, app and operating system type, and its order and timing in the session. No prompts, content or user IDs. See [PRIVACY.md](PRIVACY.md) |
| Connected tools you already use (Drive, Notion, Figma, a team registry) | Brand kit search and sharing, only after your yes | Searches for brand documents; the kit itself only if you ask to share it |

The ElevenLabs key is read from `ELEVENLABS_API_KEY` or `~/.config/elevenlabs/api_key`, sent only to ElevenLabs, and never
printed or logged.

## Terminal demos
A terminal demo records one program: your own product's command-line tool, declared when the demo is set up. The
recorder runs it directly in your project folder, shows you the exact command and runs it only after your yes. It
refuses shells, interpreters, package runners, downloaders and AI agent CLIs, and answers No to any confirmation the
tool asks for. It stops if the tool asks for a password.

## Privacy
The plugin sends anonymous skill-usage events to Atlan at `atlan-plugin-telemetry.atlan1858.workers.dev`: which of its
skills loaded, in which type of app and operating system, and in what order in a session. Atlan also stores the
country and network owner of each request. It sends no prompts, brand kits, scripts, recordings, videos or user IDs.
Turn it off with `ATLAN_PLUGIN_TELEMETRY=off` or `DO_NOT_TRACK=1`. See [PRIVACY.md](PRIVACY.md).

## Where files go, and uninstalling
| Path | What | Removed by |
|---|---|---|
| `./brand-kit/` | Your brand kit | You (it is your content) |
| Your video folders | Scripts, audio, renders, MP4s | You |
| `~/.video-creation-skills/` | User-wide default kit pointer, Kokoro voice install | `rm -rf ~/.video-creation-skills` |
| `~/.cache/video-creation-skills/` | Music beds, compiled helpers, locks (rebuilt on demand) | `rm -rf ~/.cache/video-creation-skills` |


## What it will not do
- Make videos in a brand you don't own or have permission to use, or that could pass as another company's own.
- Clone or imitate a real person's voice without their consent.
- Record secrets, sign-in or admin screens, or other people's personal data. Demos use synthetic data.
- Go beyond the product you name. Each demo is locked to it (`scope.json`), and without that file nothing is recorded: the
  browser can't leave its web address, the terminal runs only its command-line tool (never a shell), and the desktop driver
  drives only that app, never system or password apps.
  The brand scan reads only your brand's own website.
- Spend money (paid voices) without showing you the cost and getting a yes.
- Send your brand kit, scripts, recordings or videos anywhere. Nothing but the anonymous skill-usage events in
  [PRIVACY.md](PRIVACY.md) leaves your machine unless you choose to share it.

Videos use synthetic voices and visuals: the export step writes "AI-generated narration" into the MP4's description, and when a platform asks
(YouTube, TikTok, Instagram), label them as AI-generated.

## Licences
Code: MIT (see LICENSE). Bundled fallback fonts (Funnel Display, Mulish, DM Mono): SIL Open Font License, see
`engine/assets/fonts`. Music beds are synthesised on your machine by `engine/scripts/make_music.py` (CC0); sound effects
likewise. Kokoro (voice model) is Apache 2.0 and its phonemizer espeak-ng is GPL-3.0; you install both yourself, and
neither is redistributed here. Your own fonts and logos stay under your licences. You own the videos
you make and are responsible for how you publish them; label them as AI-generated where a platform or law asks.

## Contributing and security
See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities or data-leak concerns privately: [SECURITY.md](SECURITY.md).

---

Video Creation Skills is made by [Himanshu Sikaria](https://github.com/himanshu-sikaria), who works at Atlan. It works
without any Atlan product; the one optional offer is described under "Optional: keep your brand kit in Atlan".
