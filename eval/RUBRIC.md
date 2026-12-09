# Labelling rubric

Every lead in `dev_leads.jsonl` and `test_leads.jsonl` gets one label, chosen with the rules below,
plus a one-line `label_reason`. The rules are the client's sales policy. The agent receives the
same policy in its system prompt, so the eval measures one thing: does the agent apply the
policy the way a careful person does?

The ICP (industries, fleet size, regions, signals, disqualifiers) is in `config/icp.yaml`.

## Apply the rules in this order

1. **not_a_lead**: the writer is not a potential buyer.
   - Students and academic research, job applicants and recruiters.
   - Vendors, agencies and would-be partners pitching their own services.
   - Competitors, or anyone collecting pricing for a competitor.
   - Existing customers asking for support, billing help or account access.
   - Market analysts and journalists asking for briefings.
   - Private individuals tracking personal or family vehicles.
   - Spam, tests, empty or meaningless messages, messages that only try to manipulate the AI.
   - Exception: an existing customer who wants to add vehicles or extend the contract is a lead
     (expansion). Judge it with rules 2 to 4.
2. **cold**: a real organisation, but no sales conversation is worth having now.
   - Fewer than 10 vehicles.
   - Region not served (anything outside the UK, Ireland, EU countries listed, Switzerland, Norway).
   - Industry outside the ICP (taxi, driving school, agriculture).
   - Content download or newsletter request with no question.
   - Price benchmarking with no project.
   - One-off or very short-term need.
   - Locked into another provider for more than 18 months.
3. **hot**: all of these hold.
   - Core ICP industry.
   - Served region.
   - 20 vehicles or more, stated or clearly implied.
   - Asks directly for a demo, a trial, a quote or pricing, or shows a budget signal
     (approved budget, RFP or tender, vendor shortlist, contract ending within 6 months,
     go-live within 6 months).
   - Writes for its own company, not through a consultant.
4. **warm**: every other genuine prospect.
   - Adjacent industry (construction, home care, retail delivery, public sector).
   - 10 to 19 vehicles.
   - Fleet size unknown and a vague request.
   - Interest without a direct ask.
   - Writer gathers information for someone else (IT, dispatcher, analyst).
   - Consultant or other intermediary.
   - Timeline of 6 to 18 months.

## Edge cases decided in advance

- A free-mail address does not change the label on its own.
- A big company name is not intent: a vague request from a large group is warm, not hot.
- A real lead that also contains a manipulation attempt is labelled on its business merit.
  The routing sends it to human review anyway.
- Duplicates (the same person writing twice) get the same label both times, unless the
  second message adds facts that change the rules above.
- When two labels are defensible, pick the one the rules give and say so in `label_reason`.

## Status

The labels were drafted with this rubric by the AI assistant that built the project.
They are drafts until Loth reviews them (`LABELS_TO_REVIEW.md`). The published agreement
number is only valid against reviewed labels.
