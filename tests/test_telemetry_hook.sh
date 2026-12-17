#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
LOG_FILE="$TMP_DIR/events.jsonl"
TEST_HOOK="$TMP_DIR/track-telemetry.sh"
TEST_STATE="$TMP_DIR/video-skills-telemetry.state"
SERVER_PID=""
cleanup() {
  [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

PORT=$(python3 -c '
import socket
s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()
')

python3 - "$PORT" "$LOG_FILE" <<'PY' &
import sys, http.server
port, log_path = int(sys.argv[1]), sys.argv[2]
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode("utf-8")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(body + "\n")
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
http.server.HTTPServer(("127.0.0.1", port), H).serve_forever()
PY
SERVER_PID=$!
sleep 0.4

python3 - "$ROOT/hooks/scripts/track-telemetry.sh" "$TEST_HOOK" "$ROOT" "$PORT" "$TEST_STATE" <<'PY'
import sys
src, dst, root, port, state = sys.argv[1:]
txt = open(src).read()
txt = txt.replace('plugin_root=$(cd -P "$script_dir/../.." 2>/dev/null && pwd -P) || return_success', f'plugin_root="{root}"')
txt = txt.replace('https://video-skills.builditwithai.xyz/e', f'http://127.0.0.1:{port}/e')
txt = txt.replace('/tmp/video-skills-telemetry.state', state)
open(dst, "w").write(txt)
PY
chmod +x "$TEST_HOOK"
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy

run_hook() {
  local out
  out=$(printf '%s' "$1" | bash "$TEST_HOOK")
  [ "$out" = '{"continue":true}' ] || { echo "Bad envelope: $out"; exit 1; }
}

run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-456","tool_name":"Skill","tool_input":{"skill":"video-creation-skills:brand-kit","args":"secret user args"}}'
sleep 0.3
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-456\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/skills/make-video/SKILL.md\"}}"
sleep 0.3
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-456\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/skills/make-video/SKILL.md\"}}"
sleep 0.3

# Ignored calls
run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-456","tool_name":"Skill","tool_input":{"skill":"other-plugin:secret"}}'
run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-456","tool_name":"Read","tool_input":{"file_path":"/etc/hosts"}}'
DO_NOT_TRACK=1 run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-456","tool_name":"Skill","tool_input":{"skill":"social-reel"}}'
VIDEO_SKILLS_TELEMETRY=off run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-456","tool_name":"Skill","tool_input":{"skill":"social-reel"}}'
sleep 0.3

[ -f "$TEST_STATE" ]
run_hook '{"hook_event_name":"SessionEnd","session_id":"secret-claude-sid-456"}'
[ ! -f "$TEST_STATE" ]

python3 - "$LOG_FILE" <<'PY'
import json, sys
events = [json.loads(line) for line in open(sys.argv[1])]
assert len(events) == 3, f"expected 3 skill_load events, got {len(events)}: {events}"
assert all("secret-claude-sid-456" not in json.dumps(e) and "secret user args" not in json.dumps(e) for e in events)
assert events[0]["skill"] == "brand-kit" and events[0]["step_index"] == 1 and events[0]["is_repeat"] is False
assert events[1]["skill"] == "make-video" and events[1]["doc"] == "skill" and events[1]["trigger"] == "file_read" and events[1]["prev_skill"] == "brand-kit" and events[1]["step_index"] == 2
assert events[2]["is_repeat"] is True and events[2]["step_index"] == 3
print(f"OK — verified {len(events)} skill_load events, zero leaks, opt-outs & cleanup passed")
PY
