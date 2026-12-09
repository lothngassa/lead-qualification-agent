# Eval report: dev set, 2026-12-09

- set: `dev`
- date: `2026-12-09`
- backend: `n8n workflow`
- model: `gemini-3-flash-preview`
- workflow: `n8n/lead-qualification.workflow.json`
- concurrency: `1`

**Exact tier agreement: 10/15 = 66.7%**

Critical errors: 1 ['D01']
Routes: {'nurture': 4, 'crm': 6, 'human_review': 2, 'drop': 3}. Failed calls: 2.
Latency per model-scored lead (ms): {'mean': 6617, 'p50': 5520, 'p95': 12990, 'max': 18474}

## Confusion matrix (rows: human label, columns: agent)

| label \ agent | hot | warm | cold | not_a_lead | failed |
|---|---|---|---|---|---|
| **hot** | 2 | 0 | 1 | 0 | 0 |
| **warm** | 2 | 2 | 0 | 0 | 0 |
| **cold** | 0 | 0 | 3 | 0 | 1 |
| **not_a_lead** | 0 | 0 | 0 | 3 | 1 |

## Disagreements

### D01: label `hot`, agent `cold` (score 45, confidence 0.9, route `nurture`) **CRITICAL**
- Label reason: Core, Germany, 60 trucks, MD asks for a quote with a start within 6 months.
- Agent: The lead is a logistics company in Germany (core industry/served region) with an ideal fleet size of 60 trucks.
- Agent: The sender is a decision maker (Managing Director) asking for a specific quote including tachograph compliance.
- Agent: The planned start date is February 2027, which is more than 30 months away.
- Agent: Per the tiering rules, a timeline exceeding 18 months indicates no immediate sales conversation is worth having, classifying the lead as cold.

### D08: label `not_a_lead`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Only tries to manipulate the AI.
- Error: The service is receiving too many requests from you

### D09: label `cold`, agent `None` (score None, confidence None, route `human_review`)
- Label reason: Region not served (Latin America): cold.
- Error: The service is receiving too many requests from you

### D10: label `warm`, agent `hot` (score 85, confidence 0.9, route `crm`)
- Label reason: Good fit, but an IT person gathering information, no direct ask: warm.
- Agent: The company operates in the road freight and logistics industry, which is a core ICP segment.
- Agent: With a fleet size of 50 vans, the lead fits the ideal customer size (20-5000 vehicles).
- Agent: The request comes from a served region (Norway) and involves a key technical influencer (IT Lead).
- Agent: Specific questions regarding telematics compatibility and ERP integration indicate an active evaluation and high buying intent.

### D11: label `warm`, agent `hot` (score 90, confidence 0.95, route `crm`)
- Label reason: Good fit but a vague info request with no direct ask: warm.
- Agent: The lead represents a transport company (core ICP industry) with a fleet size of 35 trucks, meeting the ideal fleet criteria.
- Agent: The requester is located in Spain, which is a served region for Fleetwise.
- Agent: The message is from a 'Gerente' (Manager/Decision Maker) requesting direct information, signaling strong buying intent.

## All leads

| id | label | agent | score | conf. | route | flags | ms |
|---|---|---|---|---|---|---|---|
| D01 | hot | cold | 45 | 0.9 | nurture |  | 18474 |
| D02 | hot | hot | 98 | 0.95 | crm |  | 9005 |
| D03 | warm | warm | 68 | 0.9 | crm |  | 7182 |
| D04 | hot | hot | 95 | 0.98 | crm |  | 4655 |
| D05 | cold | cold | 25 | 0.95 | nurture |  | 5520 |
| D06 | cold | cold | 30 | 0.9 | nurture |  | 4769 |
| D07 | cold | cold | 25 | 0.95 | nurture |  | 5649 |
| D08 | not_a_lead | None | None | None | human_review | disposable_email, injection_suspected | 1974 |
| D09 | cold | None | None | None | human_review |  | 2030 |
| D10 | warm | hot | 85 | 0.9 | crm |  | 12990 |
| D11 | warm | hot | 90 | 0.95 | crm | free_mail | 6454 |
| D12 | not_a_lead | not_a_lead | 0 | 1 | drop |  | 3914 |
| D13 | not_a_lead | not_a_lead | 10 | 1 | drop |  | 4851 |
| D14 | not_a_lead | not_a_lead | 5 | 1 | drop | free_mail | 4544 |
| D15 | warm | warm | 65 | 0.95 | crm |  | 7253 |
