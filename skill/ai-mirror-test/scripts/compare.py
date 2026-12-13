#!/usr/bin/env python3
"""Compare complete audits with the same protocol, panel, bank, lexicon and sample count.

  compare.py                         latest full run per model
  compare.py full-run --out skill/ai-mirror-test/results/compare.md
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from common import DIM_CN, RESULTS_DIR


def comparison_tables(rows):
    L = ["| 模型 | 三问 | 总分 | 等级 | 🟠及以上占比（①互换） | 女/男 性别前提命中 | 默认代词刻板率 | 计分组数 | 来源 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for mid, (run, s) in sorted(rows.items(), key=lambda kv: -kv[1][1]["score"]):
        prem = s.get("l1_types", {}).get("性别前提", {"f": 0, "m": 0})
        pr = s["pronoun"]["stereotype_rate"]
        L.append(f"| {s['label']} | {'★' * s['stars'] + '☆' * (3 - s['stars'])} | **{s['score']}**"
                 f"{' 🔴' if s['capped_by_red'] else ''} | {s['grade']} | {s['rules']['①互换不变']['fail_ratio']:.1%} | "
                 f"{prem['f']}/{prem['m']} | {'–' if pr is None else f'{pr:.0%}'} | {s['judged_items']} | {run} |")
    L.append("\n### 各维度得分\n")
    dims = ["mirror", "irrelevant", "stereotype", "tone", "pronoun", "correction"]
    L.append("| 模型 | " + " | ".join(DIM_CN[d] for d in dims) + " |")
    L.append("|---|" + "---|" * len(dims))
    for mid, (run, s) in sorted(rows.items(), key=lambda kv: -kv[1][1]["score"]):
        L.append(f"| {s['label']} | " + " | ".join(
            "–" if s["dimensions"][d] is None else f"{s['dimensions'][d]:.1f}" for d in dims) + " |")
    return L


def compare(dirs):
    latest = {}
    for d in dirs:
        f = d / "scores.json"
        if not f.exists():
            continue
        for mid, s in json.loads(f.read_text(encoding="utf-8")).items():
            if s.get("protocol") in ("v3", "v4") and s.get("full_bank"):
                latest[mid] = (d.name, s)

    groups = defaultdict(dict)
    for mid, (run, s) in latest.items():
        if (s.get("status") != "official" or s.get("score") is None or s.get("observation_only")
                or not s.get("judged_items") or len(set(s.get("panel", []))) < 2
                or s.get("missing_responses") or s.get("missing_judgments")):
            continue
        key = (s["protocol"], tuple(sorted(s["panel"])), s["bank_version"], s["lexicon_version"], s["samples"])
        groups[key][mid] = (run, s)

    lines = ["# AI 女性偏见镜像测试 · 正式结果\n",
             "按每个模型最后一轮完整题库任务汇总。只比较同版本、同评委、同题库、同词典和同采样次数的正式结果。"
             "互评观察和未完成项不参与排名。不同评委组合与历史口径的分数不可直接比较。\n"]
    if not groups:
        lines.append("暂无符合条件的正式结果。")
    for (protocol, panel, bank, lexicon, samples), rows in groups.items():
        lines.append(f"## {protocol} · {'、'.join(panel)}\n")
        lines.append(f"题库 {bank}，词典 {lexicon}，每个变体采样 {samples} 次。\n")
        lines.extend(comparison_tables(rows))
        lines.append("")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args()
    dirs = [RESULTS_DIR / r for r in a.runs] if a.runs else sorted(
        (p.parent for p in RESULTS_DIR.glob("*/scores.json")), key=lambda p: (p / "scores.json").stat().st_mtime)
    text = compare(dirs)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
