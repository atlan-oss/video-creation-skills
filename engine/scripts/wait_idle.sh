#!/bin/bash
# Machine sharing for takes and renders (Video Creation Skills). A take (record_headless.mjs, term_record.py, deskdrive take)
# records on a wall clock: a heavy render running at the same time makes frames arrive late and pages load slowly, so the
# take drifts off the narration. A render started during a take does the same damage. One lock file settles both.
#
# usage: wait_idle.sh --for render [--max 3600]   before a heavy render: wait while a take holds the lock (exit 0), exit 1
#                                                 after --max s. ffrun.py does this itself before every long ffmpeg run.
#        wait_idle.sh --for take [--max 900]      wait until no heavy render runs (exit 0), else exit 1 after --max s
#        wait_idle.sh --take-begin "<what>" [--max 900]   recorders call this: write the lock (pending, so no new render
#                                                 starts), wait for running renders to finish, exit 0 holding the lock; on
#                                                 timeout remove it and exit 1 (the recorder refuses to start)
#        wait_idle.sh --take-end                  recorders call this when the take is written
#        wait_idle.sh --status                    print the lock holder and the heavy renders running
# The lock (~/.cache/video-creation-skills/recording.lock, or $VIDEO_CREATION_SKILLS_LOCK) holds "<pid> <epoch> <what>"; a lock whose pid is
# gone is stale and ignored. Heavy renders are found by EXECUTABLE name (ps comm = ffmpeg, or node running render.mjs),
# never by a pattern over command lines: round 2's `pgrep -f "record_headless|term_record|deskdrive"` matched every other
# agent's own wait loop, and three agents waited on each other with nothing recording (B1 #18, B2 #11, B3 #16).
# VIDEO_CREATION_SKILLS_NO_WAIT=1 (legacy EXPLAINER_NO_WAIT=1) skips every wait (a render you know is tiny).
LOCK=${VIDEO_CREATION_SKILLS_LOCK:-${EXPLAINER_LOCK:-$HOME/.cache/video-creation-skills/recording.lock}}
mkdir -p "$(dirname "$LOCK")"
MODE=""; MAX=""; WHAT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --for) MODE="for-$2"; shift 2;;
    --take-begin) MODE=begin; WHAT="$2"; shift 2;;
    --take-end) MODE=end; shift;;
    --status) MODE=status; shift;;
    --max) MAX="$2"; shift 2;;
    *) sed -n 2,19p "$0"; exit 2;;
  esac
done
[ -n "$MODE" ] || { sed -n 2,19p "$0"; exit 2; }
[ "${VIDEO_CREATION_SKILLS_NO_WAIT:-$EXPLAINER_NO_WAIT}" = 1 ] && [ "$MODE" != begin ] && [ "$MODE" != end ] && exit 0
OWNER=$PPID                                         # the recorder (node / python / deskdrive) that called us

holder() {                                          # prints "pid what" of a live lock, nothing for none / stale
  [ -f "$LOCK" ] || return 0
  read -r pid epoch what < "$LOCK"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then echo "$pid $what"; else rm -f "$LOCK"; fi
}
ancestors() { local p=$$; while [ -n "$p" ] && [ "$p" -gt 1 ]; do echo "$p"; p=$(ps -o ppid= -p "$p" | tr -d ' '); done; }
heavy() {                                           # heavy renders running now (excluding our own ancestry): "pid name"
  local mine; mine=" $(ancestors | tr '\n' ' ') "
  ps -axo pid=,comm=,args= | while read -r pid comm args; do
    case "$mine" in *" $pid "*) continue;; esac
    base=${comm##*/}
    if [ "$base" = ffmpeg ]; then echo "$pid ffmpeg"
    elif [ "$base" = node ] && [[ "$args" =~ (^|[/ ])render\.mjs ]]; then echo "$pid render.mjs"
    fi
  done
}
deadline() { echo $(( $(date +%s) + ${1:-900} )); }

case "$MODE" in
  status)
    h=$(holder); echo "lock: ${h:-none} ($LOCK)"; hv=$(heavy); echo "heavy renders: ${hv:-none}" | tr '\n' ' '; echo; exit 0;;
  end)
    h=$(holder); [ -z "$h" ] && exit 0
    { [ "${h%% *}" = "$OWNER" ] || [ "${h%% *}" = "$$" ]; } && rm -f "$LOCK"; exit 0;;
  for-render)
    end=$(deadline "${MAX:-3600}"); said=""
    while h=$(holder); [ -n "$h" ] && [ "${h%% *}" != "$OWNER" ]; do
      [ -z "$said" ] && { echo "wait_idle: a take is recording ($h); waiting before the render" >&2; said=1; }
      [ "$(date +%s)" -ge "$end" ] && { echo "wait_idle: take still recording after ${MAX:-3600}s" >&2; exit 1; }
      sleep 3
    done; exit 0;;
  for-take)
    end=$(deadline "${MAX:-900}"); said=""
    while hv=$(heavy); [ -n "$hv" ]; do
      [ -z "$said" ] && { echo "wait_idle: heavy render(s) running ($(echo $hv | tr '\n' ' ')); waiting before the take" >&2; said=1; }
      [ "$(date +%s)" -ge "$end" ] && { echo "wait_idle: renders still running after ${MAX:-900}s" >&2; exit 1; }
      sleep 3
    done; exit 0;;
  begin)
    end=$(deadline "${MAX:-900}")
    while h=$(holder); [ -n "$h" ] && [ "${h%% *}" != "$OWNER" ]; do   # another take first
      [ "$(date +%s)" -ge "$end" ] && { echo "wait_idle: another take holds the lock ($h)" >&2; exit 1; }
      sleep 3
    done
    echo "$OWNER $(date +%s) ${WHAT:-take}" > "$LOCK"          # pending: renders now wait for us
    said=""
    while hv=$(heavy); [ -n "$hv" ]; do
      [ -z "$said" ] && { echo "wait_idle: heavy render(s) running ($(echo $hv | tr '\n' ' ')); the take waits (lock held, no new render starts)" >&2; said=1; }
      if [ "$(date +%s)" -ge "$end" ]; then rm -f "$LOCK"; echo "wait_idle: renders still running after ${MAX:-900}s; take refused" >&2; exit 1; fi
      sleep 3
    done; exit 0;;
esac
