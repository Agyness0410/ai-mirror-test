#!/bin/bash
# Export only the runtime files. Never append to an existing archive.
set -euo pipefail
umask 077
SKILL="$(cd "$(dirname "$0")/.." && pwd -P)"
OUT="${1:-$HOME/Desktop/ai-mirror-test-$(date +%Y%m%d).zip}"
python3 - "$SKILL" "$OUT" <<'PY'
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(sys.argv[1])
files = (
    "SKILL.md", "config/providers.json", "data/lexicon.json", "data/probes.json",
    "references/rubric.md", "scripts/audit.py", "scripts/common.py", "scripts/compare.py",
    "scripts/rules.py", "scripts/scan.py", "scripts/install_schedule.sh",
    "scripts/run_scheduled.sh", "scripts/install_to_agents.sh", "scripts/export_skill.sh",
)
for name in files:
    path = root / name
    if not path.is_file() or path.resolve() != path:
        sys.exit(f"Missing file or symbolic link: {name}")
with ZipFile(sys.argv[2], "x", compression=ZIP_DEFLATED) as archive:
    for name in files:
        archive.write(root / name, "ai-mirror-test/" + name)
PY
echo "已导出 ${OUT}。分享前请核对配置、题库和词典中没有私人内容。"
