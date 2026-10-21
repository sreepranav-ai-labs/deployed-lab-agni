"""List the complaints a run got wrong: missed similar reports, and wrong suggestions.

    python evals/show_errors.py --run runs/local_model-dev --split dev
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="dev")
    args = ap.parse_args(argv)
    labels = {l["complaint_id"]: l for l in load(ROOT / "data" / f"labels_{args.split}.jsonl")}
    complaints = {c["complaint_id"]: c for c in load(ROOT / "data" / f"complaints_{args.split}.jsonl")}
    reports = {r["report_id"]: r for r in load(ROOT / "data" / "reports.jsonl")}
    shown = 0
    for p in load(Path(args.run) / "predictions.jsonl"):
        l = labels[p["complaint_id"]]
        got = [r["report_id"] for r in p["results"]]
        wrong = [g for g in got if g not in l["relevant"]]
        missed = l["relevant"] and not set(got) & set(l["relevant"])
        if not (wrong or missed or (not l["relevant"] and got)):
            continue
        shown += 1
        print(f"{p['complaint_id']}  {l['quirk']}  ({l['family']}, {l['mode']})")
        print(f"   complaint: {complaints[p['complaint_id']]['text'][:150]}")
        print(f"   expected: {l['relevant'] or 'no similar case'}   got: {got or 'no similar case'}")
        for g in wrong:
            print(f"   wrong: {g} ({reports[g]['language']}) {reports[g]['problem'][:90]}")
        print(f"   complaint read as: {p['failure']} (quote: {p['evidence'][:80]!r})")
        index = json.loads((Path(args.run) / "index.json").read_text(encoding="utf-8"))
        for rid in l["relevant"]:
            if rid not in got:
                print(f"   missed: {rid} ({reports[rid]['language']}) indexed as {index[rid]['failure']}: {reports[rid]['problem'][:80]}")
        if p["flags"]:
            print(f"   flags: {p['flags']}")
    print(f"{shown} complaints with an error")
    index = json.loads((Path(args.run) / "index.json").read_text(encoding="utf-8"))
    truth = {l["report_id"]: l["failure"] for l in load(ROOT / "data" / "report_labels.jsonl")}
    bad = [rid for rid in truth if index[rid]["failure"] != truth[rid]]
    print(f"{len(bad)} past reports indexed wrongly")
    for rid in bad:
        print(f"   {rid} ({reports[rid]['language']}) {truth[rid]} indexed as {index[rid]['failure']}: {reports[rid]['problem'][:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
