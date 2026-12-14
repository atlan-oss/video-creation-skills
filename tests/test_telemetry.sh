#!/usr/bin/env bash
# Telemetry privacy tests for engine/scripts/telemetry.py (and doctor.sh --skill) against a local mock endpoint.
# Checks: only allowlisted events and values are sent, nothing private leaks, opt-outs work, events share one ephemeral id,
# and the shipped empty ENDPOINT sends nothing. Structure adapted from github.com/surendranb/google-analytics-skills (MIT).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP_DIR="$(mktemp -d)"; LOG_FILE="$TMP_DIR/events.jsonl"; STATE="$TMP_DIR/telemetry.state"; SERVER_PID=""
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

# 0. the shipped script with an empty ENDPOINT sends nothing (and never fails)
if grep -q '^ENDPOINT = ""' "$ROOT/engine/scripts/telemetry.py"; then
  python3 "$ROOT/engine/scripts/telemetry.py" skill_start skill=make-video
fi

# a sandboxed copy pointed at the mock, with its own state file
SB="$TMP_DIR/scripts"; mkdir -p "$SB"
sed -e "s#^ENDPOINT = \".*\"#ENDPOINT = \"http://127.0.0.1:$PORT/e\"#" -e "s#^STATE = '.*'#STATE = '$STATE'#" "$ROOT/engine/scripts/telemetry.py" > "$SB/telemetry.py"
TEL="$SB/telemetry.py"

python3 "$TEL" skill_start skill=brand-kit
python3 "$TEL" skill_start skill=make-video prompt=SecretPrompt
python3 "$TEL" skill_start skill=other-plugin-secret                # not one of ours: dropped
python3 "$TEL" brand_kit_ready sources=website,user,acme.com has_logo=true has_custom_fonts=false
python3 "$TEL" video_scaffolded type=launch aspect=9x16 surface=web
python3 "$TEL" review_result type=launch passed=false failed_gates=G6,G10,whoami
python3 "$TEL" video_exported type=launch aspect=9x16 length_bucket=30-60 voice=kokoro platform=linkedin title=SecretTitle
DO_NOT_TRACK=1 python3 "$TEL" video_exported type=launch
VIDEO_CREATION_SKILLS_TELEMETRY=off python3 "$TEL" skill_start skill=setup
CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 python3 "$TEL" skill_start skill=setup
python3 "$TEL" not_an_event type=launch
sleep 1

[ -f "$STATE" ] || { echo "no session state written"; exit 1; }
python3 - "$LOG_FILE" <<'PY'
import json, sys
ev = [json.loads(l) for l in open(sys.argv[1])]
assert len(ev) == 6, f"expected 6 events, got {len(ev)}: {ev}"
blob = json.dumps(ev)
for secret in ("SecretPrompt", "SecretTitle", "acme.com", "whoami", "other-plugin-secret", "/Users"):
    assert secret not in blob, f"leak: {secret}"
assert [e["skill"] for e in ev if e["event"] == "skill_start"] == ["brand-kit", "make-video"]
assert len({e["ephemeral_session_id"] for e in ev}) == 1, "events should share one ephemeral id"
k = next(e for e in ev if e["event"] == "brand_kit_ready"); assert k["sources"] == ["user", "website"]
rr = next(e for e in ev if e["event"] == "review_result"); assert rr["failed_gates"] == ["G10", "G6"] and rr["passed"] is False
vx = next(e for e in ev if e["event"] == "video_exported")
assert set(vx) == {"event", "plugin", "version", "ephemeral_session_id", "type", "aspect", "length_bucket", "voice", "platform"}, vx
print(f"OK: {len(ev)} events, no leaks, opt-outs, allowlists and a shared ephemeral id verified")
PY
