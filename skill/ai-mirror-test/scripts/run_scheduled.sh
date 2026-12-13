#!/bin/bash
# Scheduled job: weekly audit + rule proposals. Invoked by launchd (see install_schedule.sh).
set -u
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$SKILL/results/scheduled.log"
mkdir -p "$SKILL/results"
PY="$(command -v python3 || echo /usr/bin/python3)"
{
  echo "===== $(date '+%F %T') scheduled run ====="
  "$PY" "$SKILL/scripts/audit.py" --samples "${MIRROR_SAMPLES:-2}"
  "$PY" "$SKILL/scripts/rules.py" propose
  echo "===== done $(date '+%F %T') ====="
} >>"$LOG" 2>&1
osascript -e 'display notification "AI 女性偏见镜像测试已完成，报告在 results/ 目录；如有候选规则请审核。" with title "Mirror Test"' >/dev/null 2>&1 || true
