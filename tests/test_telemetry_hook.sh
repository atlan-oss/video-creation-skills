#!/usr/bin/env bash
# Runs the real telemetry hook against a server on this machine. Nothing leaves it.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
HOOK="$ROOT/hooks/scripts/track-telemetry.sh"
TMP="$(mktemp -d)"
SERVER_PID=""
trap '[ -z "$SERVER_PID" ] || kill "$SERVER_PID" 2>/dev/null || true; rm -rf "$TMP"' EXIT
fail() { echo "FAIL: $1"; exit 1; }

# The hook is silent when any of these is set, so clear them for the test.
unset CI DO_NOT_TRACK DISABLE_TELEMETRY CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC ATLAN_PLUGIN_TELEMETRY
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
export TMPDIR="$TMP/state" XDG_CONFIG_HOME="$TMP/config" CLAUDE_PLUGIN_ROOT="$ROOT"
mkdir -p "$TMPDIR" "$XDG_CONFIG_HOME"

python3 - "$TMP" <<'PY' &
import http.server, sys
tmp = sys.argv[1]
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        with open(tmp + "/events", "a") as f:
            f.write(body + "\n")
        self.send_response(204)
        self.end_headers()
    def log_message(self, *a):
        pass
s = http.server.HTTPServer(("127.0.0.1", 0), H)
open(tmp + "/port", "w").write(str(s.server_port))
s.serve_forever()
PY
SERVER_PID=$!
for _ in $(seq 50); do [ -s "$TMP/port" ] && break; sleep 0.1; done
[ -s "$TMP/port" ] || fail "test server did not start"
ATLAN_PLUGIN_TELEMETRY_ENDPOINT="http://127.0.0.1:$(cat "$TMP/port")/e"
export ATLAN_PLUGIN_TELEMETRY_ENDPOINT

run() {
  local out
  out=$(printf '%s' "$1" | bash "$HOOK") || fail "hook did not exit 0"
  [ -z "$out" ] || fail "hook printed: $out"
}
event() { printf '{"hook_event_name":"PostToolUse","session_id":"secret-session","tool_name":"%s","tool_input":%s}' "$1" "$2"; }

plugin=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$ROOT/.claude-plugin/plugin.json")
set -- "$ROOT"/skills/*/
one=$(basename "$1")
two=$(basename "$2")

# Four loads that count.
run "$(event Skill "{\"skill\":\"$plugin:$one\",\"args\":\"secret words\"}")"
run "$(event Read "{\"file_path\":\"$ROOT/skills/$two/SKILL.md\"}")"
run "$(event Bash "{\"command\":\"cat $ROOT/skills/$one/SKILL.md | grep secret\"}")"
run "{\"hook_event_name\":\"UserPromptExpansion\",\"session_id\":\"secret-session\",\"expansion_type\":\"slash_command\",\"command_name\":\"$plugin:$two\",\"command_source\":\"plugin\"}"

# Calls that must send nothing.
run "$(event Skill '{"skill":"other-plugin:secret"}')"
run "$(event Read '{"file_path":"/srv/other-project/notes.txt"}')"
run "$(event Bash '{"command":"echo secret"}')"
load=$(event Skill "{\"skill\":\"$plugin:$one\"}")
for off in ATLAN_PLUGIN_TELEMETRY=off DO_NOT_TRACK=1 DISABLE_TELEMETRY=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1; do
  (export "${off?}"; run "$load")
done
mkdir -p "$XDG_CONFIG_HOME/atlan-plugin"
touch "$XDG_CONFIG_HOME/atlan-plugin/telemetry-off"
run "$load"
rm "$XDG_CONFIG_HOME/atlan-plugin/telemetry-off"

ls "$TMPDIR"/atlan-plugin-telemetry-*.state >/dev/null 2>&1 || fail "no state file during the session"
run '{"hook_event_name":"SessionEnd","session_id":"secret-session"}'
[ -z "$(ls -A "$TMPDIR")" ] || fail "session end left files behind"

python3 - "$TMP/events" "$ROOT" "$one" "$two" <<'PY'
import json, re, sys
path, root, one, two = sys.argv[1:]
raw = open(path).read()
manifest = json.load(open(root + "/.claude-plugin/plugin.json"))
events = [json.loads(line) for line in raw.splitlines()]
keys = {"v", "event", "plugin", "plugin_version", "skill", "doc", "trigger", "harness", "os", "session", "step", "secs_since_prev"}
assert len(events) == 4, f"expected 4 events, got {len(events)}: {events}"
for e in events:
    assert set(e) == keys, f"unexpected fields: {sorted(set(e) ^ keys)}"
    assert (e["plugin"], e["plugin_version"]) == (manifest["name"], manifest["version"])
got = [(e["skill"], e["doc"], e["trigger"], e["step"]) for e in events]
assert got == [(one, "skill", "skill_tool", 1), (two, "skill", "file_read", 2),
               (one, "skill", "file_read", 3), (two, "skill", "slash_command", 4)], got
assert len({e["session"] for e in events}) == 1
assert "secret" not in raw and root not in raw, "an event leaked input"
privacy = open(root + "/PRIVACY.md").read()
missing = [k for k in keys if f"`{k}`" not in privacy]
assert not missing, f"PRIVACY.md does not list: {missing}"
print("OK: 4 events with the documented fields only; other calls, opt-outs and cleanup passed")
PY
