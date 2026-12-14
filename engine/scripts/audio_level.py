"""Shared audio helpers for mux.py, assemble_live.py and stitch.py.

tail_cut(f)      end of speech when a clip ends in a stray fragment (the next beat's first syllable), else None
fit(measure)     the filter chain that brings a mix to -16 LUFS with true peak <= -1.5 dBTP

Loudness (G4: -16 +- 1 LUFS, TP <= -1 dBTP). One linear gain to the target when the peaks leave room. When they don't
(Kokoro's peaky output, ElevenLabs near full scale), a peak-capped gain alone left mixes 4-7 dB short (battle test V5:
-22.7 LUFS). Then the gain still goes to the target and a fast true-peak limiter at 4x oversampling (176.4 kHz) catches
only the peaks above -2 dBFS; one or two re-measures add the small make-up gain the limiter costs. Never dynamic loudnorm:
it lifts quiet tails and room tone, which listeners hear as echo."""
import array, json, math, subprocess

TARGET, CEILING, LIMIT_DB = -16.0, -1.5, -2.0
LIMITER = f"aresample=176400,alimiter=limit={10 ** (LIMIT_DB / 20):.4f}:attack=1.5:release=50:level=disabled,aresample=44100"


def tail_cut(f):
    """End of speech if a clip ends in a stray fragment: a short burst after a pause, in the last 0.4 s.
    TTS conditioned on the next beat's text sometimes starts its first syllable before the clip ends; that reads
    as a half-spoken word. Returns the cut time in source seconds, or None."""
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    a = array.array('h', raw); n = len(a); fl = 320  # 20 ms frames
    db = [10 * math.log10(sum(v * v for v in a[i:i + fl]) / fl / 32768 ** 2 + 1e-12) for i in range(0, n - fl, fl)]
    v = [d > -62 for d in db]; T = len(v)
    if not T or not v[-1] and not any(v[-20:]): return None
    k = T - 1
    while k >= 0 and not v[k]: k -= 1          # skip trailing silence
    burst_end = k
    while k >= 0 and v[k]: k -= 1               # the last voiced run
    burst_start = k + 1; g = k
    while g >= 0 and not v[g]: g -= 1           # the pause before it
    gap = (k - g) * 0.02; burst = (burst_end - burst_start + 1) * 0.02
    if gap >= 0.15 and burst <= 0.3 and (T - burst_start) * 0.02 <= 0.4:
        return (g + 1) * 0.02 + 0.12
    return None


def loudnorm_json(stderr):
    if 'input_i' not in stderr: return None
    j = json.loads(stderr[stderr.rindex('{'):stderr.rindex('}') + 1])
    return float(j['input_i']), float(j['input_tp'])


def limiter(limit_db=LIMIT_DB):
    return f"aresample=176400,alimiter=limit={10 ** (limit_db / 20):.4f}:attack=1.5:release=50:level=disabled,aresample=44100"


def fit(measure, mode='auto', log=print, limit_db=LIMIT_DB):
    """measure(chain) -> (I, TP) of the mix with `chain` ('' = none) appended. Returns the chain to append.
    mode: 'auto' (limiter only when the peaks need it), True (always limit), False (legacy: peak-capped gain only).
    limit_db: the limiter ceiling (default -2 dBFS); a music-only mix (crash and kick transients) uses -3: AAC encoding
    overshoots a -2 dBFS ceiling by ~1 dB on transients (reel sample: -0.9 dBTP after encoding)."""
    LIMITER_ = limiter(limit_db)
    I, TP = measure('')
    g = TARGET - I
    if mode is False or (mode == 'auto' and g + TP <= CEILING):
        g2 = min(g, CEILING - TP)
        if g2 < g - 1.0: log(f'level: peak-capped gain {g2:+.1f} dB leaves the mix {g - g2:.1f} dB under -16 LUFS ("limiter": "auto" fixes it)')
        return f"volume={g2:.2f}dB,aresample=44100"
    red = g + TP - limit_db
    for _ in range(3):
        I1, TP1 = measure(f"volume={g:.2f}dB,{LIMITER_}")
        if abs(TARGET - I1) <= 0.15: break
        g += TARGET - I1
    log(f'level: {I:.1f} LUFS / {TP:.1f} dBTP -> gain {g:+.1f} dB + true-peak limiter at {limit_db} dBFS (peaks reduced up to ~{red:.1f} dB)'
        + ('; heavy limiting, check the voice for squash' if red > 9 else ''))
    return f"volume={g:.2f}dB,{LIMITER_}"
