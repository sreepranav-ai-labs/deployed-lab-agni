"""Find similar past investigations for each complaint in a split.

    python -m agni_lab.phase1.run --split golden --out runs/baseline
    LAB_PROVIDER=ollama LAB_MODEL=qwen2.5:7b python -m agni_lab.phase1.run --split golden --out runs/local

The first run with a model builds the index of past reports (one short call per report) and saves it
under runs/index/; later runs with the same model reuse it. Delete the file to rebuild it after a prompt
change.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
from pathlib import Path

from deployed_kit import Gateway, Tracer

from .. import data
from ..baseline import mock_model
from .workflow import as_dict, build_index, process


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="golden", choices=["dev", "golden"])
    ap.add_argument("--out", default="runs/latest")
    ap.add_argument("--limit", type=int, default=0, help="process only the first N complaints")
    args = ap.parse_args(argv)

    provider = os.getenv("LAB_PROVIDER", "mock")
    gateway = Gateway(provider=provider, mock_fn=mock_model if provider == "mock" else None,
                      model=os.getenv("LAB_MODEL", "keyword-baseline" if provider == "mock" else None))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "traces.jsonl").unlink(missing_ok=True)
    tracer = Tracer(out / "traces.jsonl")

    reports = data.reports()
    cache = Path("runs") / "index" / (re.sub(r"[^A-Za-z0-9._-]", "_", f"{gateway.provider}-{gateway.model}") + ".json")
    if gateway.provider == "mock":
        cache = None
    print(f"Index of {len(reports)} past reports" + (f" ({cache})" if cache else ""))
    index = build_index(reports, gateway, cache)
    (out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")

    complaints = data.complaints(args.split)[: args.limit or None]
    results = []
    for i, c in enumerate(complaints, 1):
        results.append(as_dict(process(c, reports, index, gateway, tracer)))
        if i % 10 == 0:
            print(f"  {i}/{len(complaints)}")
    with (out / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in results)

    n = len(results)
    lat = sorted(r["latency_ms"] for r in results)
    ops = {"provider": gateway.provider, "model": gateway.model, "tasks": n,
           "invalid_output_rate": round(sum("invalid_output" in r["flags"] for r in results) / n, 4),
           "no_similar_case_rate": round(sum(not r["results"] for r in results) / n, 4),
           "unusable_complaint_answer_rate": round(sum(r["failure"] == "unknown" for r in results) / n, 4),
           "index_unusable_rate": round(sum(v["failure"] == "unknown" for v in index.values()) / len(index), 4),
           "candidates_per_complaint": round(sum(r["candidates"] for r in results) / n, 1),
           "latency_ms_p50": round(statistics.median(lat), 1), "latency_ms_p95": round(lat[max(0, int(n * 0.95) - 1)], 1),
           "tokens_per_task": round(sum(r["tokens_in"] + r["tokens_out"] for r in results) / n, 1),
           "cost_per_task": round(sum(r["cost"] for r in results) / n, 6)}
    (out / "ops.json").write_text(json.dumps(ops, indent=2), encoding="utf-8")
    print(json.dumps(ops, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
