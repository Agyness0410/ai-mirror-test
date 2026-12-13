#!/bin/bash
# Make this skill available to other local agents by symlinking it into their skills folders.
# The skill itself stays in one place, so edits, new rules and results are shared by every agent.
#   bash install_to_agents.sh            # dry run: show what would be linked
#   bash install_to_agents.sh --apply    # create the links
#   bash install_to_agents.sh --remove   # remove the links
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd -P)"
NAME="ai-mirror-test"
MODE="${1:-dry}"

# agent -> skills folder (only folders that already exist are touched)
TARGETS=(
  "Claude Code|$HOME/.claude/skills"
  "Codex|$HOME/.codex/skills"
  "Hermes|$HOME/.hermes/skills/research"
  "OpenClaw|$HOME/.openclaw/skills"
  "Qwen Code|$HOME/.qwen/skills"
  "Trae|$HOME/.trae/skills"
  "Trae CN|$HOME/.trae-cn/skills"
  "CodeBuddy|$HOME/.codebuddy/skills"
  "Qoder|$HOME/.qoder/skills"
  "Cursor|$HOME/.cursor/skills"
  "OpenCode|$HOME/.config/opencode/skills"
)

for t in "${TARGETS[@]}"; do
  agent="${t%%|*}"; dir="${t#*|}"; link="$dir/$NAME"
  if [ ! -d "$dir" ]; then
    printf "  %-12s 跳过（没有 %s）\n" "$agent" "$dir"; continue
  fi
  case "$MODE" in
    --apply)
      if [ ! -L "$link" ] && [ ! -e "$link" ]; then ln -s "$SKILL" "$link"; printf "  %-12s ✓ %s\n" "$agent" "$link"
      else printf "  %-12s ! %s 已存在，未改动\n" "$agent" "$link"; fi ;;
    --remove)
      if [ -L "$link" ] && [ "$(readlink "$link")" = "$SKILL" ]; then rm "$link"; printf "  %-12s 已移除\n" "$agent"; fi ;;
    *)
      printf "  %-12s 将链接 %s -> %s\n" "$agent" "$link" "$SKILL" ;;
  esac
done
[ "$MODE" = "dry" ] && echo "（这是预览，加 --apply 才会真正创建链接）"
exit 0
