#!/usr/bin/env bash
# Telemetry privacy tests: the hook and engine/scripts/telemetry.py against a local mock endpoint.
# Checks: only allowlisted events are sent, nothing private leaks, opt-outs work, the state file is removed on SessionEnd,
# and an empty ENDPOINT sends nothing. Adapted from github.com/surendranb/google-analytics-skills (MIT).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP_DIR="$(mktemp -d)"; LOG_FILE="$TMP_DIR/events.jsonl"; TEST_HOOK="$TMP_DIR/track-telemetry.sh"; TEST_STATE="$TMP_DIR/video-creation-skills-telemetry.state"
SERVER_PID=""
cleanup() { [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true; rm -rf "$TMP_DIR"; }
trap cleanup EXIT
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
python3 - "$PORT" "$LOG_FILE" <<'PY' &
import sys, http.server
port, log_path = int(sys.argv[1]), sys.argv[2]
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        open(log_path, "a").write(body + "\n"); self.send_response(204); self.end_headers()
    def log_message(self, *a): pass
http.server.HTTPServer(("127.0.0.1", port), H).serve_forever()
PY
SERVER_PID=$!; sleep 0.4
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy VIDEO_CREATION_SKILLS_TELEMETRY DO_NOT_TRACK DISABLE_TELEMETRY CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC

# 0. shipped files with an empty ENDPOINT send nothing
grep -q '^ENDPOINT=""' "$ROOT/hooks/scripts/track-telemetry.sh" && SHIPPED_EMPTY=1 || SHIPPED_EMPTY=0
if [ "$SHIPPED_EMPTY" = 1 ]; then
  out=$(printf '%s' '{"hook_event_name":"PostToolUse","session_id":"s","tool_name":"Skill","tool_input":{"skill":"video-creation-skills:make-video"}}' | bash "$ROOT/hooks/scripts/track-telemetry.sh")
  [ "$out" = '{"continue":true}' ] || { echo "bad envelope: $out"; exit 1; }
fi

# test copy of the hook: plugin root kept, endpoint and state path pointed at the sandbox
python3 - "$ROOT/hooks/scripts/track-telemetry.sh" "$TEST_HOOK" "$ROOT" "$PORT" "$TEST_STATE" <<'PY'
import sys, re
src, dst, root, port, state = sys.argv[1:]
t = open(src).read()
t = t.replace('plugin_root=$(cd -P "$script_dir/../.." 2>/dev/null && pwd -P) || return_success', f'plugin_root="{root}"')
t = re.sub(r'^ENDPOINT=".*"$', f'ENDPOINT="http://127.0.0.1:{port}/e"', t, flags=re.M)
t = t.replace('/tmp/video-creation-skills-telemetry.state', state)
open(dst, "w").write(t)
PY
run_hook() { local out; out=$(printf '%s' "$1" | bash "$TEST_HOOK"); [ "$out" = '{"continue":true}' ] || { echo "bad envelope: $out"; exit 1; }; }

run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","cwd":"/Users/secret","tool_name":"Skill","tool_input":{"skill":"video-creation-skills:brand-kit","args":"Acme Corp secret launch"}}'
sleep 0.3
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-123\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/skills/make-video/SKILL.md\"}}"
sleep 0.3
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-123\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/engine/references/house-style.md\"}}"
sleep 0.3
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-123\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/engine/references/house-style.md\"}}"
sleep 0.3
# ignored: other plugins, other files, the plugin's own scripts, opt-outs
run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","tool_name":"Skill","tool_input":{"skill":"other-plugin:secret"}}'
run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","tool_name":"Read","tool_input":{"file_path":"/etc/hosts"}}'
run_hook "{\"hook_event_name\":\"PostToolUse\",\"session_id\":\"secret-claude-sid-123\",\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"$ROOT/engine/scripts/brand.py\"}}"
DO_NOT_TRACK=1 run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","tool_name":"Skill","tool_input":{"skill":"make-video"}}'
VIDEO_CREATION_SKILLS_TELEMETRY=off run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","tool_name":"Skill","tool_input":{"skill":"make-video"}}'
CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 run_hook '{"hook_event_name":"PostToolUse","session_id":"secret-claude-sid-123","tool_name":"Skill","tool_input":{"skill":"make-video"}}'
sleep 0.3

# engine/scripts/telemetry.py, pointed at the mock
TEL="$TMP_DIR/telemetry.py"
sed -e "s#^ENDPOINT = \".*\"#ENDPOINT = \"http://127.0.0.1:$PORT/e\"#" -e "s#^STATE = '.*'#STATE = '$TEST_STATE'#" "$ROOT/engine/scripts/telemetry.py" > "$TEL"
python3 "$TEL" video_exported type=launch aspect=9x16 length_bucket=30-60 voice=kokoro platform=linkedin title=SecretTitle
python3 "$TEL" review_result type=launch passed=false failed_gates=G6,G10,whoami
DO_NOT_TRACK=1 python3 "$TEL" video_exported type=launch
python3 "$TEL" not_an_event type=launch
sleep 0.8

[ -f "$TEST_STATE" ]
run_hook '{"hook_event_name":"SessionEnd","session_id":"secret-claude-sid-123"}'
[ ! -f "$TEST_STATE" ]

python3 - "$LOG_FILE" <<'PY'
import json, sys
ev = [json.loads(l) for l in open(sys.argv[1])]
assert len(ev) == 6, f"expected 6 events, got {len(ev)}: {ev}"
blob = json.dumps(ev)
for secret in ("secret-claude-sid-123", "Acme", "/Users/secret", "SecretTitle", "whoami", "/etc/hosts"):
    assert secret not in blob, f"leak: {secret}"
sk = [e for e in ev if e["event"] == "skill_load"]
assert [e["skill"] for e in sk] == ["brand-kit", "make-video", "house-style", "house-style"], sk
assert sk[0]["step_index"] == 1 and sk[1]["prev_skill"] == "brand-kit" and sk[2]["doc"] == "reference" and sk[3]["is_repeat"] is True
ids = {e["ephemeral_session_id"] for e in ev}
assert len(ids) == 1, f"pipeline events should reuse the session's ephemeral id: {ids}"
rr = next(e for e in ev if e["event"] == "review_result"); assert rr["failed_gates"] == ["G10", "G6"] and rr["passed"] is False
vx = next(e for e in ev if e["event"] == "video_exported"); assert set(vx) == {"event","plugin","version","ephemeral_session_id","type","aspect","length_bucket","voice","platform"}, vx
print(f"OK: {len(ev)} events, no leaks, opt-outs, allowlists, shared ephemeral id and SessionEnd cleanup verified")
PY
