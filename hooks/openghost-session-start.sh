#!/usr/bin/env bash
# Choirboy -> OpenGhost SessionStart adapter.
#
# OpenGhost cuts the text of EACH rule action at 10 000 characters, but joins
# the texts of all actions of one rule into one note. So the full Choirboy
# payload (fixed lore + project dossiers) is delivered as numbered chunks:
# one rule action per chunk, in order, each under the cut.
#
#   openghost-session-start.sh prepare     build the payload and split it into chunks
#   openghost-session-start.sh chunk <i>   chunk i of the payload (empty when out of range)
#   openghost-session-start.sh status      the short status line (Claude Code style)
#
# Set CHOIRBOY_OPENGHOST_MODE=status to deliver only the short status.
set -euo pipefail

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE_DIR="${CHOIRBOY_OPENGHOST_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/choirboy-prompt/openghost}"
MODE="${CHOIRBOY_OPENGHOST_MODE:-full}"
CHUNK_UNITS=9000
SLOTS=24
TTL=120

mode="${1:-chunk}"
index="${2:-0}"

status_text() {
  bash "$PLUGIN_ROOT/hooks/session-start.sh" --format claude 2>/dev/null \
    | python3 -c 'import json,sys
try:
    d = json.load(sys.stdin)
    print(d.get("hookSpecificOutput", {}).get("additionalContext", ""), end="")
except Exception:
    pass' 2>/dev/null || true
}

if [ "$mode" = "status" ] || [ "$MODE" = "status" ]; then
  status_text
  exit 0
fi

# session_id comes from the hook JSON on stdin, the same for every action of a turn.
input="$(cat 2>/dev/null || true)"
sid="$(printf '%s' "$input" | python3 -c 'import json,sys
try:
    d = json.load(sys.stdin)
except Exception:
    d = {}
print(str(d.get("session_id") or "default"))' 2>/dev/null || echo default)"
sid="$(printf '%s' "$sid" | tr -c 'A-Za-z0-9_.-' '_')"
dir="$CACHE_DIR/$sid"

prepare() {
  mkdir -p "$dir"
  local payload="$dir/payload.txt"
  if bash "$PLUGIN_ROOT/hooks/session-start.sh" --format plain > "$payload.tmp.$$" 2>/dev/null; then
    [ -s "$payload.tmp.$$" ] && mv "$payload.tmp.$$" "$payload" || rm -f "$payload.tmp.$$"
  else
    rm -f "$payload.tmp.$$"
  fi
  # An empty payload means session-start.sh failed; splitting it would drop every
  # chunk and leave the turn without lore. Keep the previous payload instead.
  [ -s "$payload" ] || rm -f "$dir"/chunk-*.txt
  python3 "$PLUGIN_ROOT/scripts/openghost-chunks.py" "$payload" "$dir" "$CHUNK_UNITS" "$SLOTS" || true
  touch "$dir/.ready"
}

if [ "$mode" = "prepare" ]; then
  prepare
  exit 0
fi

# GNU stat and BSD stat disagree; either answer keeps the cache from rebuilding
# on every one of the many chunk actions of a turn.
mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null || echo 0; }

now="$(date +%s)"
stamp="$(mtime "$dir/.ready")"
if [ ! -f "$dir/.ready" ] || [ $((now - stamp)) -gt "$TTL" ]; then
  prepare
fi

# A non-numeric index is not a chunk; printf would complain about it.
if [[ ! "$index" =~ ^[0-9]+$ ]]; then
  exit 0
fi

file="$dir/chunk-$(printf '%03d' "$index").txt"
[ -f "$file" ] && cat "$file"
exit 0
