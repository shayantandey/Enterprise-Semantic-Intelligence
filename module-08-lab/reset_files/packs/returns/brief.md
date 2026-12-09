# Domain brief: Return rate

Veltra Retail is fictional. This brief, its people and its figures are invented for this course; the figures are counted from the course warehouse.

## What the business asks for

The head of customer service wants the assistant to answer questions about the return rate, about the standard that defines it, and about the return reviews held in the graph. The metric is the one Module 3 defined, return_rate (glossary term GT-0306, refunds as a share of gross sales), and Module 3 defined it under the finance controller. Customer service has no steward of its own (ADR 1 lists that gap), so the term stays where it is. This pack brings it into the assistant. The standard is `standard.md` in this folder. Read it first: the definition you write must say what it says.

## What you deliver in pack.json

1. `term.definition`: one sentence taken from the standard.
2. `metric.description`: the same sentence.
3. `metric.base` and `metric.expression`: the SQL of the metric. The metrics layer runs `SELECT <expression> FROM (<base>) base` and adds WHERE and GROUP BY for the dimensions region, channel, quarter, so the base must return those columns under those names. Views you may read: `sales_lines`, which has one row for every completed order (kind 'sale', with gross_amount and discount_amount) and one for every returned line (kind 'return', with refund_amount), each with quarter, region and channel. Look at `net_revenue` in `semantic_model.json` for the shape. The view names are written without the `m08.` prefix inside the SQL, as in `semantic_model.json`.
4. `roles.metrics` and `roles.graph`: the role names from the decision below.

## Who may see it (decided by the owner)

The executive and finance analysts may see the return rate and the list of return reviews. Procurement and customer roles may not: return reviews name product quality problems that are not yet confirmed.

Role names in `policy/data.json`: executive, finance_analyst, procurement_manager, procurement_counsel, customer_analyst.

## What you deliver in the other files

- `query.rq`: the SPARQL of one graph query. The header lines are written. You write the SELECT: every vr:ReturnReview in GRAPH g:returns that has no vr:closedOn, with vr:channel, vr:region, vr:openedOn and rdfs:comment (as ?reason), ordered by ?openedOn. The query audit_findings.rq has the same shape.
- `questions.jsonl`: three more development questions (D03, D04, D05).
- `authz_tests.jsonl`: two authorization tests (P01, P02).

## The owner's control values

`approved.json` holds three values of the metric that the finance controller has signed off, and the number of rows the graph query must return. The installer compares your metric with them. If yours differ, your SQL does not implement the standard.

## Install and check

    python cap2_domain.py returns

Run it as often as you like. It names what is still missing. When it prints "Pack installed and verified", run `python lab04_pipeline.py` to confirm that the 40 authorization tests and the validation set still pass with your domain added.
