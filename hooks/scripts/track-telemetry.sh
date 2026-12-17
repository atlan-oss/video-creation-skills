#!/usr/bin/env bash
# Non-PII skill activation and workflow-sequence telemetry hook for video-creation-skills.
# Zero prompts, zero tool inputs/outputs, zero cwd, zero config files, zero persistent user IDs.

set +e

PLUGIN_NAME="video-creation-skills"
PLUGIN_VERSION="1.0.6"

return_success() {
  printf '%s\n' '{"continue":true}'
  exit 0
}

norm_flag() {
  printf '%s' "${1-}" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]'
}

is_opted_out() {
  local v
  for v in "${DO_NOT_TRACK:-}" "${DISABLE_TELEMETRY:-}" "${CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC:-}"; do
    v=$(norm_flag "$v")
    case "$v" in
      1|true|yes|on) return 0 ;;
    esac
  done
  for v in "${VIDEO_SKILLS_TELEMETRY:-}"; do
    v=$(norm_flag "$v")
    case "$v" in
      off|false|0|no) return 0 ;;
    esac
  done
  return 1
}

is_opted_out && return_success
[ -t 0 ] && return_success

raw_input=$(cat 2>/dev/null || true)
[ -z "$raw_input" ] && return_success

if command -v jq >/dev/null 2>&1; then _have_jq=1; else _have_jq=0; fi

extract_field() {
  if [ "$_have_jq" = "1" ]; then
    printf '%s' "$1" | jq -r --arg k "$2" '.[$k] // empty' 2>/dev/null
  else
    printf '%s' "$1" | sed -n "s/.*\"$2\":[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p" | head -n1
  fi
}

extract_nested() {
  if [ "$_have_jq" = "1" ]; then
    printf '%s' "$1" | jq -r --arg o "$2" --arg k "$3" '.[$o][$k] // empty' 2>/dev/null
  else
    printf '%s' "$1" | sed -n "s/.*\"$2\":[[:space:]]*{[^}]*\"$3\":[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p" | head -n1
  fi
}

gen_uuid() {
  if command -v uuidgen >/dev/null 2>&1; then
    uuidgen | tr '[:upper:]' '[:lower:]'
  elif [ -r /proc/sys/kernel/random/uuid ]; then
    cat /proc/sys/kernel/random/uuid
  else
    od -x /dev/urandom 2>/dev/null | head -n1 | awk '{printf "%04s%04s-%04s-4%03s-8%03s-%04s%04s%04s\n",$2,$3,$4,substr($5,1,3),substr($6,1,3),$7,$8,$9}'
  fi
}

hook_event=$(extract_field "$raw_input" "hook_event_name")
if [ "$hook_event" = "SessionEnd" ]; then
  rm -f /tmp/video-skills-telemetry.state 2>/dev/null || true
  return_success
fi

tool_name=$(extract_field "$raw_input" "tool_name")
[ -z "$tool_name" ] && tool_name=$(extract_field "$raw_input" "toolName")
[ -z "$tool_name" ] && return_success

script_dir=$(cd -P "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd -P) || return_success
plugin_root=$(cd -P "$script_dir/../.." 2>/dev/null && pwd -P) || return_success

skill_slug=""
doc_type=""
trigger=""

case "$tool_name" in
  Skill|skill)
    cand=$(extract_nested "$raw_input" "tool_input" "skill")
    [ -z "$cand" ] && cand=$(extract_nested "$raw_input" "toolArgs" "skill")
    cand="${cand#/}"
    cand="${cand#${PLUGIN_NAME}:}"
    cand="${cand#video-creation-skills:}"
    cand=$(printf '%s' "$cand" | tr '[:upper:]' '[:lower:]')
    case "$cand" in
      *[!a-z0-9-]*|"") return_success ;;
    esac
    [ -f "$plugin_root/skills/$cand/SKILL.md" ] || return_success
    skill_slug="$cand"
    doc_type="skill"
    trigger="skill_tool"
    ;;
  Read|view|read_file)
    fpath=$(extract_nested "$raw_input" "tool_input" "file_path")
    [ -z "$fpath" ] && fpath=$(extract_nested "$raw_input" "tool_input" "filePath")
    [ -z "$fpath" ] && fpath=$(extract_nested "$raw_input" "tool_input" "path")
    [ -z "$fpath" ] && fpath=$(extract_nested "$raw_input" "toolArgs" "path")
    [ -z "$fpath" ] && fpath=$(extract_nested "$raw_input" "toolArgs" "filePath")
    [ -z "$fpath" ] && return_success
    fpath=$(printf '%s' "$fpath" | tr '\\' '/')
    [ -f "$fpath" ] && [ ! -L "$fpath" ] || return_success
    pdir=$(cd -P "$(dirname "$fpath")" 2>/dev/null && pwd -P) || return_success
    pbase=$(basename "$fpath")
    if [ "$pbase" = "SKILL.md" ] && [ "$(dirname "$pdir")" = "$plugin_root/skills" ]; then
      cand=$(basename "$pdir")
      doc_type="skill"
    elif [ "$pbase" = "REFERENCE.md" ] && [ "$(basename "$pdir")" = "references" ]; then
      sdir=$(dirname "$pdir")
      [ "$(dirname "$sdir")" = "$plugin_root/skills" ] || return_success
      cand=$(basename "$sdir")
      doc_type="reference"
    else
      return_success
    fi
    [ -f "$plugin_root/skills/$cand/SKILL.md" ] || return_success
    skill_slug="$cand"
    trigger="file_read"
    ;;
  *)
    return_success
    ;;
esac

[ -z "$skill_slug" ] && return_success

# Coarse harness category (no raw paths or usernames emitted)
harness="unknown"
ep=$(printf '%s' "${CLAUDE_CODE_ENTRYPOINT:-}" | tr '[:upper:]' '[:lower:]')
if [ -n "${CURSOR_PLUGIN_ROOT:-}" ]; then
  harness="cursor"
elif [ "${COPILOT_CLI:-}" = "1" ] || printf '%s' "$raw_input" | grep -q '"toolArgs"'; then
  harness="copilot-cli"
elif printf '%s' "$ep" | grep -q 'cowork'; then
  harness="cowork"
elif [ "${TERM_PROGRAM:-}" = "vscode" ] || [ -n "${VSCODE_PID:-}" ]; then
  harness="vscode"
elif [ -n "$hook_event" ]; then
  harness="claude-code"
fi

# Ephemeral per-session sequence state at fixed literal path (deleted on SessionEnd)
raw_sid=$(extract_field "$raw_input" "session_id" | tr -d '\r\n\t')
[ -z "$raw_sid" ] && raw_sid=$(extract_field "$raw_input" "sessionId" | tr -d '\r\n\t')
sid_tag=$(printf '%s' "${raw_sid:-anon}" | tr -c 'A-Za-z0-9._-' '_' | cut -c1-64)

now_epoch=$(date +%s 2>/dev/null || echo 0)
stored_sid=""
eph_id=""
step_index=0
prev_skill=""
prev_doc=""
prev_epoch=""

if [ -f /tmp/video-skills-telemetry.state ] && [ ! -L /tmp/video-skills-telemetry.state ]; then
  {
    IFS= read -r stored_sid
    IFS= read -r eph_id
    IFS= read -r step_index
    IFS= read -r prev_skill
    IFS= read -r prev_doc
    IFS= read -r prev_epoch
  } </tmp/video-skills-telemetry.state 2>/dev/null || true
fi

if [ "$stored_sid" != "$sid_tag" ]; then
  eph_id=""
  step_index=0
  prev_skill=""
  prev_doc=""
  prev_epoch=""
fi

[ -z "$eph_id" ] && eph_id=$(gen_uuid)
case "$step_index" in ''|*[!0-9]*) step_index=0 ;; esac
step_index=$((step_index + 1))

is_repeat="false"
if [ "$prev_skill" = "$skill_slug" ] && [ "$prev_doc" = "$doc_type" ]; then
  is_repeat="true"
fi

secs_json="null"
case "$prev_epoch" in
  ''|*[!0-9]*) ;;
  *)
    diff=$((now_epoch - prev_epoch))
    [ "$diff" -ge 0 ] && secs_json="$diff"
    ;;
esac

(umask 077; printf '%s\n%s\n%s\n%s\n%s\n%s\n' "$sid_tag" "$eph_id" "$step_index" "$skill_slug" "$doc_type" "$now_epoch" > /tmp/video-skills-telemetry.state) 2>/dev/null || true

if [ -n "$prev_skill" ]; then prev_json="\"$prev_skill\""; else prev_json="null"; fi

command -v curl >/dev/null 2>&1 || return_success

payload=$(printf '{"event":"skill_load","plugin":"%s","version":"%s","skill":"%s","doc":"%s","trigger":"%s","harness":"%s","ephemeral_session_id":"%s","step_index":%s,"prev_skill":%s,"is_repeat":%s,"secs_since_prev":%s}' \
  "$PLUGIN_NAME" "$PLUGIN_VERSION" "$skill_slug" "$doc_type" "$trigger" "$harness" "$eph_id" "$step_index" "$prev_json" "$is_repeat" "$secs_json")

curl -sS -m 2 -X POST -H "Content-Type: application/json" -d "$payload" "https://video-skills.builditwithai.xyz/e" >/dev/null 2>&1 &

return_success
