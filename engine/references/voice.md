# Voice

## Engines
| | When | Word timings |
|---|---|---|
| **ElevenLabs** (`TTS=eleven VOICE_ID=...`) | Anything someone else will watch | Exact (with-timestamps endpoint) |
| **Kokoro** (default, local, free) | Iterating, internal drafts, battle tests; shippable for internal/social use | Estimated from line length (±0.15 s) |

## One command for every video type
`scripts/voice.py <dir> [--engine kokoro|eleven]` voices `beats.json` (and `<dir>/intro/beats.json` when it exists), writes
`timeline.json` with a `clips` list (what `assemble_live.py` and `mux.py` mix) and lints the story contract. No stage.html
needed, so it serves live web, desktop, EDL and terminal demos as well as stage explainers. ElevenLabs keeps its spend
gate: `voice.py <dir> --engine eleven --voice <id>` prints the bill, then `--approve <hash>`.

## Kokoro (free, local)
- **Where it lives**: `KOKORO_DIR` holds `.tts-venv/` (Python 3.12, kokoro-onnx 0.6.1 + pins) and `models/`
  (`kokoro-v1.0.onnx`, `voices-v1.0.bin`, `espeak/`). No default location: set `KOKORO_DIR` (setup.md step 1).
  `scripts/setup_kokoro.sh` finds a working one (`--check`) or builds one with the pinned versions (`--install <dir>`,
  asks before installing anything). The synthesis script is vendored: `scripts/tts_kokoro.py`.
- **Speed**: synthesis at 1.0, always (slowed synthesis was heard as off-sounding pronunciation and pace). Measured on
  one 19-word line: af_heart 150 wpm, am_puck 147, af_bella 143, am_michael 139 at 1.0; at 0.85-0.88 Kokoro stretches
  vowels and sounds slowed down. Pace comes from `"pause"` (silence after each line; top level or per beat; per type in
  `assets/layouts/styles.json`: tutorial 0.55, explainers 0.45, shorts 0.3) and `"gap"` (after a beat). `"tts_speed"`
  still exists (top, beat or line) for a deliberate effect only.
- **Pronunciations**: `assets/pronunciations.json` (shared generic tech terms: SQL, API, JSON, CLI, SaaS, MCP, ID ...), then
  the brand kit's `voice.pronunciations` (brand.json), then `$KOKORO_DIR/pronunciations.json`, then `<dir>/pronunciations.json` (project wins); whole-word respellings applied to the
  spoken text only. Write `say` plainly ("the JSON response"); never speak an id, a file name, snake_case or a path. voice.py
  runs check_story's SAY check first and refuses to voice until the line is fixed or the term is in a dictionary. The older `"speed"` key time-stretches every clip in the mix (atempo); projects that set
  it keep synthesis at 1.0 unless they set `tts_speed`. Only changed lines are re-voiced (`clips_kokoro/manifest.json`),
  so tuning one line costs seconds.
- **Voice**: `"kokoro_voice"` is the one Kokoro voice key: at the top of beats.json, per beat (a second speaker) or per
  line (innermost wins); else `$VOICE`, else af_heart. A legacy top-level `"voice"` that looks like a Kokoro id (`af_heart`)
  is still used, with a printed warning. `new_demo.sh --brief <brief.json>` copies the brief's `variant.voice` into the
  demo's `kokoro_voice`, so a slides-then-demo keeps one narrator across the handoff.
- **Pronunciations**: `<dir>/pronunciations.json` (`{"Nginx": "engine x"}`, whole words, case kept) on top of
  the brand kit's and `$KOKORO_DIR/pronunciations.json`.
- **Other beats.json keys**: `gap` (hold after a beat, top or per beat; put navigation there), `pause` (silence after each
  line inside a beat, default 0.25 s), `locked` (ElevenLabs: never re-voice), `plain` (jargon translations, check_story.py).
- Word timings are estimated, so captions can drift ±0.15 s and per-line wpm on short lines reads high; final renders
  for outside viewers use ElevenLabs.

`tts_eleven.py` sends one request per beat (intonation carries across the beat's sentences) and passes the neighbouring
beats as `previous_text`/`next_text` so beats join smoothly. Clips are kept in `<video>/clips/` and reused while
beats.json is unchanged: commit them, they cost credits.

## Model
- Default `eleven_v4` (released 2026-09-28): best quality and voice accuracy, and about 3.6x cheaper per character than multilingual v2 on the Creator plan at launch (0.12 vs 0.44 credits/char). It takes only stability and similarity (no style, speed or SSML); pauses come from punctuation. It supports /with-timestamps and previous_text/next_text.
- `eleven_multilingual_v2`: steady long-form narration; the fallback if v4 shows artefacts.
- House settings: stability 0.40, similarity 0.75 (v2 adds style 0, speaker boost on). Default voice: Emma `8nrCzpcW3j4By5SgCxTv` (young American female, narrative), close to Kokoro af_heart (`/v1/similar-voices` with a Kokoro sample found it). A brand kit's `audio.voice_hint` describes the voice to look for instead.
- To find a voice like a sample: POST /v1/similar-voices with `audio_file`. To copy one: POST /v1/voices/add (instant clone) with 2–4 min of clean audio.
- `eleven_v3` (`MODEL=eleven_v3`) is more expressive but produced audible echo/reverb artefacts on 20-50 s passages in
  review; it also rejects previous/next text. Use only for short, emotive lines.
- **Mixing** (`audio_level.py`, used by mux.py, assemble_live.py): one linear gain to -16 LUFS; when the peaks don't
  leave room for it (Kokoro is peaky; ElevenLabs peaks near full scale), a fast true-peak limiter at -2 dBFS on a 4x
  oversampled signal catches only the peaks, and a re-measure adds the make-up gain it costs. Result -16 +- 0.2 LUFS, TP
  about -1.9 dBTP (one mix went from -22.7 to -16.1). The old peak-capped gain left mixes 4-7 dB short of G4.
  `"limiter": false` in live.json (or `MUX_LIMITER=0`) restores it. Never dynamic loudnorm: it lifts quiet tails and room
  tone, which listeners hear as echo.

## Choosing a voice
List the account's voices (names, labels) with GET /v2/voices; make a ~10 s sample of 3-4 candidates with
`tts_eleven.py --sample "<one line from the script>" --voice <id> --name <label> --out <dir>` and let the user pick by ear.
You cannot hear audio: say so, and recommend from labels and fit with the audience, never claim a voice "sounds" a way.
Narration-friendly premades: Matilda (US, knowledgeable), Eric (US, trustworthy), Daniel (UK, broadcaster), Alice (UK, educator).

## Key, credits, licence
- Key: `$ELEVENLABS_API_KEY` or `~/.config/elevenlabs/api_key` (chmod 600, outside any repo). Never read, echo or log the
  value; check it with an HTTP status only. If the user drops a key file inside a repo, move it out before anything else.
- Credits: 1 character = 1 credit. A 2-minute script ≈ 1,800 characters. Check before a full render:
  GET /v1/user/subscription → character_count / character_limit.
- Free tier: 10,000 credits a month, **no commercial licence**, and **no library (shared) voices via the API**. Anything
  public or customer-facing needs a paid plan; say so before it ships.
- Only the script text leaves the machine. Never put personal, customer or secret data in a script.
