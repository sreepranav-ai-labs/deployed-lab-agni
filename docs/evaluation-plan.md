# Evaluation Plan: Agni Components Similar Incidents

*Template: Appendix B.4. From Chapter 13.*

## Splits
- **dev** (30 complaints): change prompts and code against this split only.
- **golden** (60 complaints): score once per change.
- The 81 past reports are shared, as they would be in the plant.

## Measures
| Measure | Why | Gate (local model) |
| --- | --- | --- |
| Recall at 3 | A similar past case among the three results | at least 0.90 |
| Precision | A wrong suggestion costs an engineer time and trust | at least 0.85 |
| No similar case, when there is none | The nearest wrong case is worse than none | at least 0.75 |
| Worst slice recall | Old part numbers, other languages, other wordings | at least 0.80 |
| Unmarked other-customer reports | Customer data must stay separate | 0 |

## Results
| Run | Recall at 3 | Precision | No similar case | Worst slice | Notes |
| --- | --- | --- | --- | --- | --- |
| Old keyword search, all reports | 0.31 | 0.14 | 0.00 | 0.00 | 0.25 where the history is all in German or Spanish, 0.00 where it is filed under old part numbers; always suggested something |
| Keyword matches within the part family (first design) | 0.27 | 0.92 | 1.00 | 0.00 | Renumbering table finds the right family; keywords still cannot read other languages or wordings |
| Local model, first design, dev 10 | 0.44 | 0.46 | 1.00 | 0.00 | Shown 13 reports by id, the model often recognised the right one but attached another report's id |
| First design, update 1 (numbered list), dev 30 | 0.92 | 0.85 | 0.75 | 0.50 | Fewer binding errors; the prompt's one example (porosity) pulled burr, leak and coating complaints towards porosity |
| First design, update 2 (glossary), dev 30 | 0.92 | 0.90 | 0.75 | 0.50 | German complaints fixed; a weight complaint misread as "oversize bore"; two crack quotes attached to the wrong numbers |
| First design, update 3 (quote checks), dev 30 | 0.96 | 0.97 | 1.00 | 0.75 | One German complaint still matched to the wrong report with the wrong quote |
| Index design, keyword stand-in, golden 60 | 0.50 | 1.00 | 1.00 | 0.00 | Every English report indexed correctly, every German and Spanish report as "other" |
| Index design, local model, dev 30 | 0.96 | 0.96 | 1.00 | 0.83 | Gate passed. Index accuracy: English 1.00, German 1.00, Spanish 0.67 |
| **Index design, local model, golden 60, scored once** | **0.94** | **0.98** | **1.00** | **0.83** | **Gate passed. Wrong suggestions came only from Spanish "barreno" (bore) indexed as burr; three corrosion complaints got an answer outside the glossary, which code refused, so no results rather than wrong ones; about 2.4 s per complaint** |

## What changed, and why
1. **One long list was the wrong shape for a small model.** Shown a complaint and thirteen past reports, the model recognised the right report but attached another's id, and one example in the prompt pulled unrelated failures towards it. Numbering the list, adding a glossary and checking every quote helped, but each fix exposed the next slip.
2. **Enrich at index time, match in code.** The model now answers one narrow question about one short text: what failure does this describe? It answers once for each past report, when the index is built, and once for each complaint. Code matches by part family and failure type. This is Chapter 10's advice to enrich documents when they are indexed rather than when they are queried, and it is the decision-model pattern from Chapter 7: the model judges, code compares.
3. **Measure the index, per language.** Retrieval can only be as good as the index under it. The evaluation scores the index separately for English, German and Spanish reports; on the reference run, Spanish was the weak language (0.67), and every wrong suggestion on the golden set came from it. The index prompt was not tuned against these reports, because golden complaints draw on the same history.
4. **A quote is checked against the text it claims to come from.** A weight complaint was once read as "oversize bore" with a quote that was not in the complaint. Every answer, for a report or a complaint, is used only if its quote is in the text the model read and names the defect, not just the part family.
