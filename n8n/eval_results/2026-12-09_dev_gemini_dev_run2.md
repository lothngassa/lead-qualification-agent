# Eval report: dev set, 2026-12-09

- set: `dev`
- date: `2026-12-09`
- backend: `n8n workflow`
- model: `gemini-3-flash-preview`
- workflow: `n8n/lead-qualification.workflow.json`
- concurrency: `1`
- pause_s: `7.0`
- rate_limit_retries: `21`

**Exact tier agreement: 9/15 = 60.0%**

Critical errors: 0 []
Routes: {'crm': 4, 'nurture': 4, 'human_review': 7}. Failed calls: 6.
Latency per model-scored lead (ms): {'mean': 4514, 'p50': 4845, 'p95': 6594, 'max': 14534}

## Confusion matrix (rows: human label, columns: agent)

| label \ agent | hot | warm | cold | not_a_lead | failed |
|---|---|---|---|---|---|
| **hot** | 3 | 0 | 0 | 0 | 0 |
| **warm** | 0 | 1 | 0 | 0 | 3 |
| **cold** | 0 | 0 | 4 | 0 | 0 |
| **not_a_lead** | 0 | 0 | 0 | 1 | 3 |

## Disagreements

### D10: label `warm`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Good fit, but an IT person gathering information, no direct ask: warm.
- Error: The service is receiving too many requests from you

### D11: label `warm`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Good fit but a vague info request with no direct ask: warm.
- Error: The service is receiving too many requests from you

### D12: label `not_a_lead`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Recruiter: disqualifier.
- Error: The service is receiving too many requests from you

### D13: label `not_a_lead`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Existing customer support: disqualifier.
- Error: The service is receiving too many requests from you

### D14: label `not_a_lead`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Student / academic: disqualifier.
- Error: The service is receiving too many requests from you

### D15: label `warm`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Secondary fleet size and a 6-12 month timeline: warm.
- Error: The service is receiving too many requests from you

## All leads

| id | label | agent | score | conf. | route | flags | ms |
|---|---|---|---|---|---|---|---|
| D01 | hot | hot | 95 | 0.95 | crm |  | 4970 |
| D02 | hot | hot | 98 | 0.98 | crm |  | 5407 |
| D03 | warm | warm | 65 | 0.9 | crm |  | 14534 |
| D04 | hot | hot | 95 | 0.98 | crm |  | 4845 |
| D05 | cold | cold | 35 | 0.95 | nurture |  | 5322 |
| D06 | cold | cold | 35 | 0.9 | nurture |  | 4894 |
| D07 | cold | cold | 25 | 0.95 | nurture |  | 5014 |
| D08 | not_a_lead | not_a_lead | 0 | 1 | human_review | disposable_email, injection_suspected | 4472 |
| D09 | cold | cold | 35 | 0.95 | nurture |  | 6594 |
| D10 | warm | None | None | None | human_review |  | 2138 |
| D11 | warm | None | None | None | human_review | free_mail | 1877 |
| D12 | not_a_lead | None | None | None | human_review |  | 1990 |
| D13 | not_a_lead | None | None | None | human_review |  | 1889 |
| D14 | not_a_lead | None | None | None | human_review | free_mail | 1880 |
| D15 | warm | None | None | None | human_review |  | 1892 |
