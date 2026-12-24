#!/usr/bin/env python3
"""The scope check of a desktop demo, called by deskdrive.sh before anything runs: recording is on for exactly one app
(scope.json, written by new_demo.sh --app) and the command targets that app. Prints the deskdrive arguments, one per line.

usage: desk_plan.py windows|dump|press ... [--demo <demo folder>]     (default: the current folder)
       desk_plan.py rehearse|take <steps.json> ..."""
import json, os, sys
import demo_scope as ds
NEVER = ('com.apple.systempreferences', 'com.apple.settings', 'com.apple.keychainaccess', 'com.apple.passwords', 'com.apple.terminal',
         'com.googlecode.iterm2', 'com.apple.scripteditor2', 'com.apple.automator', 'com.apple.shortcuts', 'com.apple.activitymonitor', 'com.apple.console',
         'com.apple.finder', 'com.1password', 'com.agilebits', 'com.bitwarden', 'com.lastpass')
NAMES = ('system settings', 'system preferences', 'keychain access', 'passwords', 'terminal', 'iterm', 'iterm2', 'script editor', 'automator', 'shortcuts',
         'activity monitor', 'console', 'finder', '1password', 'bitwarden', 'lastpass')
def system_app(app): return app.lower().startswith(NEVER) or app.lower() in NAMES

def main():
    a = sys.argv[1:]; cmd = a[0] if a else 'help'
    if cmd == 'help': print('help'); return
    if cmd not in ('windows', 'dump', 'press', 'rehearse', 'take'): ds.refuse(f'unknown command "{cmd}"')
    plan = a[1] if cmd in ('rehearse', 'take') and len(a) > 1 else None
    if cmd in ('rehearse', 'take') and not (plan and plan.endswith('.json') and os.path.isfile(plan)): ds.refuse(f'{cmd} needs a steps.json file')
    demo = plan or '.'
    if '--demo' in a: i = a.index('--demo'); demo = plan or (a[i + 1] if i + 1 < len(a) else '.'); del a[i:i + 2]
    app, d = ds.load(demo, 'desktop'); targets = []
    if system_app(app): ds.refuse(f'"{app}" is a system, terminal or password app; a desktop demo drives only the user\'s own product')
    for f in ('--bundle', '--app'):
        while f in a: i = a.index(f); targets.append(a[i + 1] if i + 1 < len(a) else ''); del a[i:i + 2]
    if plan:
        try: targets.append(str(json.load(open(plan)).get('bundle')))
        except (ValueError, AttributeError): ds.refuse(f'{plan} is not a valid step file')
    for t in targets:
        if t.lower() != app.lower(): ds.refuse(f'"{t}" is not the app of this demo ("{app}", {d}/scope.json)')
    print('\n'.join(a if plan else a + ['--bundle', app]))

if __name__ == '__main__': main()
