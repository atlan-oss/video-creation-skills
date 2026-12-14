#!/usr/bin/env python3
"""Free local narration with Kokoro-82M (Apache-2.0 weights) via kokoro-onnx. Run it with the Kokoro venv's python (scripts/voice.py does; scripts/setup_kokoro.sh builds the venv).

usage: <venv>/bin/python tts_kokoro.py --script tts_script.json --out <dir>/clips_kokoro [--voice af_heart] [--speed 0.85]
         [--only id1,id2] [--pron <project>/pronunciations.json] [--brand <videoDir>] [--models DIR] [--raw]
       <venv>/bin/python tts_kokoro.py --sample "one line" --name heart --out <dir> [--voice af_heart] [--speed 0.85]

tts_script.json: {"scenes": [{"id": "b1_0", "text": "...", "speed": 0.85, "voice": "af_heart"}, ...]}; per-scene speed and
voice override the flags (beats.json "tts_speed" / "kokoro_voice", resolved by voice.py). Writes <out>/<id>.wav (silence
trimmed to ~120 ms before / 250 ms after speech) and <out>/durations.json (merged, so --only re-voices single lines).
Models: --models, else $KOKORO_MODELS, else $KOKORO_DIR/models, else ./models next to this file. They hold
kokoro-v1.0.onnx, voices-v1.0.bin and espeak/ (rebuilt from espeakng-loader on first use).
Pronunciations: whole-word map {"Nginx": "engine X"}: assets/pronunciations.json, then the brand kit's voice.pronunciations
(--brand: a video folder with engine/brand.json, or a kit folder), then $KOKORO_DIR/pronunciations.json, then --pron (project wins);
case kept (an all-caps word maps to the all-caps spelling). --raw skips both."""
import argparse, json, os, re, sys, wave
import numpy as np
from kokoro_onnx import Kokoro
from kokoro_onnx.tokenizer import EspeakConfig
import espeakng_loader

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--voice', default='af_heart'); ap.add_argument('--speed', type=float, default=1.0)
ap.add_argument('--only', default=''); ap.add_argument('--sample', default=''); ap.add_argument('--name', default='')
ap.add_argument('--raw', action='store_true'); ap.add_argument('--out', required=True); ap.add_argument('--script', default='')
ap.add_argument('--pron', default=''); ap.add_argument('--models', default=''); ap.add_argument('--brand', default='')
a = ap.parse_args()

KD = os.environ.get('KOKORO_DIR', '')
MODELS = a.models or os.environ.get('KOKORO_MODELS') or (os.path.join(KD, 'models') if KD else os.path.join(HERE, 'models'))
for f in ('kokoro-v1.0.onnx', 'voices-v1.0.bin'):
    if not os.path.exists(os.path.join(MODELS, f)):
        sys.exit(f'tts_kokoro: {f} not found in {MODELS} (set KOKORO_DIR, or run scripts/setup_kokoro.sh)')
PRON = {}
if not a.raw:
    # the shared dictionary (assets/pronunciations.json), the brand kit's, $KOKORO_DIR's, then the project's (project wins)
    def _brand_pron():
        if not a.brand: return {}
        sys.path.insert(0, HERE); import brand
        return (brand.load(a.brand).get('voice') or {}).get('pronunciations') or {}
    for p in [os.path.join(HERE, '..', 'assets', 'pronunciations.json'), 'BRAND'] + ([os.path.join(KD, 'pronunciations.json')] if KD else []) + ([a.pron] if a.pron else []):
        if p == 'BRAND': PRON.update({k: v for k, v in _brand_pron().items() if not k.startswith('_')})
        elif p and os.path.exists(p): PRON.update({k: v for k, v in json.load(open(p)).items() if not k.startswith('_')})
def say(text):
    for w, p in PRON.items():
        text = re.sub(r'\b' + re.escape(w) + r'\b', p, text)
        text = re.sub(r'\b' + re.escape(w.upper()) + r'\b', p.upper(), text)
    return text
# espeakng-loader's dylib only honours a data path whose child 'espeak-ng-data' exists, so models/espeak holds the data
# files plus a self-link named espeak-ng-data. Rebuilt from the loader package if missing.
ESPEAK = os.path.join(MODELS, 'espeak')
if not os.path.exists(os.path.join(ESPEAK, 'phontab')):
    import shutil; shutil.copytree(espeakng_loader.get_data_path(), ESPEAK, dirs_exist_ok=True)
    if not os.path.exists(os.path.join(ESPEAK, 'espeak-ng-data')): os.symlink('.', os.path.join(ESPEAK, 'espeak-ng-data'))
k = Kokoro(os.path.join(MODELS, 'kokoro-v1.0.onnx'), os.path.join(MODELS, 'voices-v1.0.bin'),
           espeak_config=EspeakConfig(lib_path=espeakng_loader.get_library_path(), data_path=ESPEAK))

def write_wav(path, samples, sr):
    pcm = (np.clip(samples, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

outdir = os.path.abspath(a.out); os.makedirs(outdir, exist_ok=True)
if a.sample:
    s, sr = k.create(say(a.sample), voice=a.voice, speed=a.speed, lang='en-us')
    p = os.path.join(outdir, f'sample_{a.name or a.voice}.wav'); write_wav(p, s, sr); print(p, f'{len(s)/sr:.1f}s')
    sys.stdout.flush(); os._exit(0)
script = json.load(open(a.script))
only = set(a.only.split(',')) if a.only else None
dp = os.path.join(outdir, 'durations.json'); dur = json.load(open(dp)) if os.path.exists(dp) else {}
for sc in script['scenes']:
    if only and sc['id'] not in only: continue
    s, sr = k.create(say(sc['text']), voice=sc.get('voice') or a.voice, speed=float(sc.get('speed') or a.speed), lang='en-us')
    thr = 0.01; idx = np.where(np.abs(s) > thr)[0]          # trim silence so word timings start where the words are
    if len(idx): s = s[max(0, idx[0] - int(0.12 * sr)): min(len(s), idx[-1] + int(0.25 * sr))]
    write_wav(os.path.join(outdir, f"{sc['id']}.wav"), s, sr); dur[sc['id']] = len(s) / sr
    print(sc['id'], f"{dur[sc['id']]:.1f}s", flush=True)
json.dump(dur, open(dp, 'w'), indent=1)
sys.stdout.flush(); os._exit(0)  # skip onnxruntime's teardown, which aborts on macOS
