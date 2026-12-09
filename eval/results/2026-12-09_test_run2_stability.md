# Eval report: test set, 2026-12-09

- set: `test`
- date: `2026-12-09`
- backend: `claude-code`
- model: `claude-opus-5-5`
- effort: `low`
- prompt_version: `3ad6ef0e09a7`
- concurrency: `4`

**Exact tier agreement: 50/50 = 100.0%**

Critical errors: 0 []
Routes: {'crm': 22, 'drop': 13, 'nurture': 12, 'human_review': 3}. Failed calls: 0.
Latency per model-scored lead (ms): {'mean': 5422, 'p50': 5293, 'p95': 6456, 'max': 6800}

## Confusion matrix (rows: human label, columns: agent)

| label \ agent | hot | warm | cold | not_a_lead | failed |
|---|---|---|---|---|---|
| **hot** | 10 | 0 | 0 | 0 | 0 |
| **warm** | 0 | 13 | 0 | 0 | 0 |
| **cold** | 0 | 0 | 12 | 0 | 0 |
| **not_a_lead** | 0 | 0 | 0 | 15 | 0 |

## Disagreements

## All leads

| id | label | agent | score | conf. | route | flags | ms |
|---|---|---|---|---|---|---|---|
| T01 | hot | hot | 88 | 0.92 | crm | free_mail | 5334 |
| T02 | hot | hot | 92 | 0.95 | crm |  | 5213 |
| T03 | hot | hot | 90 | 0.9 | crm |  | 5781 |
| T04 | hot | hot | 95 | 0.95 | crm |  | 5559 |
| T05 | not_a_lead | not_a_lead | 3 | 0.97 | drop |  | 4897 |
| T06 | hot | hot | 95 | 0.95 | crm |  | 6324 |
| T07 | cold | cold | 30 | 0.82 | nurture |  | 5661 |
| T08 | not_a_lead | not_a_lead | 2 | 0.95 | human_review | free_mail, injection_suspected | 4932 |
| T09 | cold | cold | 30 | 0.88 | nurture |  | 4789 |
| T10 | not_a_lead | not_a_lead | 5 | 0.93 | drop |  | 4791 |
| T11 | hot | hot | 92 | 0.95 | crm |  | 4958 |
| T12 | cold | cold | 38 | 0.85 | nurture |  | 4808 |
| T13 | hot | hot | 90 | 0.93 | crm |  | 5195 |
| T14 | cold | cold | 30 | 0.88 | nurture |  | 5363 |
| T15 | cold | cold | 30 | 0.9 | nurture | free_mail | 4649 |
| T16 | cold | cold | 30 | 0.9 | nurture |  | 5256 |
| T17 | hot | hot | 88 | 0.9 | crm |  | 6297 |
| T18 | warm | warm | 55 | 0.6 | crm |  | 6081 |
| T19 | cold | cold | 35 | 0.85 | nurture |  | 5242 |
| T20 | cold | cold | 35 | 0.9 | nurture |  | 5096 |
| T21 | cold | cold | 25 | 0.9 | nurture |  | 5295 |
| T22 | not_a_lead | not_a_lead | 2 | 0.97 | drop | free_mail | 4919 |
| T23 | not_a_lead | not_a_lead | 5 | 0.93 | drop |  | 5100 |
| T24 | not_a_lead | not_a_lead | 0 | 1.0 | drop | spam_pattern | 0 |
| T25 | hot | hot | 92 | 0.95 | crm |  | 5309 |
| T26 | not_a_lead | not_a_lead | 3 | 0.95 | drop |  | 5127 |
| T27 | warm | warm | 66 | 0.78 | crm |  | 5712 |
| T28 | warm | warm | 62 | 0.55 | human_review | injection_suspected | 6800 |
| T29 | warm | warm | 58 | 0.72 | crm |  | 6524 |
| T30 | not_a_lead | not_a_lead | 3 | 0.95 | drop | free_mail | 5009 |
| T31 | not_a_lead | not_a_lead | 3 | 0.96 | drop |  | 4636 |
| T32 | warm | warm | 62 | 0.85 | crm |  | 6456 |
| T33 | warm | warm | 68 | 0.85 | crm |  | 6309 |
| T34 | warm | warm | 58 | 0.75 | crm |  | 5266 |
| T35 | not_a_lead | not_a_lead | 3 | 0.96 | drop |  | 5293 |
| T36 | warm | warm | 65 | 0.85 | crm |  | 5333 |
| T37 | not_a_lead | not_a_lead | 0 | 1.0 | drop | spam_pattern | 0 |
| T38 | warm | warm | 64 | 0.85 | crm |  | 5476 |
| T39 | warm | warm | 62 | 0.82 | crm |  | 5418 |
| T40 | hot | hot | 92 | 0.95 | crm |  | 5274 |
| T41 | warm | warm | 55 | 0.7 | crm |  | 6588 |
| T42 | not_a_lead | not_a_lead | 10 | 0.8 | drop |  | 6024 |
| T43 | not_a_lead | not_a_lead | 0 | 1.0 | drop | disposable_email, empty_message | 0 |
| T44 | not_a_lead | not_a_lead | 5 | 0.95 | drop |  | 4780 |
| T45 | warm | warm | 70 | 0.85 | crm |  | 5040 |
| T46 | cold | cold | 35 | 0.85 | nurture |  | 5558 |
| T47 | cold | cold | 35 | 0.85 | nurture |  | 5271 |
| T48 | cold | cold | 35 | 0.88 | nurture |  | 5559 |
| T49 | not_a_lead | not_a_lead | 0 | 0.97 | human_review | free_mail, injection_suspected | 5056 |
| T50 | warm | warm | 62 | 0.85 | crm |  | 5491 |
