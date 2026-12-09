"""Build the n8n workflow file from the Python agent's own prompt, schema and rules.

The n8n version must score leads exactly like the Python version, so nothing is copied by hand:
the system prompt and the JSON schema come from leadqual.scorer, and the Code nodes come from
n8n/nodes/*.js. Run it after any change, then import the result into n8n.

    uv run python n8n/build_workflow.py                        # Gemini 3.8 Flash (the measured version)
    uv run python n8n/build_workflow.py --provider claude      # same workflow on Claude
    uv run python n8n/build_workflow.py --provider ollama --out <file>   # local model, plumbing tests only
"""

from __future__ import annotations

import argparse
import copy
import json
import uuid
from pathlib import Path
from typing import Any

import yaml

from leadqual.scorer import SCORE_SCHEMA, build_system_prompt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NS = uuid.UUID("5b0f2a9e-3c41-4c55-9d0e-2f7d8f1c6a10")  # stable ids, so the file diffs cleanly
GEMINI_MODEL = "gemini-3.8-flash"
WEBHOOK_PATH = "lead-intake"


def node_id(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def js(name: str) -> str:
    return (HERE / "nodes" / name).read_text(encoding="utf-8")


def condition(left: str, op_type: str, operation: str, right: Any = "", single: bool = False) -> dict[str, Any]:
    op: dict[str, Any] = {"type": op_type, "operation": operation}
    if single:
        op["singleValue"] = True
    return {"id": node_id(left + operation + str(right)), "leftValue": left, "rightValue": right, "operator": op}


def filter_params(*conds: dict[str, Any]) -> dict[str, Any]:
    return {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": list(conds), "combinator": "and"}


def parser_schema() -> dict[str, Any]:
    """The Python schema, plus the 0-100 and 0-1 ranges that pydantic checks in the Python version."""
    schema = copy.deepcopy(SCORE_SCHEMA)
    schema["properties"]["score"].update(minimum=0, maximum=100)
    schema["properties"]["confidence"].update(minimum=0, maximum=1)
    return schema


def build(provider: str = "gemini", model: str | None = None) -> dict[str, Any]:
    icp = yaml.safe_load((ROOT / "config" / "icp.yaml").read_text(encoding="utf-8"))
    system_prompt = build_system_prompt(icp)
    decision = "$('Respond with decision').item.json"
    nodes: list[dict[str, Any]] = []

    def add(name: str, type_: str, version: float, pos: tuple[int, int], params: dict[str, Any],
            **extra: Any) -> None:
        nodes.append({"parameters": params, "id": node_id(name), "name": name, "type": type_,
                      "typeVersion": version, "position": list(pos), **extra})

    def code(name: str, file: str, pos: tuple[int, int]) -> None:
        add(name, "n8n-nodes-base.code", 2, pos, {"jsCode": js(file)})

    def note(name: str, text: str, pos: tuple[int, int], w: int, h: int, color: int) -> None:
        add(name, "n8n-nodes-base.stickyNote", 1, pos, {"content": text, "width": w, "height": h, "color": color})

    # Sticky notes first, so they sit behind the nodes.
    note("Note intake", "## 1. Intake\nA web form or an inbox trigger posts the lead here. Form fields and "
         "email bodies are cleaned the same way as in the Python agent.", (-60, 120), 700, 380, 7)
    note("Note prechecks", "## 2. Pre-checks, no AI cost\nFree-mail and disposable domains, spam patterns, "
         "prompt-injection phrases. Obvious junk stops here.", (660, 120), 460, 540, 7)
    note("Note claude", "## 3. The model scores the lead against the ICP\nSame prompt and JSON schema as the "
         "Python agent. The lead sits inside <lead_data> tags and is treated as data, never as orders.",
         (1140, 0), 560, 660, 4)
    note("Note routing", "## 4. Plain rules decide\nInjection or low confidence goes to a human. Hot and warm go "
         "to sales, cold to nurture, the rest is dropped with a reason.", (1720, 0), 700, 660, 7)
    note("Note actions", "## 5. Actions\nSkipped in test mode: the evaluation runs the 50 labelled leads "
         "through this workflow without writing anything.", (2440, -120), 960, 1000, 6)

    add("New lead", "n8n-nodes-base.webhook", 2.2, (0, 300),
        {"httpMethod": "POST", "path": WEBHOOK_PATH, "responseMode": "responseNode", "options": {}},
        webhookId=node_id("webhook"))
    code("Normalize lead", "normalize_lead.js", (220, 300))
    code("Pre-checks", "prechecks.js", (740, 300))
    add("Passed pre-checks?", "n8n-nodes-base.if", 2.2, (960, 300),
        {"conditions": filter_params(condition("={{ $json.drop_reason }}", "string", "empty", single=True)),
         "options": {}})
    code("Lead for the model", "lead_for_the_model.js", (1200, 200))
    add("Score the lead", "@n8n/n8n-nodes-langchain.chainLlm", 1.9, (1420, 200),
        {"promptType": "define", "text": "={{ $json.user_message }}", "hasOutputParser": True,
         "messages": {"messageValues": [{"type": "SystemMessagePromptTemplate", "message": system_prompt}]}},
        onError="continueErrorOutput", retryOnFail=True, maxTries=2)
    if provider == "ollama":
        add("Local model (tests only)", "@n8n/n8n-nodes-langchain.lmChatOllama", 1, (1380, 440),
            {"model": model or "qwen3:4b", "options": {"temperature": 0, "think": False, "numCtx": 8192}})
        model_node = "Local model (tests only)"
    elif provider == "claude":
        add("Claude Opus 5.5", "@n8n/n8n-nodes-langchain.lmChatAnthropic", 1.6, (1380, 440),
            {"model": {"__rl": True, "mode": "id", "value": model or "claude-opus-5-5"},
             "options": {"maxTokensToSample": 4096, "thinkingMode": "adaptive", "effort": "low"}})
        model_node = "Claude Opus 5.5"
    else:
        add("Gemini 3.8 Flash", "@n8n/n8n-nodes-langchain.lmChatGoogleGemini", 1.2, (1380, 440),
            {"modelName": "models/" + (model or GEMINI_MODEL), "options": {"maxOutputTokens": 4096}})
        model_node = "Gemini 3.8 Flash"
    add("Score schema", "@n8n/n8n-nodes-langchain.outputParserStructured", 1.3, (1560, 440),
        {"schemaType": "manual", "inputSchema": json.dumps(parser_schema(), indent=2)})
    code("Routing rules", "routing_rules.js", (1800, 200))
    code("Scoring failed", "scoring_failed.js", (1800, 380))
    code("Dropped by pre-checks", "dropped_by_prechecks.js", (1800, 540))
    add("Respond with decision", "n8n-nodes-base.respondToWebhook", 1.5, (2040, 380),
        {"respondWith": "json",
         "responseBody": "={{ JSON.stringify({ lead_id: $json.lead_id, tier: $json.tier, score: $json.score, "
                         "confidence: $json.confidence, route: $json.route, route_reason: $json.route_reason, "
                         "flags: $json.flags, reasons: $json.reasons, next_action: $json.next_action, "
                         "error: $json.error ?? null }) }}",
         "options": {}})
    add("Live run?", "n8n-nodes-base.if", 2.2, (2260, 380),
        {"conditions": filter_params(condition("={{ $json.test_mode }}", "boolean", "false", single=True)),
         "options": {}})

    def rule(key: str, value: str) -> dict[str, Any]:
        return {"conditions": filter_params(condition("={{ $json.route }}", "string", "equals", value)),
                "renameOutput": True, "outputKey": key}

    add("Route", "n8n-nodes-base.switch", 3.2, (2500, 380),
        {"rules": {"values": [rule("Sales", "crm"), rule("Nurture", "nurture"),
                              rule("Human review", "human_review"), rule("Drop", "drop")]},
         "options": {}})

    first, last = ("={{ (" + decision + ".name || '').split(' ')[0] }}",
                   "={{ (" + decision + ".name || '').split(' ').slice(1).join(' ') }}")
    contact_fields = {"firstName": first, "lastName": last, "companyName": "={{ " + decision + ".company }}",
                      "jobTitle": "={{ " + decision + ".job_title }}", "country": "={{ " + decision + ".country }}"}
    add("HubSpot: create or update contact", "n8n-nodes-base.hubspot", 2.3, (2780, 100),
        {"authentication": "appToken", "resource": "contact", "operation": "upsert",
         "email": "={{ $json.email }}",
         "additionalFields": {**contact_fields, "lifeCycleStage": "salesqualifiedlead", "leadStatus": "NEW"},
         "options": {}})
    note_body = ("={{ JSON.stringify({ properties: { hs_timestamp: new Date().toISOString(), hs_note_body: "
                 "'<b>Lead qualification: ' + " + decision + ".tier + ', score ' + " + decision + ".score + "
                 "'/100</b><br>' + " + decision + ".reasons.join('<br>') + '<br><b>Next:</b> ' + "
                 + decision + ".next_action }, associations: [{ to: { id: String($json.vid ?? $json.id) }, "
                 "types: [{ associationCategory: 'HUBSPOT_DEFINED', associationTypeId: 202 }] }] }) }}")
    add("HubSpot: add the explanation as a note", "n8n-nodes-base.httpRequest", 4.2, (3000, 100),
        {"method": "POST", "url": "https://api.hubapi.com/crm/v3/objects/notes",
         "authentication": "predefinedCredentialType", "nodeCredentialType": "hubspotAppToken",
         "sendBody": True, "specifyBody": "json", "jsonBody": note_body, "options": {}})
    add("Slack: alert sales", "n8n-nodes-base.slack", 2.3, (3220, 100),
        {"select": "channel", "channelId": {"__rl": True, "mode": "name", "value": "#sales-leads"},
         "text": "={{ '*' + " + decision + ".tier.toUpperCase() + ' lead, score ' + " + decision
                 + ".score + '/100*: ' + (" + decision + ".company || " + decision + ".email_domain) + "
                 "' (' + (" + decision + ".country || 'country unknown') + ')\\n' + " + decision
                 + ".reasons.map(r => '• ' + r).join('\\n') + '\\n*Next:* ' + " + decision + ".next_action }}",
         "otherOptions": {}})
    add("HubSpot: add to nurture list", "n8n-nodes-base.hubspot", 2.3, (2780, 300),
        {"authentication": "appToken", "resource": "contact", "operation": "upsert",
         "email": "={{ $json.email }}",
         "additionalFields": {**contact_fields, "lifeCycleStage": "subscriber"}, "options": {}})
    add("Slack: ask for a human review", "n8n-nodes-base.slack", 2.3, (2780, 500),
        {"select": "channel", "channelId": {"__rl": True, "mode": "name", "value": "#lead-review"},
         "text": "={{ '*Review needed*: ' + " + decision + ".route_reason + '\\nLead ' + " + decision
                 + ".lead_id + ' from ' + (" + decision + ".company || " + decision + ".email_domain || 'unknown') "
                 "+ '\\nNothing was written to the CRM. Decide in HubSpot or reply here.' }}",
         "otherOptions": {}})
    add("No action", "n8n-nodes-base.noOp", 1, (2780, 700), {})

    def link(*targets: tuple[str, int]) -> list[dict[str, Any]]:
        return [{"node": t, "type": "main", "index": i} for t, i in targets]

    connections: dict[str, Any] = {
        "New lead": {"main": [link(("Normalize lead", 0))]},
        "Normalize lead": {"main": [link(("Pre-checks", 0))]},
        "Pre-checks": {"main": [link(("Passed pre-checks?", 0))]},
        "Passed pre-checks?": {"main": [link(("Lead for the model", 0)), link(("Dropped by pre-checks", 0))]},
        "Lead for the model": {"main": [link(("Score the lead", 0))]},
        model_node: {"ai_languageModel": [[{"node": "Score the lead", "type": "ai_languageModel", "index": 0}]]},
        "Score schema": {"ai_outputParser": [[{"node": "Score the lead", "type": "ai_outputParser", "index": 0}]]},
        "Score the lead": {"main": [link(("Routing rules", 0)), link(("Scoring failed", 0))]},
        "Routing rules": {"main": [link(("Respond with decision", 0))]},
        "Scoring failed": {"main": [link(("Respond with decision", 0))]},
        "Dropped by pre-checks": {"main": [link(("Respond with decision", 0))]},
        "Respond with decision": {"main": [link(("Live run?", 0))]},
        "Live run?": {"main": [link(("Route", 0)), []]},
        "Route": {"main": [link(("HubSpot: create or update contact", 0)), link(("HubSpot: add to nurture list", 0)),
                           link(("Slack: ask for a human review", 0)), link(("No action", 0))]},
        "HubSpot: create or update contact": {"main": [link(("HubSpot: add the explanation as a note", 0))]},
        "HubSpot: add the explanation as a note": {"main": [link(("Slack: alert sales", 0))]},
    }
    return {"name": "Inbound lead qualification (AI + HubSpot + Slack)", "nodes": nodes,
            "connections": connections, "settings": {"executionOrder": "v1"}, "pinData": {},
            "meta": {"templateCredsSetupCompleted": False}}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--provider", default="gemini", choices=["gemini", "claude", "ollama"],
                   help="gemini (measured version), claude (Anthropic key), ollama (local plumbing tests only)")
    p.add_argument("--model", default=None, help="override the model id")
    p.add_argument("--out", default=str(HERE / "lead-qualification.workflow.json"))
    args = p.parse_args()
    wf = build(args.provider, args.model)
    Path(args.out).write_text(json.dumps(wf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(wf['nodes'])} nodes -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
