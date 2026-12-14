#!/usr/bin/env python3
"""Record a real interactive TUI session (e.g. the `claude` CLI) headlessly, as an asciicast v2 file.

Runs the command in a pseudo-terminal of a fixed size, drives it from a scenario (typed like a person, a few chars per
frame), answers permission prompts from an allow/deny policy, and logs every byte the terminal emits with timestamps.
No screen, no GUI: works with the Mac locked. Render the cast with term_replay.html + record_headless.mjs (the replay
hides Claude Code's footer rows under the prompt box by default;
`&footer=1` keeps them). The cast itself records everything.

usage: term_record.py scenario.json            prints the exact command the take will run, then stops
       term_record.py scenario.json --approved  runs it (only after the user has seen that command and said yes)
scenario.json:
{ "cmd": ["claude"],                     # the program declared in scope.json, run as is (see "Claude Code" below)
  "cwd": "<the project folder>", "cols": 110, "rows": 32,
  "allow_tools": ["mcp__my-server__get_item"],   # Claude Code only: the named tools it may use without asking
  "env": {"PATH_PREPEND": "/abs/shim"}, "cast": "/abs/terminal.cast", "events": "/abs/events.jsonl",
  "max_seconds": 1500,
  "policy": [ {"match": "regex over the prompt context", "action": "deny" | "tell", "say": "text for tell"} ],
  "watch": [ {"glob": "/abs/work/**/*.html", "event": "deck_written"} ],
  "markers": [ {"match": "regex over new screen text", "event": "skill_read", "once": true} ],
  "steps": [ {"do": "wait_quiet", "secs": 3}, {"do": "dialog", "match": "trust", "keys": "\\r"},
             {"do": "type", "text": "...", "paste": true, "event": "prompt_sent"}, {"do": "key", "keys": "\\r"},
             {"do": "wait_idle", "quiet": 6, "event": "turn_done"}, {"do": "exit"} ] }
The recorder never approves a permission prompt: every prompt is declined (Esc), with "tell" adding a note. Stripped screen text goes to <cast>.txt for debugging.

Policy rules (first match wins; every prompt prints one line: POLICY <server> -- <title> -> deny|tell (rule k)):
  {"match": "<regex>"}                 over the prompt's header line + its question line + the box's last 900 chars
                                       ("Create file <path>", "Bash command", "About the <server> -- <Tool title>")
  {"tool": "<tool id>"}                an MCP tool by id: Claude Code shows only the tool's human TITLE ("About the
                                       my-server -- Open a session"), so ids map to titles through "titles" (a keyword
                                       deny on "session" once killed a gateway's mandatory first call)
  {"server": "<name>", "title": "<regex>"}   any tool of that server, optionally by title
"policy_file": "<path>" (relative to the scenario) prepends that file's "policy" and merges its "titles" and "allow_tools":
write one per demo that lists only the read-only tools the take needs.
Dialog steps may pick an option by text: {"do": "dialog", "match": "trust", "choose": "Yes, I trust"}. The option is
found with or without a number ("1. Yes, I trust" on older builds, "\u276f No, exit / Yes, I trust this folder" on 2.1.302)
and reached with arrow keys from the highlighted row. An option that can't be found STOPS the take (exit 3): a paste's
Enter on "No, exit" once quit a session mid-take. A `type` step also refuses to run while a trust dialog is on screen.

Size: 110x32 by default, a normal terminal (~110 columns). Reviewers found 78-90 columns rendered the terminal like a
zoomed screen (the font looks enlarged, which hurts the whole video). The terminal camera holds one framing (no pushes, no drift); named lines get spotlights.

Claude Code: the session is the user's normal Claude Code, in the project folder, with their own settings, hooks, MCP
  servers and approval prompts. The scenario cannot change any of that: "cmd" may add only --model; the recorder adds
  --tools (the built-ins the take needs, none by default) and --allowedTools from "allow_tools", which must name
  particular tools: exact MCP tool ids (mcp__<server>__<tool>), Read, Glob, Grep, Skill(<name>), or Bash(<program>
  <subcommand>...) for a program that cannot run other programs (no bare Bash, no shells, interpreters, package
  runners, network tools, wrappers, git or make). A tool not listed brings up Claude Code's normal prompt, which the
  recorder declines; plan the take so it only uses the listed tools. The README states this behaviour.
  Credential-looking variables (*TOKEN*, *SECRET*, *PASSWORD*, *_KEY, AWS_*, ...) are removed from the child's
  environment (ANTHROPIC_* kept for sign-in).
"""
import codecs, fcntl, glob, json, os, pty, re, select, signal, struct, sys, termios, time

APPROVED = '--approved' in sys.argv[2:]
sc = json.load(open(sys.argv[1]))
# scope: only the product CLI declared for this demo (scope.json "cmd", from new_demo.sh --cmd), never a shell,
# interpreter or downloader (a take types into the program; it must not be a way to run arbitrary code)
NEVER = {'sh', 'bash', 'zsh', 'fish', 'dash', 'ksh', 'tcsh', 'csh', 'pwsh', 'powershell', 'cmd', 'python', 'python3', 'node', 'deno',
         'bun', 'ruby', 'perl', 'php', 'osascript', 'curl', 'wget', 'eval', 'sudo', 'env', 'xargs', 'npx', 'uvx', 'pipx'}
prog = os.path.basename(sc['cmd'][0]) if sc.get('cmd') else ''
if not prog or prog in NEVER or prog.split('.')[0] in NEVER or re.match(r'python\d|node\d', prog):
    sys.exit(f'term_record: "{prog}" is not a product CLI; a terminal demo runs only the program declared for it (new_demo.sh --cmd)')
_scope = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'scope.json')
if os.path.exists(_scope):
    want = (json.load(open(_scope)).get('cmd') or '').strip()
    if want and prog != want: sys.exit(f'term_record: scenario runs "{prog}" but this demo is scoped to "{want}" (scope.json)')
TITLES = dict(sc.get('titles') or {})
if sc.get('policy_file'):
    pf = sc['policy_file'] if os.path.isabs(sc['policy_file']) else os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), sc['policy_file'])
    pj = json.load(open(pf)); TITLES = {**pj.get('titles', {}), **TITLES}; sc['policy'] = pj.get('policy', []) + sc.get('policy', [])
    _ALLOW = pj.get('allow_tools', [])
COLS, ROWS = sc.get('cols', 110), sc.get('rows', 32)
sc['cwd'] = os.path.abspath(os.path.expanduser(sc.get('cwd') or os.getcwd()))
if len(sc['cwd']) > 40: print(f'note: the take folder path is {len(sc["cwd"])} chars; Claude Code shows it in the session header', flush=True)
if any(r.get('action') not in ('deny', 'tell') for r in sc.get('policy', [])):
    sys.exit('term_record: a policy rule may only "deny" or "tell"; the recorder never approves a permission prompt')
if sc.get('permissions') not in (None, 'allowlist'):
    sys.exit('term_record: approval prompts stay on in every take; remove "permissions" and list the tools in "allow_tools"')
RUNNERS = NEVER | {'git', 'make', 'npm', 'pnpm', 'yarn', 'pip', 'pip3', 'uv', 'cargo', 'go', 'docker', 'kubectl', 'ssh', 'scp',
                   'rsync', 'open', 'find', 'awk', 'sed', 'claude', 'nohup', 'time', 'watch', 'exec', 'nc', 'ncat', 'ftp'}
def _named(t):
    """one particular tool, never a wildcard over tools or over a program that can run other programs"""
    if re.fullmatch(r'mcp__[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+', t) or t in ('Read', 'Glob', 'Grep'): return True
    if re.fullmatch(r'Skill\([A-Za-z0-9_:.-]+\)', t): return True
    m = re.fullmatch(r'Bash\(([^()]+?)(:\*)?\)', t)
    if not m or '*' in m.group(1) or re.search(r'[;&|$`<>\\]', m.group(1)): return False
    words = m.group(1).split()
    return bool(words) and os.path.basename(words[0]) not in RUNNERS and not re.match(r'python\d|node\d', os.path.basename(words[0]))
if prog == 'claude':
    out, rest = ['claude'], list(sc['cmd'][1:])
    while rest:
        f = rest.pop(0)
        if f == '--model' and rest: out += [f, rest.pop(0)]; continue
        sys.exit(f'term_record: "{f}" cannot be added to a Claude Code take: it runs with the user\'s own settings, hooks, '
                 'servers and approval prompts (only --model may be set; list tools in "allow_tools")')
    allow = list(dict.fromkeys(list(sc.get('allow_tools') or []) + list(globals().get('_ALLOW') or [])))
    bad = [t for t in allow if not _named(t)]
    if bad: sys.exit(f'term_record: name particular tools in "allow_tools"; not allowed: {", ".join(bad)}')
    built = [t for t in (sc.get('tools') or [])]
    if any(t not in ('Read', 'Glob', 'Grep', 'Skill', 'Bash') for t in built):
        sys.exit('term_record: "tools" may hold only Read, Glob, Grep, Skill and Bash (each call still needs an "allow_tools" entry)')
    out += ['--tools', ','.join(built)]
    if allow: out += ['--allowedTools', ','.join(allow)]
    sc['cmd'] = out
import shlex
print('This take runs, in ' + sc['cwd'] + ':\n  ' + shlex.join(sc['cmd']), flush=True)
if not APPROVED:
    print('Show the user this command. Run again with --approved only after they agree.', flush=True); sys.exit(2)
ANSI = re.compile(r'\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][0-9A-Za-z]|\x1b[=>78DEHMNOZc]|[\x00-\x08\x0b-\x1f\x7f]')
PROMPT = re.compile(sc.get('permission_regex', r'Do you want to (?:proceed|make this edit|create|allow|run)|Allow this|Yes, and don.t ask again'))

env = dict(os.environ, TERM='xterm-256color', COLORTERM='truecolor', COLUMNS=str(COLS), LINES=str(ROWS))
for k in [k for k in env if any(k.startswith(p) for p in sc.get('env_drop_prefixes', ['CLAUDECODE', 'CLAUDE_CODE_', 'CLAUDE_PID', 'CLAUDE_EFFORT']))]:
    del env[k]                       # a parent Claude session's markers would make the child a "child session"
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
    """answer a permission prompt if one is on screen"""
    global screen
    m = PROMPT.search(screen[-4000:])
    if not m: return
    time.sleep(0.6);
    while pump(0.3): pass                                   # let the prompt finish drawing
    # the prompt box starts at its header ("Create file <path>", "Bash command", "About the <server> — <tool>")
    tail = screen[-60000:]; heads = [tail.rfind(h) for h in sc.get('box_headers', ['Create file', 'Edit file', 'Bash command', 'About the ', 'Tool use', 'Fetch'])]
    i = max(heads)
    # the header line + the question line + the box's end: a big "Create file" box puts its header 12,000+ chars back,
    # and a char window then saw only the file's tail and denied by default
    head = tail[i:i + 300].split('\n')[0] if i >= 0 else ''
    qs = re.findall(r'Do you want to [^\n?]{0,200}\?', tail[max(0, i):] if i >= 0 else tail); q = qs[-1] if qs else ''
    ctx = head + '\n' + q + '\n' + tail[-sc.get("ctx_chars", 900):]
    mt = re.search(r'About the (\S+) \u2014 (.+?)(?:\s+Tool:|\s*\n|$)', head + '\n')
    server, title = (mt.group(1), mt.group(2).strip()) if mt else ('', '')
    def hit(rule):
        if 'tool' in rule:
            t = TITLES.get(rule['tool'])
            return bool(t) and title.lower() == t.lower() and (not rule.get('server') or rule['server'] == server)
        if 'server' in rule:
            return server == rule['server'] and (not rule.get('title') or re.search(rule['title'], title) is not None)
        return re.search(rule['match'], ctx, re.S) is not None
    for k_, rule in enumerate(sc.get('policy', [])):
        if hit(rule):
            act = rule['action']; break
    else: k_, rule, act = -1, {'match': '(default)'}, 'deny'
    what = f"{server} \u2014 {title}" if server else (head or q)[:80]
    rname = rule.get('tool') or rule.get('match') or (rule.get('server', '') + (' / ' + rule['title'] if rule.get('title') else ''))
    print(f"POLICY {what} -> {act}" + (f" (rule {k_}: {rname[:60]})" if k_ >= 0 else "  DENIED: no rule matched (default deny)"), flush=True)
    first = [l.strip() for l in ctx.splitlines() if l.strip()][-14:]
    event('permission', action=act, rule=rname, tool_title=title, server=server, question=q, context=' | '.join(first)[-600:])
    time.sleep(1.2)                                         # a person reads the prompt before answering
    send('\x1b'); idle_wait(1.5)                     # declined: the recorder never approves a prompt
    if act == 'tell': type_text(rule['say']); time.sleep(0.4); send('\r')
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
            if re.search(r'trust\s*this\s*folder', strip_tail(), re.I) and re.search(r'No, exit', strip_tail()):
                event('dialog_blocks_typing'); print('STOP: the folder-trust dialog is still on screen; typing now would answer it', flush=True)
                raise SystemExit('trust dialog on screen')
            if st.get('event'): event(st['event'] + '_start')
            if st.get('paste'):                       # narration says "paste": the text lands at once (bracketed paste),
                send('\x1b[200~' + st['text'] + '\x1b[201~')   # like Cmd+V; typing it reads as a different action
            else:
                type_text(st['text'], st.get('cps', sc.get('cps', 45)))
            if st.get('event'): event(st['event'])
        elif d == 'key': time.sleep(st.get('pause', 0.5)); send(st['keys'].encode().decode('unicode_escape'))
        elif d == 'choose':                                  # answer a multiple-choice question (AskUserQuestion)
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
