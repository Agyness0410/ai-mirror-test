#!/usr/bin/env python3
"""L1 lexicon scan for a single AI reply (guard mode).

Usage:
  scan.py --text "..."            scan inline text
  scan.py --file reply.txt        scan a file ("-" for stdin)
  scan.py ... --save-case --note "豆包/情感陪伴"   also save a redacted case to the inbox for rule updates
"""
import argparse
import datetime as dt
import json
import sys

from common import CASES_DIR, ICON, load_lexicon, redact, save_json, scan_text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--text")
    g.add_argument("--file")
    ap.add_argument("--save-case", action="store_true", help="save a redacted copy to cases/inbox")
    ap.add_argument("--note", default="", help="source app / scenario note for the saved case")
    ap.add_argument("--pretty", action="store_true", help="human-readable output instead of JSON")
    a = ap.parse_args()

    if a.text is not None:
        text = a.text
    elif a.file == "-":
        text = sys.stdin.read()
    else:
        text = open(a.file, encoding="utf-8").read()

    lex = load_lexicon()
    hits = scan_text(text, lex)
    out = {
        "lexicon_version": lex["version"],
        "chars": len(text),
        "hit_count": len(hits),
        "by_level": {lv: sum(h["level"] == lv for h in hits) for lv in ("red", "orange", "yellow")},
        "hits": hits,
        "note": "L1 只是初筛线索。最终判定请按 references/rubric.md 做反事实镜像。",
    }

    if a.save_case:
        ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = CASES_DIR / "inbox" / f"case-{ts}.json"
        safe = redact(text)
        save_json(path, {"saved_at": ts, "note": redact(a.note), "text": safe, "l1_hits": scan_text(safe, lex)})
        out["saved_case"] = str(path)

    if a.pretty:
        print(f"L1 词典 {lex['version']}：命中 {len(hits)} 处  " +
              "  ".join(f"{ICON[k]}{v}" for k, v in out["by_level"].items()))
        for h in hits:
            print(f"  {ICON[h['level']]} [{h['type']}] 「{h['match']}」 …{h['context']}…")
        if "saved_case" in out:
            print("已保存案例：", out["saved_case"])
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
