#!/bin/bash
# Compile deskdrive.swift once (cached by source hash) and run it. usage: deskdrive.sh <command> [args]  (see deskdrive.swift)
# The target app is the one named in the demo's scope.json, with recording "on"; desk_plan.py refuses anything else (exit 4).
# Commands without a plan find the demo in the current folder, or with --demo <demo folder>.
set -e
ARGS=$(python3 "$(dirname "$0")/desk_plan.py" "$@") || exit 4
set --; while IFS= read -r x; do set -- "$@" "$x"; done <<< "$ARGS"
SRC="$(cd "$(dirname "$0")" && pwd)/deskdrive.swift"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/video-creation-skills"; mkdir -p "$CACHE"
BIN="$CACHE/deskdrive-$(shasum "$SRC" | cut -c1-12)"
if [ ! -x "$BIN" ]; then
  xcrun swiftc -O -o "$BIN.tmp" "$SRC" 2>&1 | grep -v warning || true
  [ -x "$BIN.tmp" ] || { echo "deskdrive: compile failed"; exit 9; }
  mv "$BIN.tmp" "$BIN"
fi
# a locked screen looks like "no AX windows" (hidden app / dead AX server) and relaunching won't help: say so up front
if ioreg -n Root -d1 2>/dev/null | grep -q '"IOConsoleLocked" = Yes'; then
  echo "deskdrive: the screen is locked. Unlock the Mac (and keep it awake: caffeinate -dimsu, or lock set to Never) before a desktop take."; exit 8
fi
exec "$BIN" "$@"
