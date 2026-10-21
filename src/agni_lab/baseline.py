"""The search the engineers had before, and a keyword stand-in for the model.

`search_alone` is what the old search did: score every report by shared words, add a bonus for the
exact part number, return the top three. It cannot read across languages, and it misses reports filed
under a part's old number.

`mock_model` stands in for a model in tests and CI. It names a failure type from English keywords only,
so German and Spanish reports and complaints come out as "other": the same blindness as the old search,
now inside the new design.
"""

from __future__ import annotations

import json
import re

from .checks import tokens

GENERIC = {"complaint", "parts", "affected", "assembly", "line", "please", "investigate", "batch", "found",
           "teile", "betroffen", "reklamation", "bitte", "ursachenanalyse", "charge", "piezas", "afectadas",
           "housing", "gearbox", "steering", "knuckle", "engine", "bracket", "water", "pump", "body",
           "differential", "carrier", "drive", "flange"}
KEYWORDS = [("porosity", r"porosity|blowholes?|gas holes?"), ("crack", r"crack|fracture"), ("bore", r"\bbore\b"),
            ("burr", r"burrs?|sharp edge|chips"), ("corrosion", r"corrosion|rust"), ("leak", r"leak|seeps?")]


def overlap(a: str, b: str) -> int:
    return len((tokens(a) - GENERIC) & (tokens(b) - GENERIC))


def search_alone(complaint: dict, reports: list[dict], k: int = 3) -> list[str]:
    scored = []
    for r in reports:
        score = overlap(complaint["text"], r["problem"]) + (5 if r["part_number"] == complaint["part_number"] else 0)
        if score > 0:
            scored.append((-score, r["report_id"]))
    return [rid for _, rid in sorted(scored)[:k]]


def mock_model(messages: list[dict]) -> str:
    text = messages[-1]["content"].split("Text:\n", 1)[1]
    for failure, pattern in KEYWORDS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return json.dumps({"failure": failure, "evidence": text[m.start():m.end()]})
    return json.dumps({"failure": "other", "evidence": ""})
