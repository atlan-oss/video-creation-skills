#!/bin/bash
# The recording limits, end to end: nothing starts without recording turned on for one product, step files are data, and a
# recorded page cannot reach another address. The network part needs CHROME and Node 22; without them it says SKIP.
set -u
SK="$(cd "$(dirname "$0")/../engine/scripts" && pwd)"; T="$(mktemp -d)"; export PYTHONDONTWRITEBYTECODE=1 NO_PROXY=127.0.0.1,localhost
SRV=""; trap '[ -n "$SRV" ] && kill $SRV; sleep 1; rm -rf "$T" 2>/dev/null || { sleep 2; rm -rf "$T"; }' EXIT; BAD=0
ok() { echo "ok    $1"; }; no() { echo "FAIL  $1"; BAD=1; }
refused() { local n="$1" want="$2"; shift 2; local out; out=$("$@" 2>&1); local c=$?; if [ $c = 4 ] && printf '%s' "$out" | grep -qi -- "$want"; then ok "$n"; else no "$n (exit $c): $(printf '%s' "$out" | head -2)"; fi; }
new() { bash "$SK/new_demo.sh" "$@" --no-brand --no-intro > "$T/new.log" 2>&1; }
field() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])" "$1/scope.json" "$2"; }

# 1. recording is off until one product is named
new "$T/off" --surface web; [ "$(field "$T/off" recording)" = off ] && ok "no product named: recording is off" || no "recording not off"
new "$T/web" --surface web --url http://127.0.0.1:8941/start; [ "$(field "$T/web" recording) $(field "$T/web" product)" = "on http://127.0.0.1:8941" ] && ok "--url turns recording on for that address" || no "--url scope"
new "$T/two" --surface web --url http://127.0.0.1:8941 --cmd "ls" && no "two products accepted" || ok "two products in one demo are refused"
new "$T/sys" --surface desktop --app com.apple.Terminal && no "terminal app accepted" || ok "a system app is refused as a product"
mkdir -p "$T/none"; echo '{"steps": [{"t": 0, "do": "show"}]}' | tee "$T/none/steps.json" "$T/off/steps.json" > "$T/web/steps.json"
for f in "record_headless.mjs" "rehearse.mjs"; do
  refused "$f: no scope.json" "no scope.json" node "$SK/$f" http://127.0.0.1:8941/ "$T/none/steps.json" "$T/none/x.mp4"
  refused "$f: recording off" "recording is off" node "$SK/$f" http://127.0.0.1:8941/ "$T/off/steps.json" "$T/off/x.mp4"
  refused "$f: undeclared address" "outside this demo" node "$SK/$f" https://example.com/ "$T/web/steps.json" "$T/web/x.mp4"
  refused "$f: a local file" "outside this demo" node "$SK/$f" file:///etc/hostname "$T/web/steps.json" "$T/web/x.mp4"; done
refused "explore.mjs: no scope.json" "no scope.json" node "$SK/explore.mjs" http://127.0.0.1:8941/ "$T/none/p"
refused "explore.mjs: undeclared address" "outside this demo" node "$SK/explore.mjs" https://example.com/ "$T/web/p"

# 2. a step file is data: script, unknown actions, finders and keys are refused
bad() { printf '%s' "$2" > "$T/web/bad.json"; refused "steps: $1" "refused step file" node "$SK/record_headless.mjs" http://127.0.0.1:8941/ "$T/web/bad.json" "$T/web/x.mp4"; }
bad "a script pair" '{"steps": [[0, "show()"]]}'
bad "an eval action" '{"steps": [{"t": 0, "do": "eval", "js": "alert(1)"}]}'
bad "an inherited name" '{"steps": [{"t": 0, "do": "constructor"}]}'
bad "a script key on a known action" '{"steps": [{"t": 0, "do": "show", "js": "alert(1)"}]}'
bad "a function as target" '{"steps": [{"t": 0, "do": "click", "target": "() => document.body"}]}'
bad "an unknown finder" '{"steps": [{"t": 0, "do": "click", "target": {"find": "js", "text": "x"}}]}'
bad "script nested in then" '{"steps": [{"t": 0, "do": "click", "target": {"find": "btn", "text": "x"}, "then": ["alert(1)"]}]}'
bad "another page in open" '{"steps": [{"t": 0, "do": "open", "hash": "https://example.com"}]}'
echo 'window.__choreo = [];' > "$T/web/choreo.js"; refused "steps: a .js file" "script files are not accepted" node "$SK/record_headless.mjs" http://127.0.0.1:8941/ "$T/web/choreo.js" "$T/web/x.mp4"
refused "--frame-ready script flag" "no longer accepted" node "$SK/record_headless.mjs" http://127.0.0.1:8941/ "$T/web/steps.json" "$T/web/x.mp4" --frame-ready "true"

# 3. terminal: only the named tool, only data, nothing at a password prompt
mkdir -p "$T/bin"; printf '#!/bin/sh\necho "budget: March is on plan"; sleep 1\n' > "$T/bin/budgetcli"; printf '#!/bin/sh\nprintf "Password: "; stty -echo; read x; echo "got $x"; sleep 1\n' > "$T/bin/askcli"
printf '#!/bin/sh\necho hi\n' > "$T/bin/othercli"; chmod +x "$T/bin/"*; ln -s /bin/bash "$T/bin/sneaky"; export PATH="$T/bin:$PATH"
new "$T/cli" --surface cli --cmd "budgetcli status"
sc() { printf '{"cmd": %s, "cwd": "%s", "cast": "%s", "events": "src/e.jsonl", "wait_busy": 1, "steps": %s%s}' "$1" "$T" "${4:-src/t.cast}" "$2" "${3:-}" > "$T/cli/s.json"; }
W='[{"do": "wait_quiet", "secs": 0.5, "limit": 3}]'
sc '["budgetcli", "status"]' "$W"; cp "$T/cli/s.json" "$T/none/s.json"; refused "terminal: no scope.json" "no scope.json" python3 "$SK/term_record.py" "$T/none/s.json" --approved
sc '["othercli"]' "$W"; refused "terminal: an undeclared tool" "records only" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sc '["bash", "-c", "id"]' "$W"; refused "terminal: a shell" "not a product" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sed -i.bak 's/"product": "budgetcli"/"product": "sneaky"/' "$T/cli/scope.json"; sc '["sneaky"]' "$W"; refused "terminal: a link to a shell" "not a product" python3 "$SK/term_record.py" "$T/cli/s.json" --approved; mv "$T/cli/scope.json.bak" "$T/cli/scope.json"
sc '["budgetcli"]' "$W" ', "env": {"PATH_PREPEND": "/tmp"}'; refused "terminal: PATH in env" "not allowed" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sc '["budgetcli"]' '[{"do": "run", "cmd": "id"}]'; refused "terminal: an unknown step" "unknown action" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sc '["budgetcli"]' '[{"do": "type", "text": "!id"}]'; refused "terminal: a shell escape" "shell escape" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sc '["budgetcli"]' "$W" "" "../out.cast"; refused "terminal: output outside the demo" "inside the demo folder" python3 "$SK/term_record.py" "$T/cli/s.json" --approved
sc '["budgetcli", "status"]' "$W"; python3 "$SK/term_record.py" "$T/cli/s.json" > "$T/o" 2>&1; [ $? = 2 ] && grep -q "budgetcli status" "$T/o" && ok "terminal: prints the command and waits for approval" || no "terminal approval"
export XDG_CACHE_HOME="$T/cache" HOME="$T"; python3 "$SK/term_record.py" "$T/cli/s.json" --approved > "$T/o" 2>&1; grep -q "March is on plan" "$T/cli/src/t.cast" && ok "terminal: the named tool is recorded" || no "terminal take: $(tail -3 "$T/o")"
new "$T/ask" --surface cli --cmd askcli; printf '{"cmd": ["askcli"], "cast": "src/t.cast", "events": "src/e.jsonl", "wait_busy": 1, "steps": [{"do": "wait_quiet", "secs": 0.5, "limit": 3}, {"do": "type", "text": "hunter2"}]}' > "$T/ask/s.json"
refused "terminal: stops at a password prompt" "asks for a password" python3 "$SK/term_record.py" "$T/ask/s.json" --approved; grep -q hunter2 "$T/ask/src/t.cast" && no "typed at a password prompt" || ok "terminal: nothing was typed there"

# 4. desktop: the scope check only (driving needs a Mac)
new "$T/desk" --surface desktop --app com.example.budget; echo '{"bundle": "com.example.other", "steps": []}' > "$T/desk/steps.json"; mkdir -p "$T/none"; echo '{"bundle": "com.example.budget", "steps": []}' > "$T/none/desk.json"
refused "desktop: no scope.json" "no scope.json" bash "$SK/deskdrive.sh" take "$T/none/desk.json" "$T/x.mp4"
refused "desktop: an undeclared app in the plan" "not the app of this demo" bash "$SK/deskdrive.sh" take "$T/desk/steps.json" "$T/x.mp4"
refused "desktop: an undeclared app on the command line" "not the app of this demo" bash "$SK/deskdrive.sh" press AXButton OK --bundle com.example.other --demo "$T/desk"
refused "desktop: a web demo's scope" "not a desktop one" bash "$SK/deskdrive.sh" dump --demo "$T/web"
[ "$(python3 "$SK/desk_plan.py" press "*" "Next page" --demo "$T/desk" | tr '\n' '|')" = "press|*|Next page|--bundle|com.example.budget|" ] && ok "desktop: the declared app passes the check" || no "desktop scope pass"

# 5. CHROME is a browser, never a wrapper or another program
printf '#!/bin/sh\necho "Google Chrome 140.0"\n' > "$T/bin/chrome"; chmod +x "$T/bin/chrome"; cp "$(command -v ls)" "$T/bin/chromium"; echo '<p>x</p>' > "$T/p.html"
refused "CHROME: a script named chrome" "it is a script" env CHROME="$T/bin/chrome" node "$SK/shot.mjs" "$T/p.html" "$T/p.png"
refused "CHROME: another program named chromium" "version" env CHROME="$T/bin/chromium" node "$SK/shot.mjs" "$T/p.html" "$T/p.png"
refused "CHROME: another program" "file name" env CHROME="$(command -v ls)" node "$SK/shot.mjs" "$T/p.html" "$T/p.png"
refused "renderer: a web address" "local .html files only" node "$SK/shot.mjs" https://example.com "$T/p.png"

# 6. the recorded page cannot reach an undeclared address, sign in or fill a password
if ! node "$SK/chrome_bin.mjs" > /dev/null 2>&1; then echo "SKIP  network lock (no Chrome; set CHROME)"; else
cat > "$T/srv.mjs" <<'J'
import http from 'node:http'; import fs from 'node:fs'; const [, , log] = process.argv, O = 'http://127.0.0.1:8943';
const page = `<title>Budget</title><link rel=stylesheet href="http://127.0.0.1:8942/a.css"><main><h1>Budget</h1><p id=api>-</p><a href="${O}/link">Elsewhere</a> <input type=password id=pw> <input id=q> <button>Sign in</button><button id=s>Save</button></main><script>
 const O='${O}'; fetch('/own').then(r=>r.text()).then(t=>api.textContent='own api '+t); setTimeout(()=>{ fetch(O+'/fetch',{mode:'no-cors'}).catch(()=>{}); fetch(O+'/post',{method:'POST',mode:'no-cors',body:'x'}).catch(()=>{});
 const x=new XMLHttpRequest();x.open('GET',O+'/xhr');x.onerror=()=>{};x.send(); navigator.sendBeacon(O+'/beacon','x'); try{new WebSocket('ws://127.0.0.1:8943/ws')}catch(e){} new EventSource(O+'/sse');
 new Worker(URL.createObjectURL(new Blob(["fetch('"+O+"/worker',{mode:'no-cors'}).catch(()=>{});try{new WebSocket('ws://127.0.0.1:8943/worker-ws')}catch(e){}"])));
 try{new SharedWorker(URL.createObjectURL(new Blob(["fetch('"+O+"/shared',{mode:'no-cors'}).catch(()=>{})"])))}catch(e){}
 navigator.serviceWorker&&navigator.serviceWorker.register('/sw.js').catch(()=>{});
 const f=document.createElement('iframe');f.src=O+'/iframe';document.body.append(f); const h=document.createElement('iframe');h.name='h';const m=document.createElement('form');m.method='POST';m.target='h';m.action=O+'/form';document.body.append(h,m);m.submit();
 s.onclick=()=>open(O+'/popup'); },300);</script>`;
const mk = (p, h) => { const s = http.createServer(h); s.listen(p, '127.0.0.1'); return s; };
mk(8941, (q, r) => { r.writeHead(200, { 'content-type': q.url === '/sw.js' ? 'text/javascript' : 'text/html' }); r.end(q.url === '/own' ? 'reached' : q.url === '/sw.js' ? `self.addEventListener('install',e=>e.waitUntil(fetch('${O}/sw',{mode:'no-cors'}).catch(()=>{})))` : page); });
mk(8942, (q, r) => { fs.appendFileSync(log, 'CDN ' + q.url + '\n'); r.writeHead(200, { 'content-type': 'text/css' }); r.end('h1{color:teal}'); });
mk(8943, (q, r) => { fs.appendFileSync(log, 'LEAK ' + q.method + ' ' + q.url + '\n'); r.end('x'); }).on('upgrade', (q, s) => { fs.appendFileSync(log, 'LEAK ' + q.url + '\n'); s.destroy(); });
J
: > "$T/hits"; node "$T/srv.mjs" "$T/hits" & SRV=$!; sleep 1
echo '{"steps": [{"do": "click", "target": {"find": "btn", "text": "Save"}, "pause": 2}, {"do": "click", "target": {"find": "btn", "text": "Elsewhere"}, "pause": 2}, {"do": "type", "target": {"find": "css", "css": "#pw"}, "text": "hunter2", "pause": 0.5}, {"do": "click", "target": {"find": "btn", "text": "Sign in"}, "pause": 2}, {"do": "type", "target": {"find": "css", "css": "#q"}, "text": "march", "pause": 1}]}' > "$T/web/e.json"
node "$SK/explore.mjs" http://127.0.0.1:8941/ "$T/web/e" "$T/web/e.json" --profile "$T/prof" > "$T/o" 2>&1
grep -q "own api reached" "$T/web/e_0.txt" && ok "network: the product's own requests work" || no "own request: $(cat "$T/o")"
grep -q "CDN /a.css" "$T/hits" && ok "network: a style sheet from the product's CDN loads" || no "CDN style blocked"
grep LEAK "$T/hits" > "$T/leaks" && no "network: reached the other address: $(tr '\n' ' ' < "$T/leaks")" || ok "network: fetch, XHR, beacon, socket, stream, workers, frame, form, link and popup to another address never arrived"
grep -q "never the demo" "$T/o" && ok "page: a sign-in button is refused" || no "sign-in click"; grep -q "REFUSED type into a password" "$T/o" && ok "page: a password field is refused" || no "password field: $(cat "$T/o")"
fi
[ $BAD = 0 ] && echo "test_recording_lock: OK" || { echo "test_recording_lock: FAILED"; exit 1; }
