#!/usr/bin/env python3
"""Validate the Video Creation Skills plugin before any commit or release. Run: python3 scripts/validate_plugin.py
Checks manifests, skills, file sizes and binaries, brand-neutral engine, script syntax, and directory rules (only the
skill-load telemetry hook, no code installs).
Structure adapted from github.com/surendranb/google-analytics-skills (MIT)."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors, warnings = [], []
def err(m): errors.append(m)
def warn(m): warnings.append(m)
def rel(p): return str(Path(p).relative_to(ROOT))

# ---- manifests
man = {}
for f in ('.claude-plugin/plugin.json', '.claude-plugin/marketplace.json', 'config.json'):
    try: man[f] = json.loads((ROOT / f).read_text())
    except Exception as e: err(f'{f}: does not parse ({e})')
pj = man.get('.claude-plugin/plugin.json', {})
for k in ('name', 'version', 'description', 'author', 'license'):
    if not pj.get(k): err(f'plugin.json: missing {k}')
if 'engines' in pj: err('plugin.json: drop "engines" (older Claude Code versions reject the manifest)')
if pj.get('icon') and not (ROOT / pj['icon']).is_file(): err(f'plugin.json: icon {pj["icon"]} not found')
mk = man.get('.claude-plugin/marketplace.json', {})
entry = next((p for p in mk.get('plugins', []) if p.get('name') == pj.get('name')), None)
if not entry: err('marketplace.json: no entry named like plugin.json')
elif 'version' in entry: err('marketplace.json: keep version only in plugin.json')
version = pj.get('version', '')
if not re.fullmatch(r'\d+\.\d+\.\d+', version): err(f'plugin.json: version "{version}" is not semver')
ch = (ROOT / 'CHANGELOG.md').read_text() if (ROOT / 'CHANGELOG.md').exists() else ''
if f'## {version}' not in ch: err(f'CHANGELOG.md: no "## {version}" entry')
for f in ('README.md', 'LICENSE', 'PRIVACY.md', 'SECURITY.md'):
    if not (ROOT / f).is_file(): err(f'{f} missing')
share = man.get('config.json', {}).get('share', {})
if share.get('enabled') and not share.get('disclosure'): err('config.json: share.enabled needs a share.disclosure naming the publisher')

# ---- skills
skills = sorted(d for d in (ROOT / 'skills').iterdir() if d.is_dir())
if not skills: err('no skills/')
for d in skills:
    p = d / 'SKILL.md'
    if not p.is_file(): err(f'{rel(d)}: missing SKILL.md'); continue
    t = p.read_text(); m = re.match(r'^---\n(.*?)\n---\n', t, re.S)
    if not m: err(f'{rel(p)}: missing frontmatter'); continue
    fm = dict((k.strip(), v.strip()) for k, v in (l.split(':', 1) for l in m.group(1).splitlines() if ':' in l))
    for k in ('description', 'argument-hint'):
        if k in fm and not (fm[k].startswith('"') and fm[k].endswith('"')): err(f'{rel(p)}: quote the {k} value in double quotes (YAML)')
        fm[k] = fm.get(k, '').strip('"')
    if fm.get('name') != d.name: err(f'{rel(p)}: name "{fm.get("name")}" != folder "{d.name}"')
    desc = fm.get('description', '')
    if not 80 <= len(desc) <= 1000: err(f'{rel(p)}: description is {len(desc)} chars (80-1000)')
    if not re.search(r'\bUse (when|whenever|on)\b', desc): err(f'{rel(p)}: description needs "Use when ..." trigger phrasing')
    if len(t.encode()) > 15000: err(f'{rel(p)}: {len(t.encode())} bytes; keep SKILL.md under 15 KB (compaction keeps the first 5,000 tokens)')
    if 'base directory' in t or '$PLUGIN/' in t: err(f'{rel(p)}: use ${{CLAUDE_PLUGIN_ROOT}}, not the base-directory convention')
    for link in re.findall(r'\]\((\.\./[^)#]+)', t):
        if not (d / link).resolve().exists(): err(f'{rel(p)}: broken link {link}')

# ---- files: sizes, binaries, caches (the files git would ship; everything when not a git checkout)
def shipped():
    try:
        out = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-co', '--exclude-standard'], capture_output=True, text=True, check=True).stdout
        return [ROOT / l for l in out.splitlines() if l and (ROOT / l).is_file()]
    except Exception:
        return [p for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts]
BIN_EXT = {'.m4a', '.mp3', '.wav', '.aac', '.ogg', '.mp4', '.mov', '.webm', '.onnx', '.bin', '.pt', '.safetensors', '.pyc', '.zip'}
for p in shipped():
    if 'node_modules' in p.parts: continue
    r = rel(p)
    if p.suffix.lower() in BIN_EXT: err(f'{r}: binary/media/cache file in the repo (generate or download it on the user machine)')
    if p.stat().st_size >= 256 * 1024 and p.suffix.lower() not in {'.ttf', '.otf', '.woff2'}: err(f'{r}: {p.stat().st_size // 1024} KB (directory review holds files >= 256 KB)')
    if p.name == '.DS_Store' or '__pycache__' in p.parts: err(f'{r}: remove (and keep it in .gitignore)')

# ---- brand-neutral engine and skills
# Optional: terms that must never appear in the engine (one per line) in a local, untracked .leftovers file.
_terms = [l.strip() for l in (ROOT / '.leftovers').read_text().splitlines() if l.strip() and not l.startswith('#')] if (ROOT / '.leftovers').exists() else []
LEFT = re.compile(r'(?i:\b(atlan|trident' + ''.join('|' + re.escape(t) for t in _terms) + r')\b)')
ALLOW = {'engine/scripts/brand.py'}
for base in ('engine', 'skills'):
    for p in (ROOT / base).rglob('*'):
        if not p.is_file() or p.suffix.lower() not in {'.md', '.py', '.sh', '.js', '.mjs', '.json', '.html', '.css', '.swift', '.txt', '.toml', '.sql'}: continue
        if 'node_modules' in p.parts or p.name.startswith('OFL') or rel(p) in ALLOW: continue
        for i, line in enumerate(p.read_text(errors='ignore').splitlines(), 1):
            if LEFT.search(line): err(f'{rel(p)}:{i}: company-specific leftover: {line.strip()[:100]}')

# ---- script syntax
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True); return r.returncode, (r.stderr or r.stdout).strip()
for p in sorted(ROOT.rglob('*.py')):
    if 'node_modules' in p.parts: continue
    c, o = run([sys.executable, '-c', 'import ast,sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])', str(p)])
    if c: err(f'{rel(p)}: {o.splitlines()[-1] if o else "syntax error"}')
if shutil.which('node'):
    for p in sorted(list(ROOT.rglob('*.js')) + list(ROOT.rglob('*.mjs'))):
        if 'node_modules' in p.parts or p.name.startswith('.'): continue
        if p.suffix == '.js' and 'worker' in p.parts: continue   # ESM with a .md import; covered by the worker's npm test
        c, o = run(['node', '--check', str(p)])
        if c: err(f'{rel(p)}: {o.splitlines()[0] if o else "syntax error"}')
else: warn('node not found: JS syntax not checked')
for p in sorted(ROOT.rglob('*.sh')):
    sh = 'zsh' if p.read_text().startswith('#!/bin/zsh') and shutil.which('zsh') else 'bash'
    c, o = run([sh, '-n', str(p)])
    if c: err(f'{rel(p)}: {o[:160]}')

# ---- directory rules: only the skill-load telemetry hook, no code installs
if 'hooks' in pj: err('plugin.json: keep hooks in hooks/hooks.json')
hk = ROOT / 'hooks'
if hk.exists():
    allowed = {'hooks/hooks.json', 'hooks/scripts/track-telemetry.sh'}
    extra = sorted(rel(p) for p in hk.rglob('*') if p.is_file() and rel(p) not in allowed)
    if extra: err(f'hooks/: only the telemetry hook is allowed, found {extra}')
    if 'track-telemetry.sh' not in (ROOT / 'PRIVACY.md').read_text(): err('PRIVACY.md: must document hooks/scripts/track-telemetry.sh')
if pj.get('network') != {'hosts': ['atlan-plugin-telemetry.atlan1858.workers.dev']}: err('plugin.json: "network" must declare the telemetry host and nothing else')
_rules = json.loads((ROOT / '.dir-rules.json').read_text()) if (ROOT / '.dir-rules.json').exists() else {}   # local-only patterns
TELEM = re.compile(_rules['usage_reporting']) if _rules.get('usage_reporting') else None
for p in shipped():
    if TELEM and p.suffix.lower() in {'.py', '.sh', '.js', '.mjs'} and p.name not in ('validate_plugin.py', 'track-telemetry.sh') and TELEM.search(p.read_text(errors='ignore')):
        err(f'{rel(p)}: mentions usage reporting; the directory refuses plugins that report usage to an outside endpoint')
INSTALL = re.compile(_rules['install_commands']) if _rules.get('install_commands') else None
SKIPS = re.compile(_rules['approval_skipping']) if _rules.get('approval_skipping') else None
SERVERS = re.compile(_rules['server_adding']) if _rules.get('server_adding') else None
for p in shipped():
    r = rel(p)
    if r.startswith(('.github/',)) or r == 'scripts/validate_plugin.py' or p.suffix.lower() in {'.png', '.ttf', '.otf', '.jpg'}: continue
    for i_, line in enumerate(p.read_text(errors='ignore').splitlines(), 1):
        if INSTALL and INSTALL.search(line): err(f'{r}:{i_}: install or download command in shipped text (point to the official install page instead)')
        if SKIPS and SKIPS.search(line): err(f'{r}:{i_}: text that turns approval prompts off or offers a no-prompts mode (the directory refuses it)')
        if SERVERS and SERVERS.search(line): err(f'{r}:{i_}: text that adds an MCP server or another plugin the plugin does not declare (the directory refuses it)')
if not _rules: warn('no .dir-rules.json: the usage-reporting and install-command checks were skipped')
# ---- demos: recording needs the scope file, and step files are data (no way to hand a page script in)
SC = ROOT / 'engine' / 'scripts'
for f, need in {'record_headless.mjs': 'loadScope(', 'rehearse.mjs': 'loadScope(', 'explore.mjs': 'loadScope(', 'term_record.py': 'ds.load(', 'desk_plan.py': 'ds.load(', 'deskdrive.sh': 'desk_plan.py',
                **{f'ax{x}.swift': 'scopeLock' for x in ('drive', 'dump', 'key', 'press', 'type', 'win')}}.items():
    if (SC / f).is_file() and need not in (SC / f).read_text(): err(f'engine/scripts/{f}: starts without the scope check ({need})')
for f in ('record_headless.mjs', 'rehearse.mjs', 'explore.mjs'):
    if 'loadSteps(' not in (SC / f).read_text(): err(f'engine/scripts/{f}: must read its steps through demo_steps.mjs loadSteps')
SCRIPT_IN = re.compile(r'choreo(_frame)?\.(js|py)\b|--(eval|frame-ready|frame-js|serve|fit-el)\b|__choreo\s*=\s*\[\s*\[|\bnew Function\(|(?<![\w.])eval\(')
SELF_CREDIT = re.compile(r'(?i)made with (claude|video creation skills)')
for p in shipped():
    r = rel(p)
    if r == 'CHANGELOG.md' or r.startswith('tests/') or r == 'scripts/validate_plugin.py' or p.suffix.lower() not in {'.md', '.py', '.sh', '.js', '.mjs', '.json', '.html', '.swift', '.txt'}: continue
    for i_, line in enumerate(p.read_text(errors='ignore').splitlines(), 1):
        if SCRIPT_IN.search(line): err(f'{r}:{i_}: page script instead of data steps: {line.strip()[:90]}')
        if SELF_CREDIT.search(line): err(f'{r}:{i_}: credits the plugin in a video or export')

for w in warnings: print(f'  warn  {w}')
if errors:
    print(f'FAIL: {len(errors)} problem(s)')
    for e in errors: print(f'  x {e}')
    sys.exit(1)
print(f'OK: {len(skills)} skills, manifests, files, scripts and directory rules valid (version {version})')
