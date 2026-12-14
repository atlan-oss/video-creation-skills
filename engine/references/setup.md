# First-time setup
Once per Mac. Steps 0-2 are for everyone; 3-6 only for the video types named. If a check fails, paste its output to
Claude. Claude asks before installing anything new.

**Step 0: a brand kit.** Every video takes its colours, fonts, logos, voice rules and call to action from a brand kit
(`brand.json`, `tone.md`, `house-rules.md`). Make one first with the brand-kit skill (`python3 $SK/brand.py resolve` exits
3 when there is none). Without one, videos render in neutral defaults that obviously need replacing.

| Need | Check | Install hint |
|---|---|---|
| Homebrew | `brew --version` | brew.sh |
| Node 22 or newer (headless capture, render, rehearse) | `node --version` | nodejs.org/en/download |
| Python 3 with numpy and Pillow (every build, review and assembly script) | `python3 -c "import numpy, PIL"` | numpy.org/install, pillow.readthedocs.io (installation) |
| ffmpeg + ffprobe (tested on 8.1) | `ffmpeg -version` | ffmpeg.org/download.html |
| Google Chrome in `/Applications` (headless rendering and web takes) | open it | google.com/chrome |
| Xcode command line tools (desktop demos, OCR: the Swift helpers use AppKit and Vision) | `xcrun swiftc --version` | developer.apple.com/xcode/resources |

1. **Everyone: free voice (Kokoro).** The plugin does not install it for you. Set it up once by following the kokoro-onnx
   project's own install guide (github.com/thewh1teagle/kokoro-onnx), into this layout, then add
   `export KOKORO_DIR=<that folder>` to your shell profile (default when unset: `~/.video-creation-skills/kokoro`):
   - `$KOKORO_DIR/.tts-venv/`: a Python 3.12 virtual environment with kokoro-onnx installed. Tested versions: attrs==26.1.0 cloudpickle==3.1.2 dlinfo==2.0.0 espeakng-loader==0.2.4 flatbuffers==25.12.19 joblib==1.6.0 kokoro-onnx==0.6.1 numpy==2.5.3 onnxruntime==1.30.0 packaging==26.3 phonemizer==3.4.0 protobuf==7.36.2 typing_extensions==4.16.0
   - `$KOKORO_DIR/models/kokoro-v1.0.onnx` (sha256 7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5) and
     `$KOKORO_DIR/models/voices-v1.0.bin` (sha256 bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d), from the
     kokoro-onnx "model-files-v1.0" release.
   `zsh $SK/doctor.sh` reports OK once the layout is right. Kokoro is Apache-2.0; its phonemizer espeak-ng is GPL-3.0.
2. **Everyone: check the output.** Ask Claude for a 20-second test short on any topic; it should end with an MP4.
3. **Outside viewers only: ElevenLabs (optional).** Put your own API key in the `ELEVENLABS_API_KEY` environment variable
   (or in `~/.config/elevenlabs/api_key`, `chmod 600`, outside any repo). Claude uses the key but never displays it. Free
   plans carry no commercial licence.
4. **Web demos only.** Sign in once, yourself, in the demo profile (Claude reuses the login, never enters credentials):
   `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --user-data-dir=$HOME/.config/explainer-demo-chrome --use-mock-keychain <app url>`
   (the profile folder is `PROFILE_DEFAULT` in `$SK/cdp_lib.mjs`). Use a demo or sandbox account with synthetic data.
5. **Desktop demos only.** Accessibility and Screen Recording permission for your terminal app; during a take the Mac is
   unlocked, the app frontmost, nobody touching it.
6. **Terminal demos only** (the user's own CLI, declared with `--cmd`; Claude Code is a good example). For Claude Code takes, an MCP config listing only
   the servers the scenario needs; the scaffold's `scenario.json` passes it with `--strict-mcp-config --mcp-config <file>`
   and `"allow_tools"` lists the only tools the take may run (`"permissions": "allowlist"`, so no permission prompt
   appears on camera). Point it at read-only, synthetic data. These takes run with the Mac locked.
