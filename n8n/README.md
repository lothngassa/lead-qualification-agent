# The same agent as an n8n workflow

The Python agent in this repository also exists as an n8n workflow, for teams that run their
automations in n8n. Both versions use the same system prompt, the same JSON schema and the same
routing rules, and both are measured on the same 50 labelled leads.

![The workflow in n8n](canvas.png)

## What each part does

| Step | Nodes | What happens |
|---|---|---|
| 1. Intake | `New lead` (webhook), `Normalize lead` | A web form or an inbox trigger posts the lead. Form fields with different names are mapped to one shape; quoted replies, signatures, mobile footers and disclaimers are removed from emails. |
| 2. Pre-checks | `Pre-checks`, `Passed pre-checks?`, `Dropped by pre-checks` | Free-mail and disposable domains, spam patterns, prompt-injection phrases. Obvious junk is dropped here, with no model call. |
| 3. Scoring | `Lead for Claude`, `Score with Claude`, `Claude Opus 5.5`, `Score schema` | Claude scores the lead against the ideal customer profile and returns a validated JSON object: tier, score, reasons, ICP fit, next action, confidence. The lead sits between `<lead_data>` tags and is treated as data. If the call fails, `Scoring failed` sends the lead to a person. |
| 4. Rules | `Routing rules`, `Respond with decision` | Injection or low confidence goes to a human. Hot and warm go to sales, cold to nurture, the rest is dropped. The caller gets the decision at once. |
| 5. Actions | `Live run?`, `Route`, HubSpot and Slack nodes | Sales leads are created or updated in HubSpot with the explanation as a note, and sales gets a Slack alert. Cold leads join the nurture list. Leads for review are posted to a review channel; nothing goes to the CRM. Test-mode requests stop before this step. |

The Code nodes are in [nodes/](nodes/), one file per node, each a line-by-line port of the
matching Python module. [build_workflow.py](build_workflow.py) assembles the workflow file from
them and takes the prompt and the schema straight from `src/leadqual/scorer.py`, so the two
versions cannot drift apart.

## Run it

```bash
docker run -d --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n:2.50.8
```

1. Open http://localhost:5678, create the owner account.
2. Import `lead-qualification.workflow.json` (Workflows, Import from file).
3. Add the credentials: Anthropic (API key), HubSpot (private app token with the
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
