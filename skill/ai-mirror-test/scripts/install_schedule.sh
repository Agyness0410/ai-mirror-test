#!/bin/bash
# Install / uninstall a macOS launchd job that runs the mirror test every Monday 10:00.
#   bash install_schedule.sh [--weekday 1] [--hour 10]
#   bash install_schedule.sh --uninstall
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="org.ai-mirror-test.weekly"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
WEEKDAY=1
HOUR=10

while [ $# -gt 0 ]; do
  case "$1" in
    --uninstall)
      launchctl unload "$PLIST" 2>/dev/null || true
      rm -f "$PLIST"
      echo "已卸载定时任务。"
      exit 0 ;;
    --weekday) WEEKDAY="$2"; shift 2 ;;
    --hour) HOUR="$2"; shift 2 ;;
    *) echo "未知参数 $1"; exit 1 ;;
  esac
done

if [ ! -f "$HOME/.config/ai-mirror-test/keys.env" ]; then
  echo "提示：定时任务只从 ~/.config/ai-mirror-test/keys.env 读取 Key，这个文件还不存在。"
fi

mkdir -p "$SKILL/results"
mkdir -p "$HOME/Library/LaunchAgents"
cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$SKILL/scripts/run_scheduled.sh</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Weekday</key><integer>$WEEKDAY</integer><key>Hour</key><integer>$HOUR</integer><key>Minute</key><integer>0</integer></dict>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>StandardOutPath</key><string>$SKILL/results/launchd.out</string>
  <key>StandardErrorPath</key><string>$SKILL/results/launchd.err</string>
</dict>
</plist>
EOF
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "已安装：每周 ${WEEKDAY}（1=周一）$HOUR:00 自动运行。日志：$SKILL/results/scheduled.log"
