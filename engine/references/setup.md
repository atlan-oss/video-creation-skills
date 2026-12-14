# First-time setup
Once per Mac. Steps 0-2 are for everyone; 3-6 only for the video types named. If a check fails, paste its output to
Claude. Claude asks before installing anything new.

**Step 0: a brand kit.** Every video takes its colours, fonts, logos, voice rules and call to action from a brand kit
(`brand.json`, `tone.md`, `house-rules.md`). Make one first with the brand-kit skill (`python3 $SK/brand.py resolve` exits
3 when there is none). Without one, videos render in neutral defaults that obviously need replacing.

| Need | Check | Install hint |
|---|---|---|
| Homebrew | `brew --version` | brew.sh |
| Node 22 or newer (headless capture, render, rehearse) | `node --version` | `brew install node` |
| Python 3 with numpy and Pillow (every build, review and assembly script) | `python3 -c "import numpy, PIL"` | `python3 -m pip install numpy Pillow` |
| ffmpeg + ffprobe (tested on 8.1) | `ffmpeg -version` | `brew install ffmpeg` |
| Google Chrome in `/Applications` (headless rendering and web takes) | open it | google.com/chrome |
| Xcode command line tools (desktop demos, OCR: the Swift helpers use AppKit and Vision) | `xcrun swiftc --version` | `xcode-select --install` |

1. **Everyone: free voice (Kokoro).** `$SK/setup_kokoro.sh --check` finds a working install and prints an
   `export KOKORO_DIR=...` line: add it to `~/.zshrc`. If none exists, `$SK/setup_kokoro.sh --install ~/kokoro` builds one
   in that permanent folder (a Python 3.12 venv with pinned kokoro-onnx, about 340 MB of models, checksummed), asking
   before it installs or downloads anything.
2. **Everyone: check the output.** Ask Claude for a 20-second test short on any topic; it should end with an MP4.
3. **Outside viewers only: ElevenLabs (optional).** Put your own API key in the `ELEVENLABS_API_KEY` environment variable
   (or in `~/.config/elevenlabs/api_key`, `chmod 600`, outside any repo). Claude uses the key but never displays it. Free
   plans carry no commercial licence.
4. **Web demos only.** Sign in once, yourself, in the demo profile (Claude reuses the login, never enters credentials):
   `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --user-data-dir=$HOME/.config/explainer-demo-chrome --use-mock-keychain <app url>`
   (the profile folder is `PROFILE_DEFAULT` in `$SK/cdp_lib.mjs`). Use a demo or sandbox account with synthetic data.
5. **Desktop demos only.** Accessibility and Screen Recording permission for your terminal app; during a take the Mac is
   unlocked, the app frontmost, nobody touching it.
6. **Terminal demos only** (any command; Claude Code is a good example). For Claude Code takes, an MCP config listing only
   the servers the scenario needs; the scaffold's `scenario.json` passes it with `--strict-mcp-config --mcp-config <file>`
   and `"allow_tools"` lists the only tools the take may run (`"permissions": "allowlist"`, so no permission prompt
   appears on camera). Point it at read-only, synthetic data. These takes run with the Mac locked.
