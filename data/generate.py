"""Generate the synthetic Agni Components quality-investigation dataset.

    python data/generate.py

Writes:
  reports.jsonl              past 8D investigation reports from three plants, in English, German and Spanish
  report_labels.jsonl        the failure type of each past report, to score the index
  part_renumbering.csv       old part numbers and the numbers that replaced them in 2023
  complaints_{dev,golden}.jsonl   new defect complaints from vehicle manufacturers
  labels_{dev,golden}.jsonl       which past reports are genuinely similar to each complaint

Everything here is invented. Customers are identified by letters, plants by region. A past report is
"similar" to a complaint when it concerns the same part family and the same failure mode.

Planted quirks (Chapter 6 and Chapter 10):
  plain              the complaint uses the same words as an English past report
  renumbered         the similar reports carry the part's old number; the complaint uses the new one
  cross_language     every similar report is in German or Spanish; the complaint is in English
  different_wording  the plants described the same failure in different words ("blowholes", "porosity")
  german_complaint   the complaint itself is in German
  no_match           the failure has never been seen on this part family: the right answer is "no similar case"
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from deployed_kit.synth import Synth

SEED = 7171
OUT = Path(__file__).resolve().parent
S = Synth(SEED)

PLANTS = {"de": "Werk Nord (Germany)", "es": "Planta Bajío (Mexico)", "en": "Pune Plant (India)"}
CUSTOMERS = ["Customer K", "Customer L", "Customer M"]
FAMILIES = {  # family: (English name, German name, Spanish name, old prefix, new prefix)
    "housing": ("gearbox housing", "Getriebegehäuse", "carcasa de transmisión", "GH", "AGC-H"),
    "knuckle": ("steering knuckle", "Achsschenkel", "muñón de dirección", "SK", "AGC-K"),
    "bracket": ("engine bracket", "Motorhalter", "soporte de motor", "EB", "AGC-B"),
    "pump": ("water pump body", "Wasserpumpengehäuse", "cuerpo de bomba de agua", "WP", "AGC-P"),
    "carrier": ("differential carrier", "Differentialträger", "portadiferencial", "DC", "AGC-D"),
    "flange": ("drive flange", "Antriebsflansch", "brida de transmisión", "DF", "AGC-F"),
}

# Each failure mode: wordings per language (first is the usual one), and a root cause and action per language.
MODES = {
    "porosity": {
        "en": ["porosity in the casting", "blowholes in the casting", "gas holes found after machining"],
        "de": ["Porosität im Gussteil", "Gasblasen im Gussteil", "Lunker nach der Bearbeitung"],
        "es": ["porosidad en la pieza fundida", "sopladuras en la pieza fundida", "poros detectados después del maquinado"],
        "cause": {"en": "Degassing unit on furnace 2 was not run before pouring; hydrogen content too high.",
                  "de": "Entgasungsanlage an Ofen 2 vor dem Abguss nicht betrieben; Wasserstoffgehalt zu hoch.",
                  "es": "La unidad de desgasificación del horno 2 no se operó antes del vaciado; contenido de hidrógeno demasiado alto."},
        "action": {"en": "Degassing interlocked with the pour cycle; hydrogen checked every shift.",
                   "de": "Entgasung mit dem Gießzyklus verriegelt; Wasserstoff in jeder Schicht geprüft.",
                   "es": "Desgasificación enclavada con el ciclo de vaciado; hidrógeno verificado en cada turno."},
    },
    "crack": {
        "en": ["crack at the mounting boss", "hairline fracture near the mounting boss", "fracture line visible after dye test"],
        "de": ["Riss am Befestigungsauge", "Haarriss nahe dem Befestigungsauge", "Rissanzeige nach der Farbeindringprüfung"],
        "es": ["grieta en el buje de montaje", "fisura cerca del buje de montaje", "línea de fractura visible tras la prueba de tintes"],
        "cause": {"en": "Die temperature too low after a mould change; parts cooled unevenly.",
                  "de": "Formtemperatur nach einem Formwechsel zu niedrig; ungleichmäßige Abkühlung der Teile.",
                  "es": "Temperatura del molde demasiado baja tras un cambio de molde; enfriamiento desigual de las piezas."},
        "action": {"en": "Die preheating checklist added to mould change; first-off parts crack tested.",
                   "de": "Vorwärm-Checkliste beim Formwechsel eingeführt; Erstteile auf Risse geprüft.",
                   "es": "Lista de precalentamiento agregada al cambio de molde; primeras piezas probadas contra grietas."},
    },
    "bore": {
        "en": ["bore diameter out of tolerance", "oversize bore on the main bearing seat", "bearing seat bore measured above maximum"],
        "de": ["Bohrungsdurchmesser außerhalb der Toleranz", "Lagersitzbohrung zu groß", "Lagersitzbohrung über dem Höchstmaß gemessen"],
        "es": ["diámetro del barreno fuera de tolerancia", "barreno sobredimensionado en el asiento del rodamiento", "barreno del asiento medido por encima del máximo"],
        "cause": {"en": "Boring tool worn beyond its life; tool change counter had been reset by mistake.",
                  "de": "Bohrwerkzeug über die Standzeit hinaus verschlissen; Werkzeugwechselzähler versehentlich zurückgesetzt.",
                  "es": "Herramienta de mandrinado desgastada más allá de su vida útil; el contador de cambio se reinició por error."},
        "action": {"en": "Tool life monitored by the machine controller; counter reset needs a supervisor.",
                   "de": "Standzeit durch die Maschinensteuerung überwacht; Zählerrücksetzung nur durch Meister.",
                   "es": "Vida de herramienta vigilada por el control de la máquina; reinicio del contador solo por supervisor."},
    },
    "burr": {
        "en": ["burr on the machined edge", "sharp edge left after machining", "loose chips and burrs in the oil channel"],
        "de": ["Grat an der bearbeiteten Kante", "scharfe Kante nach der Bearbeitung", "lose Späne und Grate im Ölkanal"],
        "es": ["rebaba en el borde maquinado", "borde filoso después del maquinado", "virutas sueltas y rebabas en el canal de aceite"],
        "cause": {"en": "Deburring brush worn; brush wear not part of the daily check.",
                  "de": "Entgratbürste verschlissen; Bürstenverschleiß nicht Teil der täglichen Prüfung.",
                  "es": "Cepillo de desbarbado desgastado; el desgaste no formaba parte de la revisión diaria."},
        "action": {"en": "Brush wear added to the daily check; washing pressure raised.",
                   "de": "Bürstenverschleiß in die tägliche Prüfung aufgenommen; Waschdruck erhöht.",
                   "es": "Desgaste del cepillo agregado a la revisión diaria; presión de lavado aumentada."},
    },
    "corrosion": {
        "en": ["corrosion on machined surfaces", "rust spots after shipping", "white corrosion on the sealing face"],
        "de": ["Korrosion an bearbeiteten Flächen", "Rostflecken nach dem Transport", "Weißrost an der Dichtfläche"],
        "es": ["corrosión en superficies maquinadas", "manchas de óxido después del envío", "corrosión blanca en la cara de sellado"],
        "cause": {"en": "Corrosion inhibitor concentration in the final wash had fallen below specification.",
                  "de": "Konzentration des Korrosionsschutzmittels in der Endwäsche unter der Spezifikation.",
                  "es": "La concentración del inhibidor de corrosión en el lavado final estaba por debajo de la especificación."},
        "action": {"en": "Inhibitor concentration measured each shift; packaging with desiccant for sea freight.",
                   "de": "Konzentration in jeder Schicht gemessen; Verpackung mit Trockenmittel für Seefracht.",
                   "es": "Concentración medida en cada turno; empaque con desecante para envío marítimo."},
    },
    "leak": {
        "en": ["leak at pressure test", "fails the helium leak test", "coolant seeps through the casting wall"],
        "de": ["Undichtigkeit bei der Druckprüfung", "fällt bei der Heliumdichtheitsprüfung durch", "Kühlmittel tritt durch die Gusswand aus"],
        "es": ["fuga en la prueba de presión", "no pasa la prueba de fuga con helio", "el refrigerante se filtra por la pared fundida"],
        "cause": {"en": "Impregnation step skipped for one batch after a scheduling change.",
                  "de": "Imprägnierschritt nach einer Planänderung für eine Charge ausgelassen.",
                  "es": "Se omitió el paso de impregnación en un lote tras un cambio de programación."},
        "action": {"en": "Impregnation recorded per batch; leak test results linked to the batch record.",
                   "de": "Imprägnierung je Charge dokumentiert; Dichtheitsergebnisse mit dem Chargenprotokoll verknüpft.",
                   "es": "Impregnación registrada por lote; resultados de fuga vinculados al registro del lote."},
    },
}
NEW_MODES = {  # failure modes with no history anywhere: complaints only
    "marking": ["unreadable laser code", "missing laser marking"],
    "paint": ["paint peeling from the outer surface", "coating adhesion failure"],
    "weight": ["part weight above the drawing limit", "parts heavier than the drawing specification"],
}
DE_COMPLAINT = "Reklamation: {defect} am {fam} {pn}, Charge {batch}. {n} Teile betroffen, bitte Ursachenanalyse."
EN_COMPLAINT = "Complaint: {defect} on {fam} {pn}, batch {batch}. {n} parts affected at our assembly line; please investigate."


def part_numbers(family: str) -> tuple[str, str]:
    """The 2023 renumbering changed every digit, so the old number cannot be guessed from the new one."""
    _, _, _, old, new = FAMILIES[family]
    return f"{old}-{S.rng.randint(1000, 9999)}", f"{new}-{S.rng.randint(10000, 99999)}"


PARTS = {f: [part_numbers(f) for _ in range(3)] for f in FAMILIES}  # three parts per family: (old, new)


def report(rid: int, family: str, mode: str, lang: str, wording: int, old_number: bool) -> dict:
    en, de, es, *_ = FAMILIES[family]
    fam_name = {"en": en, "de": de, "es": es}[lang]
    old, new = S.pick(PARTS[family])
    pn = old if old_number else new
    year = S.rng.randint(2016, 2022) if old_number else S.rng.randint(2023, 2026)
    defect = MODES[mode][lang][wording]
    n = S.rng.randint(12, 900)
    problem = {"en": f"{defect.capitalize()} on {fam_name} {pn}; {n} parts affected.",
               "de": f"{defect} am {fam_name} {pn}; {n} Teile betroffen.",
               "es": f"{defect.capitalize()} en {fam_name} {pn}; {n} piezas afectadas."}[lang]
    return {"report_id": f"8D-{rid:04d}", "plant": PLANTS[lang], "language": lang, "customer": S.pick(CUSTOMERS),
            "year": year, "part_number": pn, "problem": problem, "root_cause": MODES[mode]["cause"][lang],
            "corrective_action": MODES[mode]["action"][lang], "_family": family, "_mode": mode}


def build_history() -> list[dict]:
    """About a hundred past reports. Some family/mode pairs have no history at all."""
    reports, rid = [], 1
    for family in FAMILIES:
        for mode in MODES:
            if S.chance(0.2):
                continue  # this failure has never happened on this family
            for _ in range(S.rng.randint(1, 5)):
                reports.append(report(rid, family, mode, S.pick(["en", "de", "es"]), S.rng.randint(0, 2), S.chance(0.5)))
                rid += 1
    return reports


def similar(reports, family, mode):
    return [r for r in reports if r["_family"] == family and r["_mode"] == mode]


def complaint(cid: str, family: str, defect: str, lang: str = "en") -> dict:
    en, de, *_ = FAMILIES[family]
    _, new = S.pick(PARTS[family])
    batch = f"{S.rng.randint(24, 26)}{S.rng.randint(10, 52):02d}-{S.rng.randint(1, 9)}"
    tmpl = DE_COMPLAINT if lang == "de" else EN_COMPLAINT
    text = tmpl.format(defect=defect, fam=de if lang == "de" else en, pn=new, batch=batch, n=S.rng.randint(3, 400))
    return {"complaint_id": cid, "customer": S.pick(CUSTOMERS), "part_number": new, "language": lang, "text": text}


def pick_case(reports, quirk):
    """Find a family/mode whose history fits the quirk, and the wording to use."""
    pairs = [(f, m) for f in FAMILIES for m in MODES if similar(reports, f, m)]
    S.rng.shuffle(pairs)
    for f, m in pairs:
        sims = similar(reports, f, m)
        langs = {r["language"] for r in sims}
        olds = all(r["part_number"].split("-")[0] == FAMILIES[f][3] for r in sims)
        if quirk == "plain" and "en" in langs:
            used = [r for r in sims if r["language"] == "en"][0]
            return f, m, MODES[m]["en"][next(i for i, w in enumerate(MODES[m]["en"]) if w.lower() in used["problem"].lower())], "en"
        if quirk == "renumbered" and olds:
            return f, m, MODES[m]["en"][0], "en"
        if quirk == "cross_language" and "en" not in langs:
            return f, m, MODES[m]["en"][0], "en"
        if quirk == "different_wording" and "en" in langs:
            used = {i for i, w in enumerate(MODES[m]["en"]) for r in sims if r["language"] == "en" and w.lower() in r["problem"].lower()}
            free = [i for i in range(3) if i not in used]
            if free:
                return f, m, MODES[m]["en"][free[0]], "en"
        if quirk == "german_complaint" and "de" not in langs:
            return f, m, MODES[m]["de"][0], "de"
    raise RuntimeError(f"no case fits {quirk}")


PLAN = {"plain": (6, 12), "renumbered": (6, 12), "cross_language": (6, 12), "different_wording": (4, 8),
        "german_complaint": (4, 8), "no_match": (4, 8)}


def build_split(reports, split, prefix):
    rows = []
    for quirk, (n_dev, n_gold) in PLAN.items():
        for _ in range(n_dev if split == "dev" else n_gold):
            if quirk == "no_match":
                family = S.pick(list(FAMILIES))
                rows.append((quirk, family, None, S.pick(S.pick(list(NEW_MODES.values()))), "en"))
            else:
                family, mode, defect, lang = pick_case(reports, quirk)
                rows.append((quirk, family, mode, defect, lang))
    S.rng.shuffle(rows)
    complaints, labels = [], []
    for i, (quirk, family, mode, defect, lang) in enumerate(rows, 1):
        cid = f"{prefix}-{i:03d}"
        complaints.append(complaint(cid, family, defect, lang))
        rel = sorted(r["report_id"] for r in similar(reports, family, mode)) if mode else []
        labels.append({"complaint_id": cid, "relevant": rel, "family": family, "mode": mode or "new", "quirk": quirk})
    return complaints, labels


def write(name: str, rows: list[dict]) -> None:
    with (OUT / name).open("w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def main() -> None:
    reports = build_history()
    write("reports.jsonl", [{k: v for k, v in r.items() if not k.startswith("_")} for r in reports])
    write("report_labels.jsonl", [{"report_id": r["report_id"], "failure": r["_mode"]} for r in reports])
    with (OUT / "part_renumbering.csv").open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["old_number", "new_number", "family"])
        for f, parts in PARTS.items():
            for old, new in parts:
                w.writerow([old, new, f])
    for split, prefix in (("dev", "C-D"), ("golden", "C-G")):
        complaints, labels = build_split(reports, split, prefix)
        write(f"complaints_{split}.jsonl", complaints)
        write(f"labels_{split}.jsonl", labels)
        print(f"{split}: {len(complaints)} complaints")
    print(f"history: {len(reports)} reports")


if __name__ == "__main__":
    main()
