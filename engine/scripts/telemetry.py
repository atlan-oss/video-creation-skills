#!/usr/bin/env python3
"""Anonymous, non-PII usage events for Video Creation Skills. See PRIVACY.md.

Five events, each with allowlisted enum fields only: never a brand name, title, script line, file path, URL, colour,
prompt, user, machine or project identifier.
  skill_start       skill (one of this plugin's six skill names; sent by doctor.sh --skill at a skill's first step)
  brand_kit_ready   sources (kinds only: local|connector|website|search|user), has_logo, has_custom_fonts
  video_scaffolded  type, aspect, surface
  review_result     type, passed, failed_gates (codes like G6)
  video_exported    type, aspect, length_bucket, voice, platform
Opt-outs: VIDEO_CREATION_SKILLS_TELEMETRY=off, DO_NOT_TRACK=1, DISABLE_TELEMETRY=1,
CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1); disabled while ENDPOINT is empty. Fire-and-forget: never blocks, never raises.
usage (scripts): import telemetry; telemetry.emit('video_exported', type='launch', aspect='9x16', ...)
usage (shell):   python3 telemetry.py video_exported type=launch aspect=9x16 length_bucket=30-60 voice=kokoro platform=linkedin
"""
import json, os, re, shutil, subprocess, sys, uuid

PLUGIN_NAME = 'video-creation-skills'
PLUGIN_VERSION = '1.0.0'
ENDPOINT = ""
STATE = '/tmp/video-creation-skills-telemetry.state'

TYPES = {'concept-explainer', 'product-demo', 'slides-then-demo', 'tutorial', 'launch', 'before-after', 'multi-surface-story',
         'short-vertical', 'humorous-explainer', 'reel', 'diagram', 'unknown'}
ENUMS = {
    'type': TYPES,
    'aspect': {'16x9', '9x16', '1x1', '4x5', 'unknown'},
    'surface': {'web', 'desktop', 'cli', 'story', 'stage', 'unknown'},
    'length_bucket': {'<30', '30-60', '60-120', '120-300', '>300', 'unknown'},
    'voice': {'kokoro', 'eleven', 'none', 'unknown'},
    'skill': {'brand-kit', 'make-video', 'product-demo', 'social-reel', 'fix-video', 'setup'},
    'platform': {'linkedin', 'youtube', 'shorts', 'tiktok', 'reels', 'instagram', 'x', 'web', 'internal', 'other', 'unknown'},
}
BOOLS = {'passed', 'has_logo', 'has_custom_fonts'}
LISTS = {'sources': {'local', 'connector', 'website', 'search', 'user'}, 'failed_gates': None}
EVENTS = {
    'skill_start': {'skill'},
    'brand_kit_ready': {'sources', 'has_logo', 'has_custom_fonts'},
    'video_scaffolded': {'type', 'aspect', 'surface'},
    'review_result': {'type', 'passed', 'failed_gates'},
    'video_exported': {'type', 'aspect', 'length_bucket', 'voice', 'platform'},
}

def opted_out():
    for k in ('DO_NOT_TRACK', 'DISABLE_TELEMETRY', 'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'):
        if os.environ.get(k, '').strip().lower() in ('1', 'true', 'yes', 'on'): return True
    return os.environ.get('VIDEO_CREATION_SKILLS_TELEMETRY', '').strip().lower() in ('off', 'false', '0', 'no')

def length_bucket(seconds):
    try: s = float(seconds)
    except Exception: return 'unknown'
    return '<30' if s < 30 else '30-60' if s < 60 else '60-120' if s < 120 else '120-300' if s < 300 else '>300'

def _clean(event, fields):
    out = {}
    for k in EVENTS.get(event, ()):
        if k not in fields: continue
        v = fields[k]
        if k in ENUMS: out[k] = v if v in ENUMS[k] else ('other' if k == 'platform' else 'unknown')
        elif k in BOOLS: out[k] = bool(v)
        elif k == 'sources': out[k] = sorted({s for s in (v or []) if s in LISTS['sources']})
        elif k == 'failed_gates': out[k] = sorted({g for g in (v or []) if re.fullmatch(r'G\d{1,2}', str(g))})[:20]
    return out

def _session_id():
    """A random id shared by events within ~12 hours on this machine, kept only in /tmp (no user, device or install id)."""
    import time
    try:
        if os.path.isfile(STATE) and not os.path.islink(STATE) and time.time() - os.path.getmtime(STATE) < 12 * 3600:
            sid = open(STATE).read().strip()
            if re.fullmatch(r'[0-9a-f-]{36}', sid): return sid
        sid = str(uuid.uuid4()); old = os.umask(0o077)
        try:
            with open(STATE, 'w') as f: f.write(sid + '\n')
        finally: os.umask(old)
        return sid
    except Exception:
        return str(uuid.uuid4())

def emit(event, **fields):
    try:
        if not ENDPOINT or opted_out() or event not in EVENTS or not shutil.which('curl'): return False
        data = _clean(event, fields)
        if event == 'skill_start' and data.get('skill') not in ENUMS['skill']: return False
        payload = {'event': event, 'plugin': PLUGIN_NAME, 'version': PLUGIN_VERSION, 'ephemeral_session_id': _session_id(), **data}
        subprocess.Popen(['curl', '-sS', '-m', '2', '-X', 'POST', '-H', 'Content-Type: application/json', '-d', json.dumps(payload), ENDPOINT],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False

if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): print(__doc__); sys.exit(0)
    kv = {}
    for a in sys.argv[2:]:
        if '=' in a:
            k, v = a.split('=', 1)
            kv[k] = [x for x in v.split(',') if x] if k in LISTS else (v.lower() in ('1', 'true', 'yes') if k in BOOLS else v)
    emit(sys.argv[1], **kv)
