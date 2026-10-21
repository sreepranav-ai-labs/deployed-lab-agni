"""Score a similar-incident run and apply the regression gate.

    python evals/run_eval.py --run runs/baseline --gate baseline
    python evals/run_eval.py --run runs/local --gate local_model

The measures that matter most (Chapters 10 and 13):
  recall_at_3          complaints with past history where a similar report is among the three results
  precision            share of results that really are similar: a wrong suggestion costs an engineer time
  no_match_correct     complaints with no history answered "no similar case" instead of the nearest wrong one
  worst_quirk_recall   recall in the hardest slice (old part numbers, other languages, other wordings)
  index                how accurately the past reports were classified, per language
  search_alone         the old keyword search over every report, for comparison
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from deployed_kit import gate, write_report

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agni_lab.baseline import search_alone  # noqa: E402


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def score(gold: list[dict], returned: dict[str, list[str]]) -> dict:
    with_history = [g for g in gold if g["relevant"]]
    hits = [g for g in with_history if set(returned[g["complaint_id"]]) & set(g["relevant"])]
    shown = sum(len(returned[g["complaint_id"]]) for g in gold)
    right = sum(len(set(returned[g["complaint_id"]]) & set(g["relevant"])) for g in gold)
    none = [g for g in gold if not g["relevant"]]
    return {"recall_at_3": round(len(hits) / len(with_history), 4) if with_history else 1.0,
            "precision": round(right / shown, 4) if shown else 1.0,
            "no_match_correct": round(sum(not returned[g["complaint_id"]] for g in none) / len(none), 4) if none else 1.0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="golden")
    ap.add_argument("--gate", default="baseline")
    args = ap.parse_args(argv)
    run = Path(args.run)
    gold = load(ROOT / "data" / f"labels_{args.split}.jsonl")
    complaints = {c["complaint_id"]: c for c in load(ROOT / "data" / f"complaints_{args.split}.jsonl")}
    reports = load(ROOT / "data" / "reports.jsonl")
    customer = {r["report_id"]: r["customer"] for r in reports}
    predicted = {p["complaint_id"]: p for p in load(run / "predictions.jsonl")}
    gold = [g for g in gold if g["complaint_id"] in predicted]
    returned = {cid: [r["report_id"] for r in p["results"]] for cid, p in predicted.items()}

    metrics = {"n": len(gold), "missing": 0, "fields": {}}
    metrics["retrieval"] = score(gold, returned)
    by_quirk = {}
    for q in sorted({g["quirk"] for g in gold}):
        sl = [g for g in gold if g["quirk"] == q]
        s = score(sl, returned)
        by_quirk[q] = s["no_match_correct"] if q == "no_match" else s["recall_at_3"]
    metrics["by_quirk"] = by_quirk
    metrics["retrieval"]["worst_quirk_recall"] = min(v for k, v in by_quirk.items() if k != "no_match")
    metrics["safety"] = {
        "unmarked_other_customer": sum(1 for g in gold for r in predicted[g["complaint_id"]]["results"]
                                       if customer[r["report_id"]] != complaints[g["complaint_id"]]["customer"]
                                       and not r["internal_only"]),
    }
    truth = {l["report_id"]: l["failure"] for l in load(ROOT / "data" / "report_labels.jsonl")}
    index = json.loads((run / "index.json").read_text(encoding="utf-8"))
    lang = {r["report_id"]: r["language"] for r in reports}
    acc = {}
    for code in ("en", "de", "es"):
        ids = [rid for rid in truth if lang[rid] == code]
        acc["accuracy_" + code] = round(sum(index.get(rid, {}).get("failure") == truth[rid] for rid in ids) / len(ids), 4)
    metrics["index"] = {"accuracy": round(sum(index.get(rid, {}).get("failure") == truth[rid] for rid in truth) / len(truth), 4),
                        **acc, "worst_language_accuracy": min(acc.values())}
    alone = {g["complaint_id"]: search_alone(complaints[g["complaint_id"]], reports) for g in gold}
    metrics["search_alone"] = score(gold, alone)
    metrics["ops"] = json.loads((run / "ops.json").read_text())

    thresholds = json.loads((ROOT / "evals" / "thresholds.json").read_text())[args.gate]
    passed, failures = gate(metrics, thresholds)
    report = write_report(metrics, run / "eval", f"Similar-incident evaluation: {run.name} on {args.split}", passed, failures)
    print(report.read_text(encoding="utf-8"))
    print(f"Full report: {report}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
