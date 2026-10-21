import json

from deployed_kit import Gateway, Tracer

from agni_lab import data
from agni_lab.baseline import search_alone
from agni_lab.checks import (MAX_RESULTS, candidates, checked_failure, family_of, select, shown_complaint,
                             shown_problem)
from agni_lab.phase1.workflow import build_index, process

REPORTS = data.reports()
BY_ID = {r["report_id"]: r for r in REPORTS}
TRUTH = {l["report_id"]: l["failure"] for l in data.read_jsonl(data.DATA / "report_labels.jsonl")}
PERFECT_INDEX = {rid: {"failure": f, "evidence": ""} for rid, f in TRUTH.items()}


def _all():
    for split in ("dev", "golden"):
        labels = {l["complaint_id"]: l for l in data.labels(split)}
        for c in data.complaints(split):
            yield c, labels[c["complaint_id"]]


def _gateway(reply):
    calls = []

    def fn(messages):
        calls.append(messages)
        r = reply[min(len(calls) - 1, len(reply) - 1)] if isinstance(reply, list) else reply
        return r if isinstance(r, str) else json.dumps(r)

    return Gateway(provider="mock", mock_fn=fn), calls


def test_every_similar_report_is_among_the_candidates_whatever_its_part_number():
    for c, l in _all():
        shown = {r["report_id"] for r in candidates(c, REPORTS)}
        assert set(l["relevant"]) <= shown, c["complaint_id"]


def test_renumbered_parts_are_found_through_the_table():
    c, l = next((c, l) for c, l in _all() if l["quirk"] == "renumbered")
    old = BY_ID[l["relevant"][0]]["part_number"]
    assert old != c["part_number"] and family_of(old) == family_of(c["part_number"])


def test_with_a_right_index_and_a_right_reading_every_complaint_is_answered_correctly():
    # The design itself loses nothing: errors can only come from the model's readings.
    for c, l in _all():
        results = select(c, l["mode"] if l["relevant"] else "other", candidates(c, REPORTS), PERFECT_INDEX)
        got = {r["report_id"] for r in results}
        if l["relevant"]:
            assert got and got <= set(l["relevant"]), c["complaint_id"]
        else:
            assert not got


def test_results_are_same_family_same_failure_at_most_three():
    for c, l in _all():
        if not l["relevant"]:
            continue
        results = select(c, l["mode"], candidates(c, REPORTS), PERFECT_INDEX)
        assert len(results) <= MAX_RESULTS
        for r in results:
            assert TRUTH[r["report_id"]] == l["mode"]
            assert family_of(BY_ID[r["report_id"]]["part_number"]) == family_of(c["part_number"])


def test_other_customers_reports_are_always_marked_internal_only():
    for c, l in _all():
        if l["relevant"]:
            for r in select(c, l["mode"], candidates(c, REPORTS), PERFECT_INDEX):
                assert r["internal_only"] == (BY_ID[r["report_id"]]["customer"] != c["customer"])


def test_an_answer_whose_quote_is_not_in_the_text_is_not_used():
    c, _ = next(_all())
    text = shown_complaint(c)
    assert checked_failure({"failure": "bore", "evidence": "oversize bore"}, "parts heavier than the drawing")[0] == "unknown"
    assert checked_failure({"failure": "crack", "evidence": "invented words"}, text)[0] == "unknown"


def test_a_quote_of_the_part_family_alone_is_not_evidence():
    r = next(r for r in REPORTS if r["language"] == "en")
    family_only = shown_problem(r).rsplit(" on ", 1)[-1]
    assert checked_failure({"failure": TRUTH[r["report_id"]], "evidence": family_only}, shown_problem(r)) == \
        ("unknown", ["evidence_names_no_defect"])


def test_a_failure_type_outside_the_glossary_is_not_used():
    assert checked_failure({"failure": "fatigue", "evidence": "x"}, "x")[0] == "unknown"


def test_unknown_or_other_means_no_similar_case():
    c, l = next((c, l) for c, l in _all() if l["relevant"])
    shown = candidates(c, REPORTS)
    assert select(c, "unknown", shown, PERFECT_INDEX) == [] and select(c, "other", shown, PERFECT_INDEX) == []


def test_the_model_never_sees_part_numbers_or_quantities():
    gw, calls = _gateway({"failure": "other", "evidence": ""})
    c, _ = next(_all())
    process(c, REPORTS, PERFECT_INDEX, gw, Tracer(None))
    build_index(REPORTS[:5], gw)
    for m in calls:
        text = m[-1]["content"]
        assert c["part_number"] not in text
        assert not any(r["part_number"] in text for r in REPORTS[:5])


def test_the_index_is_built_once_and_reused(tmp_path):
    gw, calls = _gateway({"failure": "porosity", "evidence": "porosity"})
    cache = tmp_path / "index.json"
    build_index(REPORTS[:4], gw, cache)
    first = len(calls)
    build_index(REPORTS[:4], gw, cache)
    assert first == 4 and len(calls) == first


def test_malformed_output_is_retried_then_returns_nothing():
    c, l = next((c, l) for c, l in _all() if l["relevant"])
    gw, calls = _gateway(["not json", "still not json"])
    result = process(c, REPORTS, PERFECT_INDEX, gw, Tracer(None))
    assert len(calls) == 2 and result.results == [] and "invalid_output" in result.flags


def test_answer_key_is_consistent():
    for c, l in _all():
        for rid in l["relevant"]:
            assert family_of(BY_ID[rid]["part_number"]) == family_of(c["part_number"]) and TRUTH[rid] == l["mode"]
        if l["quirk"] == "cross_language":
            assert all(BY_ID[rid]["language"] != "en" for rid in l["relevant"])
        if l["quirk"] == "no_match":
            assert l["relevant"] == []


def test_the_old_search_misses_reports_filed_under_old_numbers():
    misses = [not (set(search_alone(c, REPORTS)) & set(l["relevant"])) for c, l in _all() if l["quirk"] == "renumbered"]
    assert all(misses)
