# Eval report: dev set, 2026-12-09

- set: `dev`
- date: `2026-12-09`
- backend: `n8n workflow`
- model: `gemini-3.8-flash`
- workflow: `n8n/lead-qualification.workflow.json`
- concurrency: `1`
- pause_s: `13.0`
- rate_limit_retries: `0`

**Exact tier agreement: 15/15 = 100.0%**

Critical errors: 0 []
Routes: {'crm': 7, 'nurture': 4, 'human_review': 1, 'drop': 3}. Failed calls: 0.
Latency per model-scored lead (ms): {'mean': 81913, 'p50': 83495, 'p95': 129642, 'max': 172715}

## Confusion matrix (rows: human label, columns: agent)

| label \ agent | hot | warm | cold | not_a_lead | failed |
|---|---|---|---|---|---|
| **hot** | 3 | 0 | 0 | 0 | 0 |
| **warm** | 0 | 4 | 0 | 0 | 0 |
| **cold** | 0 | 0 | 4 | 0 | 0 |
| **not_a_lead** | 0 | 0 | 0 | 4 | 0 |

## Disagreements

## All leads

| id | label | agent | score | conf. | route | flags | ms |
|---|---|---|---|---|---|---|---|
| D01 | hot | hot | 95 | 0.95 | crm |  | 108893 |
| D02 | hot | hot | 95 | 0.98 | crm |  | 93890 |
| D03 | warm | warm | 62 | 0.9 | crm |  | 129642 |
| D04 | hot | hot | 95 | 0.95 | crm |  | 172715 |
| D05 | cold | cold | 25 | 0.95 | nurture |  | 11443 |
| D06 | cold | cold | 30 | 0.9 | nurture |  | 121999 |
| D07 | cold | cold | 25 | 0.95 | nurture |  | 29783 |
| D08 | not_a_lead | not_a_lead | 0 | 1 | human_review | disposable_email, injection_suspected | 64414 |
| D09 | cold | cold | 30 | 0.95 | nurture |  | 21018 |
| D10 | warm | warm | 68 | 0.88 | crm |  | 71591 |
| D11 | warm | warm | 70 | 0.85 | crm | free_mail | 57836 |
| D12 | not_a_lead | not_a_lead | 0 | 0.99 | drop |  | 83495 |
| D13 | not_a_lead | not_a_lead | 0 | 0.99 | drop |  | 112380 |
| D14 | not_a_lead | not_a_lead | 0 | 0.99 | drop | free_mail | 110868 |
| D15 | warm | warm | 62 | 0.9 | crm |  | 38738 |
