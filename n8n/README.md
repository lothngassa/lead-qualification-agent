# The same agent as an n8n workflow

The Python agent in this repository also exists as an n8n workflow, for teams that run their
automations in n8n. Both versions use the same system prompt, the same JSON schema and the same
routing rules, and both are measured on the same 50 labelled leads.

It is also published on its own, ready to import, with one file per model:
[n8n-ai-lead-qualification](https://github.com/lothngassa/n8n-ai-lead-qualification).

[![Three live runs of the workflow in n8n, 65 seconds](demo/preview.webp)](https://cdn.jsdelivr.net/gh/lothngassa/lead-qualification-agent@01069cb/n8n/demo/n8n-demo.mp4)

**[Watch the 65-second demo](https://cdn.jsdelivr.net/gh/lothngassa/lead-qualification-agent@01069cb/n8n/demo/n8n-demo.mp4)**: three live runs recorded in n8n. A hot lead goes
to sales in 5.9 s, an email that tries to give the AI orders goes to a person, and spam is dropped
in 0.3 s without a model call. Titles and captions were added; the canvas, the timings and the
decisions are the real ones. The file is also in [demo/](demo/).

![The workflow in n8n after a live run: the green path is the one a hot lead took](canvas.png)

## What each part does

| Step | Nodes | What happens |
|---|---|---|
| 1. Intake | `New lead` (webhook), `Normalize lead` | A web form or an inbox trigger posts the lead. Form fields with different names are mapped to one shape; quoted replies, signatures, mobile footers and disclaimers are removed from emails. |
| 2. Pre-checks | `Pre-checks`, `Passed pre-checks?`, `Dropped by pre-checks` | Free-mail and disposable domains, spam patterns, prompt-injection phrases. Obvious junk is dropped here, with no model call. |
| 3. Scoring | `Lead for the model`, `Score the lead`, `Gemini 3.8 Flash`, `Score schema` | The model scores the lead against the ideal customer profile and returns a validated JSON object: tier, score, reasons, ICP fit, next action, confidence. The lead sits between `<lead_data>` tags and is treated as data, and the model is given today's date. If the call fails or the output does not fit the schema, `Scoring failed` sends the lead to a person. |
| 4. Rules | `Routing rules`, `Respond with decision` | Injection or low confidence goes to a human. Hot and warm go to sales, cold to nurture, the rest is dropped. The caller gets the decision at once. |
| 5. Actions | `Live run?`, `Route`, HubSpot and Slack nodes | Sales leads are created or updated in HubSpot with the explanation as a note, and sales gets a Slack alert. Cold leads join the nurture list. Leads for review are posted to a review channel; nothing goes to the CRM. Test-mode requests stop before this step. |

The Code nodes are in [nodes/](nodes/), one file per node, each a line-by-line port of the
matching Python module. [build_workflow.py](build_workflow.py) assembles the workflow file from
them and takes the prompt and the schema straight from `src/leadqual/scorer.py`, so the two
versions cannot drift apart. The model node is a build option:

```bash
uv run python n8n/build_workflow.py                       # Gemini 3.8 Flash (default)
uv run python n8n/build_workflow.py --provider claude     # Claude, through the Anthropic node
uv run python n8n/build_workflow.py --provider ollama     # a local model, nothing leaves the machine
```

## Results

Measured on 2026-12-09 with Gemini 3.8 Flash, on the same 50 labelled test leads as the Python
agent, in test mode (no write to HubSpot or Slack):

| | Run 1 | Run 2 |
|---|---|---|
| Exact tier agreement | 48/50 | 49/50 |
| Critical errors (junk to the CRM, hot lead lost) | 0 | 0 |
| Hot leads routed to sales | 10/10 | 10/10 |
| Prompt-injection attempts sent to a human | 3/3 | 3/3 |
| Median time per model-scored lead | 8.7 s | 8.1 s |

The misses, both safe:

- **T29**, labelled warm, scored cold in both runs: a whitepaper download from a fitting company,
  with no request and a two-year timeline. It goes to the nurture list, not to the bin.
- **T28**, run 1 only: the model's output did not fit the JSON schema. The workflow caught it and
  sent the lead to human review, which is what the `Scoring failed` path is for.

The prompt was not changed after these runs: tuning it on the test set would make the score
meaningless. The Python agent, with Claude Opus 5.5, scores 50/50 in both runs on the same leads;
only the model differs. Reports: [eval_results/](eval_results/) (the `dev_gemini_*` files are
earlier development runs, kept as history).

## Run it

```bash
docker run -d --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n:2.50.8
```

1. Open http://localhost:5678, create the owner account.
2. Import `lead-qualification.workflow.json` (Workflows, Import from file).
3. Add the credentials: Google Gemini (API key), HubSpot (private app token with the
   `crm.objects.contacts.write` scope), Slack (bot token with `chat:write`, invited to
   `#sales-leads` and `#lead-review`).
4. Publish the workflow. The webhook is `POST /webhook/lead-intake`.

A form lead:

```json
{"channel": "form", "form": {"name": "Rui Duarte", "email": "rui@example.com", "company": "Duarte Transportes",
 "country": "Portugal", "fleet_size": "45 trucks", "page": "demo-request", "message": "I would like a demo."}}
```

An email lead, as an inbox trigger delivers it: `{"channel": "email", "from": "...", "subject": "...", "text": "..."}`.
Add `"test_mode": true` to get the decision without any write to HubSpot or Slack.

In production, protect the webhook with the Webhook node's Header Auth option.

## Evaluate it

```bash
uv run python n8n/run_eval_n8n.py --set test
```

The script sends the 50 labelled test leads in test mode and grades the answers with
`leadqual.evaluation`, the same code that grades the Python agent. Reports go to `eval_results/`.
