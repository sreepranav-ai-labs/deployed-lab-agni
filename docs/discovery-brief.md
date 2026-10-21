# Discovery Brief: Agni Components Similar Incidents

*Template: Appendix B.1.*

## The situation
Each new complaint starts an investigation against a customer's deadline. Past investigations of the same failure are the fastest route to a root cause, but they sit in three languages across three plants, and the 2023 part renumbering broke every search by part number. In practice engineers ask the two or three senior colleagues who remember.

## What the plant quality managers asked for
"Show the engineer the old cases that matter, in any language, without making them read fifty reports."

## What we agreed
For each new complaint, the system returns at most three past investigations of the same failure on the same part family, each with a quoted reason, or says there is no similar case. Reports from other customers are shown to the engineer as internal only. The engineer leads the investigation; the system never drafts or submits anything to a customer in this phase.

## Who decides what
| Decision | Who |
| --- | --- |
| Which past reports belong to the same part family, under old and new numbers | Code, from the renumbering table |
| Which of those describe the same failure, with quoted evidence | The model |
| Whether each result is real, quoted and correctly labelled for customer | Code |
| Root cause, containment and the customer report | The quality engineer |

## Measures of success
- A similar report in the top three for at least 90% of complaints that have one
- At least 85% of suggestions right
- "No similar case" for complaints with no history
- No other customer's report shown unmarked
