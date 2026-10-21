# Agni Components lab: similar quality incidents

A companion lab for *Deployed: How Forward Deployed Engineers Take Frontier AI Into Production* by Venkata Ramana Sudhakar Polavarapu. Part of [Sree Pranav AI Labs](https://github.com/sreepranav-ai-labs).

## The situation

Agni Components casts and machines parts for vehicle manufacturers at plants in Germany, Mexico and India. When a customer reports a defect, the clock starts: containment within a day, root cause within weeks. The fastest route to a root cause is often a past investigation of the same failure, but those reports were written at three plants, in German, Spanish and English, and the parts were renumbered in 2023. The keyword search the engineers have finds a past case only when it was written in the same language, with the same words, under the same part number.

Your job is to put the past investigations that matter in front of the quality engineer, whatever language they were written in, and to say so plainly when there are none.

## What this lab builds

| Milestone | What you get | Book chapters |
| --- | --- | --- |
| **m1-retrieve** (this release) | Similar past investigations for a new complaint, across plants, languages and part renumbering, with quoted evidence and customer separation | 6, 10, 13 |
| m2-investigate | An investigation agent that walks parts, suppliers, process changes and maintenance records, and drafts a root-cause hypothesis for the engineer | 8, 10 |
| m3-databricks | The same system on Databricks, with Unity Catalog, Vector Search and MLflow evaluation | 5, 14 |

## Who decides

- **The model** answers one narrow question about one short text: what failure does this describe? When the index is built, it reads each past report's problem on its own, in its own language. For each new complaint, it reads the complaint. Each time it names a failure type from the plants' glossary and quotes the words that show it.
- **Code** checks every quote: it must be in the text the model read, and it must name the defect, not just the part family. Otherwise the answer is not used. Code then does the matching: past reports of the same part family, found through the 2023 renumbering table, and the same failure type, newest first, at most three. It marks any report from another vehicle manufacturer as internal only: it can guide the engineer, and must never be copied into this customer's report.
- **The quality engineer** leads the investigation. Every conclusion is theirs.

The index is built once, one short call per past report, and saved under `runs/index/`, so later runs reuse it. Unit tests prove that every similar report is among the candidates whatever its part number, that with right readings every complaint gets the right answer, and that other customers' reports are always marked.

## Run it

```bash
git clone https://github.com/sreepranav-ai-labs/deployed-lab-kit
git clone https://github.com/sreepranav-ai-labs/deployed-lab-agni
cd deployed-lab-agni
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ../deployed-lab-kit -e ".[dev]"
```

On Windows, one command runs the tests, the run and the gate (unblock the script once first):

```powershell
Unblock-File .\scripts\check.ps1
.\scripts\check.ps1                                              # keyword baseline
$env:LAB_PROVIDER="ollama"; $env:LAB_MODEL="qwen2.5:7b"
.\scripts\check.ps1 -Split dev -Gate local_model -Limit 10       # quick check
.\scripts\check.ps1 -Split dev -Gate local_model                 # full dev split
.\scripts\check.ps1 -Split golden -Gate local_model              # once, at the end
python evals/show_errors.py --run runs/local_model-dev --split dev   # what it got wrong, and why
# After changing the prompt, delete runs\index so the index is rebuilt with it
```

## What you will see

The old keyword search, run over every past report, found a similar case for 31% of the golden complaints that had one. Six in seven of its suggestions were wrong (precision 0.14) and it never once said "no similar case". It helped with only a quarter of the complaints whose history is all in German or Spanish, and with none of those whose history is filed under old part numbers.

The same design with an English keyword list in place of the model makes every suggestion right (precision 1.00) and finds half the cases, but it cannot read the German and Spanish reports at all: they make up nearly two-thirds of the history, and every one of them is left out of the index.

On a Windows laptop with `qwen2.5:7b`, the reference run on the golden set found a similar past case in the top three for 94% of complaints that had one, and 98% of its suggestions were right. It said "no similar case" for every complaint that had no history, and handled old part numbers and other plants' wording without a miss, at about 2.4 seconds per complaint. Its weak spot was Spanish: the index classified every English and German report correctly but only two in three Spanish ones, reading "barreno" (bore) as a burr. `docs/evaluation-plan.md` records the first design, why it was replaced, and every run.

The model's target, in `evals/thresholds.json`: a similar report among the top three for at least 90% of complaints that have one, at least 85% of suggestions right, "no similar case" for at least three in four complaints that have none, at least 80% in the hardest slice, and no other customer's report left unmarked.

## Exercises

1. Run the baseline and read `by_quirk`. Which engineers does a recall of 27% leave without help?
2. Read `candidates()` in `src/agni_lab/checks.py`. A report's part number is missing from the renumbering table. What happens, and how would you find out before an engineer does?
3. Run a local model and read the `index` section. Which language is weakest, and which words did the model confuse? Try a larger or multilingual model through the gateway, delete `runs\index` so the index is rebuilt, and compare.
4. An engineer asks for ten results instead of three, "just in case". What would you measure before agreeing?

## Running on a cloud platform

The lab runs locally so that anyone can reproduce it. In the book, Agni runs on Databricks. The kit's [cloud paths guide](https://github.com/sreepranav-ai-labs/deployed-lab-kit/blob/main/docs/cloud-paths.md) maps each part of this lab to its Databricks equivalent and shows how to point the gateway at a hosted model. Those settings are not yet tested with this lab; the m3-databricks milestone will build and test the full path.

## Licences

Code: MIT (`LICENSE`). Documentation and synthetic data: CC BY 4.0. All data is synthetic: customers are identified only by letters, and plants by region. German and Spanish reports are written for the lab; native speakers are welcome to suggest more natural phrasing.
