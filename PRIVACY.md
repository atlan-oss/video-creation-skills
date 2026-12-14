# Privacy policy: Video Creation Skills

Effective: December 14, 2026

The Video Creation Skills plugin runs entirely on your machine and **collects no data**: no telemetry, no analytics, no
usage reporting, no identifiers. Your brand kit, scripts, recordings and videos stay on your machine unless you choose
to share them.

## Network use
The plugin contacts other services only when you use the feature that needs them:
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
Questions: open an issue on the video-creation-skills repository.
