# Domain brief: Premium member share

Veltra Retail is fictional. This brief, its people and its figures are invented for this course; the figures are counted from the course warehouse.

## What the business asks for

The head of loyalty wants the assistant to answer questions about one new metric, the share of loyalty members in the premium tiers, about the standard that defines it, and about the tier changes held in the graph. The standard is `standard.md` in this folder. Read it first: the definition you write must say what it says.

## What you deliver in pack.json

1. `term.definition`: one sentence taken from the standard.
2. `metric.description`: the same sentence.
3. `metric.base` and `metric.expression`: the SQL of the metric. The metrics layer runs `SELECT <expression> FROM (<base>) base` and adds WHERE and GROUP BY for the dimensions region, quarter, so the base must return those columns under those names. Views you may read: `loyalty_tiers`, one row for every member who is open on the last day of a quarter, with quarter, region (of the member's home store), member_id and tier (Silver, Gold or Platinum). The view names are written without the `m08.` prefix inside the SQL, as in `semantic_model.json`.
4. `roles.metrics` and `roles.graph`: the role names from the decision below.

## Who may see it (decided by the owner)

The executive and customer analysts may see the premium member share and the tier changes. Finance and procurement roles may not: pending tier changes are not announced. The row rule of the customer domain does not apply here, so a customer analyst sees all four regions; the owner accepted that because the metric names no member.

Role names in `policy/data.json`: executive, finance_analyst, procurement_manager, procurement_counsel, customer_analyst.

## What you deliver in the other files

- `query.rq`: the SPARQL of one graph query. The header lines are written. You write the SELECT: every vr:TierChange in GRAPH g:loyalty that has no vr:approvedOn, with vr:tier, vr:proposedOn and rdfs:comment (as ?change), ordered by ?proposedOn.
- `questions.jsonl`: three more development questions (D03, D04, D05).
- `authz_tests.jsonl`: two authorization tests (P01, P02).

## The owner's control values

`approved.json` holds three values of the metric that the head of loyalty has signed off, and the number of rows the graph query must return. The installer compares your metric with them. If yours differ, your SQL does not implement the standard.

## Install and check

    python cap2_domain.py loyalty

Run it as often as you like. It names what is still missing. When it prints "Pack installed and verified", run `python lab04_pipeline.py` to confirm that the 40 authorization tests and the validation set still pass with your domain added.
