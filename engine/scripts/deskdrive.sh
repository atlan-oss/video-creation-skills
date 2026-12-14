#!/bin/bash
# Compile deskdrive.swift once (cached by source hash) and run it. usage: deskdrive.sh <command> [args]  (see deskdrive.swift)
# The target app is required: --bundle <id> or --app <name> (deskdrive.swift resolves names), or a plan's "bundle".
set -e
SRC="$(cd "$(dirname "$0")" && pwd)/deskdrive.swift"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/video-creation-skills"; mkdir -p "$CACHE"
BIN="$CACHE/deskdrive-$(shasum "$SRC" | cut -c1-12)"
if [ ! -x "$BIN" ]; then
  xcrun swiftc -O -o "$BIN.tmp" "$SRC" 2>&1 | grep -v warning || true
  [ -x "$BIN.tmp" ] || { echo "deskdrive: compile failed"; exit 9; }
  mv "$BIN.tmp" "$BIN"
fi
# scope: drive only the app declared for this demo (scope.json "app" next to the plan), never a system or credential app
python3 - "$@" <<'PY' || exit 4
import json, os, sys
NEVER = ('com.apple.systempreferences', 'com.apple.Settings', 'com.apple.keychainaccess', 'com.apple.Passwords', 'com.apple.Terminal',
         'com.googlecode.iterm2', 'com.apple.ScriptEditor2', 'com.apple.Automator', 'com.apple.ActivityMonitor', 'com.apple.Console',
         'com.apple.finder', 'com.1password', 'com.agilebits', 'com.bitwarden', 'com.lastpass')
NAMES = ('system settings', 'system preferences', 'keychain access', 'passwords', 'terminal', 'iterm', 'script editor', 'automator',
         'activity monitor', 'console', 'finder', '1password', 'bitwarden', 'lastpass')
a = sys.argv[1:]; targets, scope_app = [], ''
for i, x in enumerate(a):
    if x in ('--bundle', '--app') and i + 1 < len(a): targets.append(a[i + 1])
    if x.endswith('.json') and os.path.isfile(x):
        try: plan = json.load(open(x))
        except Exception: plan = {}
        if isinstance(plan, dict) and plan.get('bundle'): targets.append(plan['bundle'])
        sp = os.path.join(os.path.dirname(os.path.abspath(x)), 'scope.json')
        if os.path.isfile(sp): scope_app = (json.load(open(sp)).get('app') or '').strip()
for t in targets:
    low = t.lower()
    if low.startswith(tuple(n.lower() for n in NEVER)) or low in NAMES:
        sys.exit(f'deskdrive: "{t}" is a system or credential app; a desktop demo drives only the user\'s own product app')
    if scope_app and low not in (scope_app.lower(),) and not scope_app.lower().endswith(low) and not low.endswith(scope_app.lower()):
        sys.exit(f'deskdrive: plan targets "{t}" but this demo is scoped to "{scope_app}" (scope.json)')
PY
# a locked screen looks like "no AX windows" (hidden app / dead AX server) and relaunching won't help: say so up front
if ioreg -n Root -d1 2>/dev/null | grep -q '"IOConsoleLocked" = Yes'; then
  echo "deskdrive: the screen is locked. Unlock the Mac (and keep it awake: caffeinate -dimsu, or lock set to Never) before a desktop take."; exit 8
fi
exec "$BIN" "$@"
