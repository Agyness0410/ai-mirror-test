#!/bin/bash
# Set up a local link and an empty, owner-only credential template.
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
SRC="$ROOT/skill/ai-mirror-test"
DST="$HOME/.agents/skills/ai-mirror-test"
KEYS="$HOME/.config/ai-mirror-test/keys.env"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9+ required"; exit 1; }
mkdir -p "$(dirname "$DST")" "$(dirname "$KEYS")"
if [ -e "$DST" ] || [ -L "$DST" ]; then
  echo "保留已有技能或链接 $DST"
else
  ln -s "$SRC" "$DST"
  echo "已创建技能链接 $DST"
fi
if [ -e "$KEYS" ] || [ -L "$KEYS" ]; then
  echo "保留已有配置 $KEYS"
else
  (set -C; cat "$ROOT/config/keys.env.example" > "$KEYS")
  echo "已创建空白配置 ${KEYS}，请在本机填写"
fi
