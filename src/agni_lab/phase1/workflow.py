"""Phase 1: find past investigations similar to a new complaint, across plants and languages.

Index time, once: the model reads each past report's problem on its own and names its failure type,
quoting the words that show it. Code checks every quote and keeps the index.

Query time, for each complaint: the model names the complaint's failure type, quoting the complaint.
Code checks the quote, finds the past reports of the same part family through the renumbering table,
keeps those of the same failure type, newest first, at most three, and marks other customers' reports
as internal only. "No similar case" is a valid answer.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from deployed_kit import Gateway, Tracer

from ..checks import candidates, checked_failure, select, shown_complaint, shown_problem
from .prompts import SYSTEM, USER


@dataclass
class Result:
    complaint_id: str
    failure: str = ""
    evidence: str = ""
    results: list = field(default_factory=list)
    candidates: int = 0
    flags: list = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    cost: float = 0.0


def as_dict(r: Result) -> dict:
    return asdict(r)


def classify(text: str, gateway: Gateway) -> tuple[dict, list[str], dict]:
    """Ask the model for the failure type of one text. Returns its output, flags and usage."""
    flags, output, completions = [], None, []
    for attempt in range(2):
        note = "" if attempt == 0 else "\n\nYour last reply was not valid JSON. Reply with the JSON object only."
        c = gateway.complete([{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER.format(text=text) + note}],
                             json_mode=True)
        completions.append(c)
        try:
            output = c.json()
            break
        except (ValueError, json.JSONDecodeError):
            flags.append("malformed_output")
    if output is None:
        flags.append("invalid_output")
        output = {}
    usage = dict(tokens_in=sum(c.tokens_in for c in completions), tokens_out=sum(c.tokens_out for c in completions),
                 latency_ms=sum(c.latency_ms for c in completions), cost=sum(c.cost for c in completions))
    return output, flags, usage


def build_index(reports: list[dict], gateway: Gateway, cache: Path | None = None) -> dict[str, dict]:
    """The failure type of every past report, checked, saved to `cache` and reused next time."""
    index: dict[str, dict] = {}
    if cache and cache.exists():
        index = json.loads(cache.read_text(encoding="utf-8"))
    todo = [r for r in reports if r["report_id"] not in index]
    for i, r in enumerate(todo, 1):
        text = shown_problem(r)
        output, flags, usage = classify(text, gateway)
        failure, more = checked_failure(output, text)
        index[r["report_id"]] = {"failure": failure, "evidence": str(output.get("evidence", ""))[:200],
                                 "model_failure": str(output.get("failure", "")), "flags": flags + more, **usage}
        if i % 20 == 0:
            print(f"  indexed {i}/{len(todo)}")
    if cache and todo:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    return index


def process(complaint: dict, reports: list[dict], index: dict[str, dict], gateway: Gateway, tracer: Tracer) -> Result:
    trace = tracer.new_trace()
    shown = candidates(complaint, reports)
    if not shown:
        return Result(complaint["complaint_id"], flags=["unknown_part_number"])
    text = shown_complaint(complaint)
    with tracer.span(trace, "classify", complaint_id=complaint["complaint_id"]) as span:
        output, flags, usage = classify(text, gateway)
        failure, more = checked_failure(output, text)
        span["failure"], span["flags"] = failure, flags + more
    with tracer.span(trace, "select", complaint_id=complaint["complaint_id"]) as span:
        results = select(complaint, failure, shown, index)
        span["results"] = [r["report_id"] for r in results]
    return Result(complaint["complaint_id"], failure, str(output.get("evidence", ""))[:200], results, len(shown),
                  flags + more, **usage)
