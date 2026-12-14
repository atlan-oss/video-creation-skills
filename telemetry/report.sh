#!/usr/bin/env bash
# Print Video Creation Skills adoption reports from Workers Analytics Engine.
# usage: CF_ACCOUNT_ID=<id> CF_API_TOKEN=<token with Account Analytics: Read> telemetry/report.sh [query-name ...]
# Query names are the "-- name:" lines in telemetry/queries.sql (default: all). The token is read from the environment and
# never printed.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${CF_ACCOUNT_ID:?set CF_ACCOUNT_ID}"; : "${CF_API_TOKEN:?set CF_API_TOKEN (Account Analytics: Read)}"
python3 - "$HERE/queries.sql" "$@" <<'PY'
import json, os, re, sys, urllib.request
src, want = open(sys.argv[1]).read(), set(sys.argv[2:])
blocks = re.findall(r'-- name: (\w+)[^\n]*\n((?:(?!-- name:).)*?;)', src, re.S)
url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/analytics_engine/sql"
for name, sql in blocks:
    if want and name not in want: continue
    body = '\n'.join(l for l in sql.splitlines() if not l.strip().startswith('--')).strip().rstrip(';') + ' FORMAT JSON'
    req = urllib.request.Request(url, data=body.encode(), headers={'Authorization': 'Bearer ' + os.environ['CF_API_TOKEN']})
    try: data = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e: print(f'== {name}: failed ({e.__class__.__name__})'); continue
    rows = data.get('data', []); cols = [m['name'] for m in data.get('meta', [])]
    print(f'== {name} ({len(rows)} rows)')
    if rows:
        w = {c: max(len(c), *(len(str(r.get(c, ''))) for r in rows)) for c in cols}
        print('  '.join(c.ljust(w[c]) for c in cols))
        for r in rows: print('  '.join(str(r.get(c, '')).ljust(w[c]) for c in cols))
    print()
PY
