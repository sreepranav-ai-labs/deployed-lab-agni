"""Checks that code runs around the model (Chapters 6, 10 and 11).

The model answers one narrow question about one short text: what failure does it describe? It answers
it once for every past report, when the index is built, and once for each new complaint. Code does the
rest:

  evidence    the words the model quotes must be in the text it read, and must name the defect, not
              only the part family; otherwise its answer is not used
  candidates  past reports are chosen by part family through the 2023 renumbering table, so a report
              filed under a part's old number is still found
  matching    code returns past reports of the same family and the same failure type, newest first,
              at most three; a complaint of type "other" has no similar case
  customers   a report from another vehicle manufacturer is marked internal only: it may guide the
              engineer, and must never be copied into this customer's report
"""

from __future__ import annotations

import csv
import re
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
MAX_RESULTS = 3
FAILURES = ("porosity", "crack", "bore", "burr", "corrosion", "leak", "other")
FAMILY_WORDS = {"gearbox", "housing", "getriebegehäuse", "carcasa", "transmisión", "steering", "knuckle",
                "achsschenkel", "muñón", "dirección", "engine", "bracket", "motorhalter", "soporte", "motor",
                "water", "pump", "body", "wasserpumpengehäuse", "cuerpo", "bomba", "agua", "differential",
                "carrier", "differentialträger", "portadiferencial", "drive", "flange", "antriebsflansch",
                "brida", "parts", "affected", "teile", "betroffen", "piezas", "afectadas", "complaint",
                "reklamation", "batch", "charge", "assembly", "line", "please", "investigate", "bitte",
                "ursachenanalyse"}


def load_renumbering(path: Path = DATA / "part_renumbering.csv") -> dict[str, str]:
    """Every part number, old or new, mapped to its part family."""
    family = {}
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            family[row["old_number"]] = row["family"]
            family[row["new_number"]] = row["family"]
    return family


FAMILY_OF = load_renumbering()


def family_of(part_number: str) -> str | None:
    return FAMILY_OF.get(part_number.strip())


def candidates(complaint: dict, reports: list[dict]) -> list[dict]:
    """Past reports for the same part family, under either numbering, newest first."""
    fam = family_of(complaint["part_number"])
    if fam is None:
        return []
    same = [r for r in reports if family_of(r["part_number"]) == fam]
    return sorted(same, key=lambda r: (-r["year"], r["report_id"]))


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-zäöüßáéíóúñ]{4,}", text.lower()))


def shown_problem(r: dict) -> str:
    """A past report's problem as the model reads it: no part number, no quantity."""
    text = r["problem"].replace(r["part_number"], "").split(";")[0]
    return " ".join(text.split()).rstrip(" .")


def shown_complaint(c: dict) -> str:
    """A complaint as the model reads it: no part number."""
    return " ".join(c["text"].replace(c["part_number"], "").split())


def grounded(evidence: str, text: str, share: float = 0.85) -> bool:
    """True if the evidence, or nearly all of it word for word, appears in the text."""
    ev = " ".join(str(evidence or "").split()).lower().strip(" .\"'")
    tx = " ".join(text.split()).lower()
    if len(ev) < 3:
        return False
    if ev in tx:
        return True
    m = SequenceMatcher(None, ev, tx, autojunk=False).find_longest_match(0, len(ev), 0, len(tx))
    return m.size >= max(10, int(share * len(ev)))


def names_the_defect(evidence: str) -> bool:
    """The quote must say something about the failure, not only the part family or the paperwork."""
    return bool(tokens(evidence) - FAMILY_WORDS)


def checked_failure(output: dict, text: str) -> tuple[str, list[str]]:
    """The model's failure type if its answer can be used, else "unknown", with the reason."""
    failure = str(output.get("failure", "")).strip().lower()
    if failure not in FAILURES:
        return "unknown", ["failure_not_in_glossary"]
    if failure == "other":
        return "other", []
    ev = str(output.get("evidence", ""))
    if not grounded(ev, text):
        return "unknown", ["evidence_not_in_text"]
    if not names_the_defect(ev):
        return "unknown", ["evidence_names_no_defect"]
    return failure, []


def select(complaint: dict, failure: str, shown: list[dict], index: dict[str, dict]) -> list[dict]:
    """Past reports of the same family and the same failure, newest first, at most three, labelled."""
    if failure in ("other", "unknown"):
        return []
    out = []
    for r in shown:
        if index.get(r["report_id"], {}).get("failure") == failure:
            out.append({"report_id": r["report_id"], "language": r["language"], "plant": r["plant"],
                        "year": r["year"], "internal_only": r["customer"] != complaint["customer"],
                        "evidence": index[r["report_id"]].get("evidence", "")})
        if len(out) == MAX_RESULTS:
            break
    return out
