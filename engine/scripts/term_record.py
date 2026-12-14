#!/usr/bin/env python3
"""Record the user's own command-line tool headlessly, as an asciicast v2 file.

Runs the command in a pseudo-terminal of a fixed size, drives it from a scenario (typed like a person, a few chars per
frame), and logs every byte the terminal emits with timestamps.
No screen, no GUI: works with the Mac locked. Render the cast with term_replay.html + record_headless.mjs (the replay can
hide a TUI's footer rows under its input box; `&footer=1` keeps them). The cast itself records everything.

usage: term_record.py scenario.json            prints the exact command the take will run, then stops
       term_record.py scenario.json --approved  runs it (only after the user has seen that command and said yes)
scenario.json:
{ "cmd": ["mytool", "status"],          # the program declared in scope.json, run directly (never a shell)
  "cwd": "<the project folder>", "cols": 110, "rows": 32,
  "env": {"PATH_PREPEND": "/abs/shim"}, "cast": "/abs/terminal.cast", "events": "/abs/events.jsonl",
  "max_seconds": 1500,
  "watch": [ {"glob": "/abs/work/**/*.html", "event": "deck_written"} ],
  "markers": [ {"match": "regex over new screen text", "event": "skill_read", "once": true} ],
  "steps": [ {"do": "wait_quiet", "secs": 3}, {"do": "dialog", "match": "Choose", "choose": "Sample project"},
             {"do": "type", "text": "...", "paste": true, "event": "prompt_sent"}, {"do": "key", "keys": "\\r"},
             {"do": "wait_idle", "quiet": 6, "event": "turn_done"}, {"do": "exit"} ] }
A tool that asks "Do you want to ...?" is answered No (Esc): the recorder never approves anything. Stripped screen
text goes to <cast>.txt for debugging.
Dialog steps pick a menu option by its text: {"do": "dialog", "match": "<menu title regex>", "choose": "<option text>"}.
The option is found with or without a number and reached with arrow keys from the highlighted row. An option that
can't be found STOPS the take (exit 3), so a stray Enter never picks the wrong one.

Size: 110x32 by default, a normal terminal (~110 columns). Reviewers found 78-90 columns rendered the terminal like a
zoomed screen (the font looks enlarged, which hurts the whole video). The terminal camera holds one framing (no pushes, no drift); named lines get spotlights.

Scope: only the one product CLI declared for the demo. Shells, interpreters, package runners, downloaders and AI agent
CLIs are refused (a take must not be a way to run arbitrary code or arbitrary instructions). Credential-looking
variables (*TOKEN*, *SECRET*, *PASSWORD*, *_KEY, AWS_*, ...) are removed from the child's environment.
"""
import codecs, fcntl, glob, json, os, pty, re, select, signal, struct, sys, termios, time

APPROVED = '--approved' in sys.argv[2:]
sc = json.load(open(sys.argv[1]))
# scope: only the product CLI declared for this demo (scope.json "cmd", from new_demo.sh --cmd), never a shell,
# interpreter, downloader or AI agent CLI (a take types into the program; it must not run arbitrary code or instructions)
NEVER = {'sh', 'bash', 'zsh', 'fish', 'dash', 'ksh', 'tcsh', 'csh', 'pwsh', 'powershell', 'cmd', 'python', 'python3', 'node', 'deno',
         'bun', 'ruby', 'perl', 'php', 'osascript', 'curl', 'wget', 'eval', 'sudo', 'env', 'xargs', 'npx', 'uvx', 'pipx',
         'claude', 'codex', 'gemini', 'aider', 'goose', 'opencode', 'cursor-agent', 'amp', 'copilot', 'q', 'ollama', 'llm'}
prog = os.path.basename(sc['cmd'][0]) if sc.get('cmd') else ''
if not prog or prog in NEVER or prog.split('.')[0] in NEVER or re.match(r'python\d|node\d', prog):
    sys.exit(f'term_record: "{prog}" is not a product CLI; a terminal demo runs only the program declared for it (new_demo.sh --cmd)')
_scope = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'scope.json')
if os.path.exists(_scope):
    want = (json.load(open(_scope)).get('cmd') or '').strip()
    if want and prog != want: sys.exit(f'term_record: scenario runs "{prog}" but this demo is scoped to "{want}" (scope.json)')
COLS, ROWS = sc.get('cols', 110), sc.get('rows', 32)
sc['cwd'] = os.path.abspath(os.path.expanduser(sc.get('cwd') or os.getcwd()))
if len(sc['cwd']) > 40: print(f'note: the take folder path is {len(sc["cwd"])} chars; some tools show it in their header', flush=True)
import shlex
print('This take runs, in ' + sc['cwd'] + ':\n  ' + shlex.join(sc['cmd']), flush=True)
if not APPROVED:
    print('Show the user this command. Run again with --approved only after they agree.', flush=True); sys.exit(2)
ANSI = re.compile(r'\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][0-9A-Za-z]|\x1b[=>78DEHMNOZc]|[\x00-\x08\x0b-\x1f\x7f]')
PROMPT = re.compile(r'Do you want to (?:proceed|continue|create|allow|run|delete|overwrite)[^\n?]{0,200}\?|\[y/N\]|\(y/n\)', re.I)

env = dict(os.environ, TERM='xterm-256color', COLORTERM='truecolor', COLUMNS=str(COLS), LINES=str(ROWS))
for k in [k for k in env if k.startswith(('CLAUDECODE', 'CLAUDE_CODE_', 'CLAUDE_PID', 'CLAUDE_EFFORT'))]:
    del env[k]                       # the parent session's markers stay out of the recorded tool's environment
CRED = re.compile(r'(TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|_KEY$|^AWS_|^GOOGLE_APPLICATION|^SNOWFLAKE_|^DATABASE_URL$|^GH_|^GITHUB_)', re.I)
for k in [k for k in env if CRED.search(k) and not k.startswith('ANTHROPIC_')]:
    del env[k]                       # no credentials in the recorded session's environment
for k, v in (sc.get('env') or {}).items():
    if k == 'PATH_PREPEND': env['PATH'] = v + ':' + env['PATH']
    else: env[k] = v
# machine sharing: hold the recording lock for the session (renders through ffrun wait), and wait for running renders
_WI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wait_idle.sh')
import subprocess, atexit
if os.path.exists(_WI):
    if subprocess.run(['bash', _WI, '--take-begin', 'term_record ' + os.path.basename(sc['cast']), '--max', str(sc.get('wait_busy', 900))]).returncode:
        sys.exit('term_record: the machine is busy (wait_idle.sh --status); take refused')
    atexit.register(lambda: subprocess.run(['bash', _WI, '--take-end']))
pid, fd = pty.fork()
if pid == 0:
    os.chdir(sc['cwd']); os.execvpe(sc['cmd'][0], sc['cmd'], env)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', ROWS, COLS, 0, 0))

t0 = time.time(); dec = codecs.getincrementaldecoder('utf-8')('replace')
cast = open(sc['cast'], 'w'); txt = open(sc['cast'] + '.txt', 'w'); evf = open(sc['events'], 'w')
cast.write(json.dumps({'version': 2, 'width': COLS, 'height': ROWS, 'timestamp': int(t0),
                       'env': {'TERM': 'xterm-256color', 'SHELL': '/bin/zsh'}}) + '\n')
screen = ''          # stripped text since the last checkpoint (what the policy/markers look at)
seen = ''            # all stripped text (markers that fire once)
last_out = time.time(); fired = set(); watched = {}

def now(): return round(time.time() - t0, 3)
def event(name, **kw):
    e = {'t': now(), 'event': name, **kw}; evf.write(json.dumps(e) + '\n'); evf.flush(); print('EVENT', e, flush=True)

def pump(timeout=0.05):
    """read whatever the terminal emits; record it; return True if anything came"""
    global screen, seen, last_out
    if STOP: raise SystemExit('stopped')
    r, _, _ = select.select([fd], [], [], timeout)
    if not r: return False
    try: b = os.read(fd, 65536)
    except OSError: raise SystemExit
    if not b: raise SystemExit
    s = dec.decode(b)
    if s:
        cast.write(json.dumps([now(), 'o', s]) + '\n'); cast.flush()
        plain = ANSI.sub('', re.sub(r'\x1b\[\d*[GC]', ' ', s)); screen += plain; seen += plain; txt.write(plain); txt.flush()
        last_out = time.time(); markers()
    return True

def markers():
    for m in sc.get('markers', []):
        if m['event'] in fired and m.get('once', True): continue
        if re.search(m['match'], seen[-6000:]): fired.add(m['event']); event(m['event'])
    for w in sc.get('watch', []):
        for p in glob.glob(w["glob"], recursive=True, include_hidden=True):
            mt = os.path.getmtime(p)
            if watched.get(p) != mt:
                watched[p] = mt; event(w['event'], path=p)

def send(b):
    os.write(fd, b.encode() if isinstance(b, str) else b)
    cast.write(json.dumps([now(), 'i', b if isinstance(b, str) else b.decode()]) + '\n')

def idle(secs):
    end = time.time() + secs
    while time.time() < end: pump(0.05); permission()

def permission():
    """a confirmation question on screen ("Do you want to ...?") is answered No (Esc): the take never approves anything"""
    global screen
    m = PROMPT.search(screen[-4000:])
    if not m: return
    time.sleep(0.6)
    while pump(0.3): pass                                   # let the question finish drawing
    qs = re.findall(r'Do you want to [^\n?]{0,200}\?', screen[-6000:]); q = qs[-1] if qs else m.group(0)
    print(f"DECLINED: {q[:100]} (the plan should not reach a confirmation; change it and re-take)", flush=True)
    event('declined', question=q)
    time.sleep(1.2); send('\x1b'); idle_wait(1.5)
    screen = ''

def idle_wait(s):
    end = time.time() + s
    while time.time() < end: pump(0.05)

def type_text(t, cps=sc.get('cps', 45)):
    for ch in t:
        send(ch); end = time.time() + 1 / cps
        while time.time() < end: pump(0.005)

def wait_idle(quiet, limit):
    """the turn is over when the terminal has been silent for `quiet` s (the spinner animates while working)"""
    end = time.time() + limit
    while time.time() < end:
        pump(0.1); permission()
        if time.time() - last_out > quiet: return True
        markers()
    return False

def strip_tail(n=3000): return screen[-n:]
def options(txt):
    """the menu rows of a dialog: [(selected, text)] from the last block of option lines; works with and without numbers
    ("\u276f 1. Yes" and "\u276f No, exit")"""
    rows_ = []
    for ln in txt.splitlines():
        m = re.match(r'^\s*(\u276f)?\s*(?:\d+\.\s*)?(\S.*?)\s*$', ln)
        if not m or not m.group(2): continue
        t = m.group(2)
        if re.match(r'^(Yes|No)\b', t): rows_.append((bool(m.group(1)), t))
    out, seen_ = [], set()                            # a redraw repeats the rows: keep the last copy of each
    for sel, t in reversed(rows_):
        if t in seen_: continue
        seen_.add(t); out.append((sel, t))
    return list(reversed(out))
STOP = []
def _stop(*a): STOP.append(1)
signal.signal(signal.SIGTERM, _stop)
try:
    deadline = t0 + sc.get('max_seconds', 1500)
    for st in sc['steps']:
        if time.time() > deadline: event('timeout'); break
        d = st['do']
        if d == 'wait_quiet': wait_idle(st.get('secs', 3), st.get('limit', 60))
        elif d == 'dialog':                                  # answer a startup dialog if it shows
            if re.search(st['match'], screen, re.I):
                event('dialog', match=st['match']); idle_wait(st.get('read', 1.0))
                if st.get('choose'):                         # pick the option by its text, not its position
                    rows_ = options(screen[-6000:])
                    want = next((i for i, (_, t) in enumerate(rows_) if re.match(re.escape(st['choose']), t, re.I) or st['choose'].lower() in t.lower()), None)
                    if want is None:
                        event('dialog_option_missing', option=st['choose'], seen=[t for _, t in rows_])
                        print(f"STOP dialog: no option '{st['choose']}' among {[t for _, t in rows_]}; the take stops (a later Enter could pick 'No, exit')", flush=True)
                        raise SystemExit('dialog option missing')
                    c0 = next((i for i, (sel, _) in enumerate(rows_) if sel), 0)
                    for _ in range(abs(want - c0)): send('\x1b[B' if want > c0 else '\x1b[A'); idle_wait(0.35)
                    mark = len(screen); send('\r'); idle_wait(1.2); after = screen[mark:]
                    if re.search(st['match'], after, re.I) and re.search(r'No, exit', after):
                        event('dialog_still_open'); print('STOP dialog: still on screen after choosing; the take stops', flush=True)
                        raise SystemExit('dialog still open')
                else:
                    for k in st['keys'].split('|'): send(k.encode().decode('unicode_escape')); idle_wait(0.5)
                idle_wait(2); screen = ''
        elif d == 'type':
            if st.get('event'): event(st['event'] + '_start')
            if st.get('paste'):                       # narration says "paste": the text lands at once (bracketed paste),
                send('\x1b[200~' + st['text'] + '\x1b[201~')   # like Cmd+V; typing it reads as a different action
            else:
                type_text(st['text'], st.get('cps', sc.get('cps', 45)))
            if st.get('event'): event(st['event'])
        elif d == 'key': time.sleep(st.get('pause', 0.5)); send(st['keys'].encode().decode('unicode_escape'))
        elif d == 'choose':                                  # answer a multiple-choice menu by its option text
            box = screen[screen.rfind('Enter to select') - 4000:] if 'Enter to select' in screen[-6000:] else ''
            m = re.search(r'(\d+)\.\s*' + st['option'], box)
            if m:
                event(st.get('event', 'choice'), option=st['option']); idle_wait(st.get('read', 2.0))
                for _ in range(int(m.group(1)) - 1): send('\x1b[B'); idle_wait(0.35)
                idle_wait(0.6); send('\r'); screen = ''
                ok = wait_idle(st.get('quiet', 8), st.get('limit', 600)); event(st.get('event', 'choice') + '_turn_done', ok=ok)
        elif d == 'checkpoint': screen = ''
        elif d == 'wait_idle':
            ok = wait_idle(st.get('quiet', 6), st.get('limit', 900)); event(st.get('event', 'idle'), ok=ok)
        elif d == 'sleep': idle_wait(st['secs'])
        elif d == 'exit':
            send('\x03'); idle_wait(0.8); send('\x03'); idle_wait(3); event('exit_sent')
except SystemExit as e: event('stopped', why=str(e))
finally:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try: os.kill(pid, sig)
        except ProcessLookupError: break
        for _ in range(20):
            if os.waitpid(pid, os.WNOHANG)[0]: break
            time.sleep(0.1)
        else: continue
        break
    event('session_closed'); cast.close(); txt.close(); evf.close()
