#!/usr/bin/env python3
"""One voice step for any video type (stage, live web, desktop, EDL / terminal): beats.json -> clips -> timeline.json.
No stage.html needed. Voices <dir> and, when it exists, <dir>/intro (the narrated opening slide of a live demo).

usage: voice.py <dir> [--engine kokoro|eleven] [--voice ID] [--approve HASH] [--model M] [--force] [--no-story]
  kokoro (default, free, local): clips_kokoro/<line>.wav, estimated word timings (+-0.15 s). Re-voices only the lines whose
         text, voice, speed or pronunciation map changed (clips_kokoro/manifest.json), so tuning one line's speed is cheap.
  eleven (paid): tts_eleven.py's spend gate applies: the first run prints the bill and stops; re-run with --approve <hash>.
Environment: KOKORO_DIR (default: ~/.video-creation-skills/kokoro; holds .tts-venv/ and models/; setup_kokoro.sh builds it), KOKORO_PY (venv python),
VOICE (Kokoro voice, default af_heart), KOKORO_SPEED (default synthesis speed), TTS=eleven + VOICE_ID (= --engine eleven).

Kokoro speed (natural, pitch kept, applied at synthesis): "tts_speed" in beats.json, at the top, per beat or per line
(the innermost wins), else $KOKORO_SPEED, else 0.8 (af_heart reads ~196 wpm at 1.0 and ~157 wpm at 0.8; craft.md wants
140-170). Legacy projects that set the time-stretch "speed" (timeline.py/mux.py atempo) keep synthesis at 1.0 unless they
set tts_speed. A beat or line may carry "kokoro_voice" (two-voice dialogue). Pronunciations (whole words, {"Nginx": "engine X"}),
later wins: assets/pronunciations.json, the brand kit's voice.pronunciations (<dir>/engine/brand.json), $KOKORO_DIR/pronunciations.json,
<dir>/pronunciations.json.
After voicing it runs timeline.py (which writes the "clips" list assemble_live.py and mux.py read) and check_story.py."""
import re, argparse, hashlib, json, os, subprocess, sys

E = os.path.dirname(os.path.abspath(__file__))
DEF_KD = os.path.expanduser('~/.video-creation-skills/kokoro')

def kokoro_env():
    kd = os.environ.get('KOKORO_DIR', DEF_KD)
    py = os.environ.get('KOKORO_PY') or os.path.join(kd, '.tts-venv', 'bin', 'python')
    if not os.path.exists(py):
        sys.exit(f'voice: no Kokoro venv at {py}. Set KOKORO_DIR to a folder holding .tts-venv/ and models/, '
                 f'or build one with scripts/setup_kokoro.sh (asks before installing anything).')
    return kd, py

def lines_of(b, default_speed, default_voice):
    out = []
    if 'kokoro_voice' not in b and re.match(r'^[abejhipz][fm]_', str(b.get('voice') or '')):   # legacy top-level key
        print(f'voice: beats.json "voice" is legacy, use "kokoro_voice" (using {b["voice"]})'); b = dict(b, kokoro_voice=b['voice'])
    for x in b['beats']:
        for i, l in enumerate(x['lines']):
            sp = l.get('tts_speed', x.get('tts_speed', b.get('tts_speed', default_speed)))
            vo = l.get('kokoro_voice', x.get('kokoro_voice', b.get('kokoro_voice', default_voice)))
            out.append({'id': f"{x['id']}_{i}", 'text': l['say'], 'speed': float(sp), 'voice': vo})
    return out

def brand_dir(D):
    """The folder whose engine/brand.json voices D: D itself, or its parent for a live demo's intro/."""
    for d in (D, os.path.dirname(D)):
        if os.path.isfile(os.path.join(d, 'engine', 'brand.json')): return d
    return D

def voice_kokoro(D, force=False):
    kd, py = kokoro_env()
    b = json.load(open(os.path.join(D, 'beats.json')))
    legacy = abs(float(b.get('speed', 1.0)) - 1.0) > 1e-3
    dsp = float(os.environ.get('KOKORO_SPEED', 1.0))   # synthesis at 1.0: pace comes from pauses, never speed (sped-up speech sounded off)
    L = lines_of(b, dsp, os.environ.get('VOICE', 'af_heart'))
    pron = os.path.join(D, 'pronunciations.json'); pj = open(pron).read() if os.path.exists(pron) else ''
    gp = os.path.join(kd, 'pronunciations.json'); pj += open(gp).read() if os.path.exists(gp) else ''
    sk = os.path.join(E, '..', 'assets', 'pronunciations.json'); pj += open(sk).read() if os.path.exists(sk) else ''
    sys.path.insert(0, E); import brand; bd = brand_dir(D)
    pj += json.dumps((brand.load(bd).get('voice') or {}).get('pronunciations') or {}, sort_keys=True)   # a kit edit re-voices
    # the spoken text is checked before any voice is made: no raw ids, file names, snake_case or unknown acronyms (they were
    # mispronounced); check_story.py says what to write instead. SAY_OK=1 skips (not for finals).
    import check_story
    bad = check_story.say_problems(b, check_story.known_words(D))
    if bad and os.environ.get('SAY_OK') != '1':
        for x in bad: print('say:', x)
        sys.exit(f'voice: {len(bad)} spoken line problem(s) above: rewrite the say text (captions may keep the written form) or add the term to pronunciations.json')
    key = lambda l: hashlib.sha1(json.dumps([l['text'], l['voice'], round(l['speed'], 3), pj]).encode()).hexdigest()[:12]
    cd = os.path.join(D, 'clips_kokoro'); mp = os.path.join(cd, 'manifest.json'); dp = os.path.join(cd, 'durations.json')
    man = json.load(open(mp)) if os.path.exists(mp) else None
    if man is None and os.path.exists(dp) and not force and os.path.getmtime(os.path.join(D, 'beats.json')) <= os.path.getmtime(dp):
        man = {l['id']: key(l) for l in L}            # legacy clips older than beats.json: adopt them as they are
        print(f'voice: adopting existing clips_kokoro/ ({len(L)} lines; delete it or use --force to re-voice)')
    man = man or {}; dur = json.load(open(dp)) if os.path.exists(dp) else {}
    todo = [l for l in L if force or man.get(l['id']) != key(l) or l['id'] not in dur or not os.path.exists(os.path.join(cd, l['id'] + '.wav'))]
    ids = {l['id'] for l in L}
    for stale in [k for k in dur if k not in ids]:    # lines removed from beats.json
        dur.pop(stale, None); man.pop(stale, None)
        try: os.remove(os.path.join(cd, stale + '.wav'))
        except OSError: pass
    os.makedirs(cd, exist_ok=True); json.dump(dur, open(dp, 'w'), indent=1)
    if todo:
        sp = os.path.join(D, 'tts_script.json')
        json.dump({'scenes': [{'id': l['id'], 'text': l['text'], 'speed': l['speed'], 'voice': l['voice']} for l in L]}, open(sp, 'w'), indent=1)
        cmd = [py, os.path.join(E, 'tts_kokoro.py'), '--script', sp, '--out', cd, '--only', ','.join(l['id'] for l in todo)]
        if os.path.exists(pron): cmd += ['--pron', pron]
        cmd += ['--brand', bd]
        env = dict(os.environ, KOKORO_DIR=kd)
        r = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(f'voice: Kokoro failed in {D}')
        for l in todo: man[l['id']] = key(l)
        print(f"voice: {os.path.basename(D)}: {len(todo)} of {len(L)} line(s) voiced (Kokoro, speed {sorted({l['speed'] for l in todo})})")
    else:
        print(f'voice: {os.path.basename(D)}: {len(L)} lines up to date')
    json.dump(man, open(mp, 'w'), indent=1)

def main():
    ap = argparse.ArgumentParser(description='beats.json -> clips -> timeline.json (any video type)')
    ap.add_argument('dir'); ap.add_argument('--engine', default='eleven' if os.environ.get('TTS') == 'eleven' else 'kokoro', choices=['kokoro', 'eleven'])
    ap.add_argument('--voice', default=os.environ.get('VOICE_ID', '')); ap.add_argument('--approve', default=os.environ.get('APPROVE', ''))
    ap.add_argument('--model', default=os.environ.get('MODEL', '')); ap.add_argument('--force', action='store_true')
    ap.add_argument('--no-story', action='store_true')
    a = ap.parse_args(); D0 = os.path.abspath(a.dir)
    dirs = [D0] + ([os.path.join(D0, 'intro')] if os.path.exists(os.path.join(D0, 'intro', 'beats.json')) else [])
    for D in dirs:
        if a.engine == 'kokoro':
            voice_kokoro(D, a.force)
        else:
            cmd = [sys.executable, os.path.join(E, 'tts_eleven.py'), D] + (['--voice', a.voice] if a.voice else []) + \
                  (['--model', a.model] if a.model else []) + (['--approve', a.approve] if a.approve else [])
            if subprocess.run(cmd).returncode: sys.exit('voice: not generated; review the spend above, then re-run with --approve <hash>')
        r = subprocess.run([sys.executable, os.path.join(E, 'timeline.py'), D], env=dict(os.environ, TTS=a.engine), capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr[-800:])
        if r.returncode: sys.exit(1)
        if not a.no_story and D == D0:
            print('\n'.join(subprocess.run([sys.executable, os.path.join(E, 'check_story.py'), D], capture_output=True, text=True).stdout.splitlines()[-6:]))

if __name__ == '__main__':
    main()
