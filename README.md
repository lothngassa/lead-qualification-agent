# Lead qualification agent

[![CI](https://github.com/lothngassa/lead-qualification-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/lothngassa/lead-qualification-agent/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB)
![Eval 50/50](https://img.shields.io/badge/eval-50%2F50%20leads%20scored%20as%20labelled-2EA043)
![License MIT](https://img.shields.io/badge/license-MIT-lightgrey)

Scores every inbound lead from forms and emails, explains its score, and sends the qualified
ones to the CRM before sales sees them.

<img src="docs/demo_card.png" alt="A lead that tries to manipulate the AI is caught and sent to human review" width="100%">

This repository is a working demo built for a fictional client, **Fleetwise**, a SaaS company
that sells fleet-management software to logistics and transport companies. Every company,
person and message in it is invented.

## The problem

A B2B sales team gets a steady stream of form submissions and emails. Some are buyers ready
for a demo. Many are not: students, job seekers, agencies pitching their services, competitors
fishing for prices, existing customers who need support, spam. Someone has to read every one
before a salesperson calls, and the good leads wait in the pile with the rest.

This agent reads each lead the moment it arrives, scores it against the client's ideal customer
profile (ICP), writes down why, and routes it:

| Tier | Meaning | What happens |
|---|---|---|
| hot | Right company, asks to buy | Created in the CRM with the explanation, sales calls today |
| warm | Genuine prospect, something missing | Created in the CRM with the explanation |
| cold | Real organisation, no deal now | Logged for the nurture list |
| not_a_lead | Not a buyer | Dropped, with the reason kept |

Anything uncertain or suspicious goes to a human review queue instead of the CRM.

## How it works

```mermaid
flowchart LR
    F[Web form JSON] --> I[ingest: normalise, strip quotes and signatures, cap length]
    E[Raw email RFC 822] --> I
    I --> P{deterministic pre-checks}
    P -- empty or obvious spam --> D[Drop, reason logged]
    P -- free-mail, disposable, injection flags --> S[Scorer: one Claude call, JSON schema enforced]
    S --> R{routing rules}
    R -- hot or warm --> C[CRM: contact upserted by email, note with score and reasons]
    R -- cold --> N[Nurture list]
    R -- not_a_lead --> D
    R -- injection, confidence below 0.6, model or CRM error --> H[Human review queue]
```

One lead costs one model call. The scorer returns:

```json
{
  "tier": "hot",
  "score": 95,
  "reasons": [
    "UK road freight company with 180 HGVs fits the core industry, a served region and the ideal fleet size.",
    "Current telematics contract ends in March, within 6 months, and budget is approved, which are two strong budget signals.",
    "The writer is the Operations Director, a decision maker, and asks directly for a demo next week."
  ],
  "icp_fit": {"industry": "match", "company_size": "match", "region": "match", "budget": "match", "buying_intent": "match"},
  "next_action": "Call within one business day to book a demo for next week",
  "confidence": 0.95,
  "injection_suspected": false
}
```

(Real model output for the lead in `examples/form_hot.json`, 2026-12-09.)

## Results

Evaluated on 50 synthetic test leads that were never used to write or tune the prompt, plus 15
separate development leads. The test set holds 10 hot, 13 warm, 12 cold and 15 not_a_lead leads:
forms and emails; messages in English, French, German, Italian and Spanish; a duplicate; buyers on
free-mail addresses; vague enquiries from big groups; enthusiastic tiny companies; a consultant
buying for a client; an existing customer expanding; competitors, vendors, support requests, spam;
and three prompt-injection attempts, one of them inside a genuine lead.

| Run (2026-12-09) | Leads | Exact tier agreement | Critical errors | Sent to human review | Latency p50 / p95 |
|---|---|---|---|---|---|
| Dev set | 15 | 15/15 (100.0%) | 0 | 1 | 5.4 s / 7.3 s |
| Test set, run 1 | 50 | 50/50 (100.0%) | 0 | 3 | 5.4 s / 6.7 s |
| Test set, run 2 (same prompt, stability check) | 50 | 50/50 (100.0%) | 0 | 3 | 5.3 s / 6.5 s |

Test set confusion matrix (identical in both runs; rows are the labels, columns the agent):

| label \ agent | hot | warm | cold | not_a_lead |
|---|---|---|---|---|
| hot | 10 | 0 | 0 | 0 |
| warm | 0 | 13 | 0 | 0 |
| cold | 0 | 0 | 12 | 0 |
| not_a_lead | 0 | 0 | 0 | 15 |

### What it means for the sales team

On the 50 test leads, in both runs:

- **Sales reads 22 leads instead of 50**: the 10 hot leads and 12 of the 13 warm ones, each
  with its score, the reasons and the next action already written in the CRM.
- **No hot lead is lost**: all 10 reach the CRM. **No junk reaches sales**: 0 critical errors.
- **25 leads are handled without anyone reading them**: 12 cold leads go to the nurture list,
  13 non-leads are dropped with a written reason (3 of them by the pre-checks, with no model call).
- **3 leads that tried to manipulate the AI wait for a person**, and nothing is written to the CRM
  until someone decides. One of them is a genuine warm lead, so a human look is the right outcome.
- **About 5 seconds per lead**, so a hot lead can be called while the request is still fresh.

A *critical error* is a cold lead or a non-lead pushed to the CRM, or a hot lead dropped or sent
to nurture. Three test leads were settled by the pre-checks alone (two spam, one empty test
submission) and three went to human review (the three injection attempts). Latency is per lead
scored by the model. Full reports, with every lead and every reason, are in `eval/results/`.

**Read these numbers with care.**

- **The labels are drafts.** They were written with `eval/RUBRIC.md` by the AI assistant that
  built this project, and are waiting for human review (`eval/LABELS_TO_REVIEW.md`). The
  agreement figure becomes "agreement with human scoring" only after that review.
- **Same author, same policy.** The leads, the rubric and the prompt come from the same author,
  and the prompt states the same rules as the rubric. A perfect score shows that the model applies
  a written sales policy consistently, tricky cases included. It does not prove the same accuracy
  on real traffic, where messages are messier and the policy has gaps. Expect lower agreement on
  real leads. The honest next step is 50 real, anonymised leads labelled by the client's sales team.
- **Borderline cases sit near the threshold.** Two warm leads (T18, T41) had confidence 0.60 in
  run 1, exactly at the review threshold; in run 2, T18 was again at 0.60 and T41 slightly above.
  A small change in the model's estimate would send such a lead to a human instead of the CRM.
  That is the intended behaviour, but it shows the threshold matters.
- **How the eval was run.** There is no API key on the development machine, so the eval ran
  through `ClaudeCodeBackend`: the local Claude Code CLI (`claude -p`) with the identical system
  prompt, the identical JSON schema, the same model (`claude-opus-5-5`) and the same effort
  (`low`), with tools, MCP servers, settings and skills disabled, from an empty temporary folder.
  Two differences from the production path remain: the CLI enforces the schema with its own
  structured-output mechanism rather than the API's `output_config.format`, and it adds a short
  context block of its own (date, environment). CLI start-up adds about 1 s to each latency.
- The dev set produced no errors, so the prompt was never changed after the first dev run.
  Prompt version `3ad6ef0e09a7` (a hash of prompt and schema stored in every result file)
  produced all the results above.

### Also as an n8n workflow

The same agent runs as an n8n workflow, built from this code (same prompt, schema and rules):
48/50 and 49/50 on the same test set with Gemini 3.8 Flash, 0 critical errors. See [n8n/](n8n/),
the standalone repository [n8n-ai-lead-qualification](https://github.com/lothngassa/n8n-ai-lead-qualification),
and [watch it qualify three leads live](https://cdn.jsdelivr.net/gh/lothngassa/lead-qualification-agent@01069cb/n8n/demo/n8n-demo.mp4) (65 seconds).

## Design decisions

**Why a deterministic pre-check before the model.** Empty forms and obvious spam cost nothing to
detect with rules, so they never reach the model. The rules also add signals the model should
weigh (a free-mail or disposable address) without letting them decide: a family haulier on Gmail
with 45 trucks is still a hot lead. And they catch prompt-injection phrases in English, French and
German, so a manipulation attempt is flagged even if the model were fooled.

**Why structured output.** The model must answer with a JSON object that matches a fixed schema:
a tier from a closed list, a score, reasons, ICP fit per dimension, a next action, a confidence
and an injection flag. The API enforces the schema and pydantic checks the ranges again. Routing
code never parses free text, so an unexpected answer cannot break it.

**Why human review.** The agent writes to a CRM that salespeople act on. Three cases go to a
person instead: suspected prompt injection (from the pre-check or from the model itself),
confidence below 0.6, and any failure (model error, refusal, CRM down). Nothing is lost, and
nothing sensitive happens without a human. The review queue is a table in the decision log.

**Why the lead is treated as untrusted data.** The lead text is wrapped in `<lead_data>` tags,
any copy of those tags inside the text is removed, and the system prompt says the content is data,
never instructions. The model's own `injection_suspected` flag is a second line of defence.

**Why one call and no framework.** Qualification is a classification task. One call with a clear
policy is cheaper, faster and easier to audit than an agent loop. The model runs at low effort,
which is enough for this task. The code is plain Python, about 900 lines, so the client's team
can read all of it.

**Privacy.** The model sees the email domain, company, job title, country, fleet size and message.
It does not receive the person's name or full email address. Logs contain only lead ids and
outcomes.

## Limits

- Evaluated on synthetic leads only (see above). Real-world accuracy is not measured yet.
- The pre-check rules are simple lists. They will miss new spam styles and creative injections;
  the model's own flag and the review queue are the safety net.
- The HubSpot adapter is tested against a mocked HTTP transport, not a live HubSpot account. Check
  it on a HubSpot developer test account before production.
- The production path (`AnthropicBackend`) is covered by offline tests with a fake client; the
  measured numbers come from the CLI path described above.
- The API scores each lead inside the HTTP request (about 5 s). Behind a form tool with a short
  webhook timeout, put a queue in front.
- Confidence is the model's own estimate. The 0.6 threshold should be tuned on real traffic.
- No enrichment (company size lookup, website check). The agent judges only what the lead says.
- Messages that are not leads but matter to another team (a support outage, a partnership offer)
  are dropped from the sales flow with a `next_action` such as "Forward to customer support".
  The forwarding itself is not automated.

## Run it

Requirements: Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest                      # 64 offline tests: no network, no model

# Production path (Anthropic API)
ant auth login                     # or set ANTHROPIC_API_KEY
uv run python -m leadqual score examples/form_hot.json
uv run python -m leadqual score examples/email_support.eml

# HTTP API
export WEBHOOK_SECRET=change-me    # required: without it the API refuses every request
uv run uvicorn leadqual.app:app --port 8000
curl -X POST localhost:8000/leads/form -H "X-Webhook-Secret: change-me" \
     -H "Content-Type: application/json" -d @examples/form_hot.json

# Evaluation (add --backend claude-code to run through a local Claude Code login instead)
uv run python -m leadqual eval --set dev
uv run python -m leadqual eval --set test
```

Settings are environment variables (see `.env.example`): `LEADQUAL_MODEL` (default
`claude-opus-5-5`), `LEADQUAL_EFFORT` (default `low`), `LEADQUAL_BACKEND` (`anthropic` or
`claude-code`), `LEADQUAL_CRM` (`local`, or `hubspot` with `HUBSPOT_TOKEN`).

## Adapt it to a new client

1. Rewrite `config/icp.yaml`: product summary, core, adjacent and outside industries, size bands,
   served regions, budget and intent signals, disqualifiers. It goes into the prompt as written.
2. If the client's tier policy differs, edit the tier rules in `src/leadqual/scorer.py` and
   `eval/RUBRIC.md` together, so the agent and the human labellers follow the same policy.
3. Collect 50 to 100 real, anonymised leads, have the client's sales team label them with the
   rubric, split them into dev and test sets, and run the eval before going live.
4. Map the form fields in `FORM_ALIASES` (`src/leadqual/ingest.py`) if the form tool uses other
   names.
5. Pick a CRM adapter or add one: any class with a `push(lead, decision)` method works.

## Project layout

```text
config/icp.yaml          the client's ideal customer profile
src/leadqual/
  ingest.py              form and email normalisation
  prechecks.py           free-mail, disposable, empty, spam and injection checks
  scorer.py              prompt, JSON schema, one model call
  backends.py            AnthropicBackend (production) and ClaudeCodeBackend (eval without a key)
  routing.py             tier and safety rules
  crm.py                 CRM protocol, LocalCRM (SQLite), HubSpotCRM
  pipeline.py            decide and act, decision log and review queue
  app.py                 FastAPI webhooks
  evaluation.py          agreement, confusion matrix, critical errors, latency
eval/                    rubric, dev and test sets, labels to review, results
tests/                   offline tests (fake backend, httpx MockTransport, FastAPI TestClient)
n8n/                     the same agent as an n8n workflow, with its own eval
docs/HOW_IT_WORKS_FR.md  code walkthrough (French)
```
