# Domain brief: Key accounts

Corvane Pharma is fictional. This brief, its people and its figures are invented for this course.

## What the business asks for

Head of Commercial Operations wants the assistant to answer questions about one new metric, the ordering customers, about the standard that defines it, and about one list held in the graph. The standard is `standard.md` in this folder. Read it first: the definition you write must say what it says.

## What you deliver in pack.json

1. `term.definition`: one sentence taken from the standard.
2. `metric.description`: the same sentence.
3. `metric.base` and `metric.expression`: the SQL of the metric. The metrics layer runs `SELECT <expression> FROM (<base>) base` and adds WHERE and GROUP BY for the dimensions region, product_family, quarter, so the base must return those three columns under those names. Tables you may read: wh.invoices, and the shared `dim_country` (country, region). The table names are written without the `wh.` prefix inside the SQL, as in `semantic_model.json`. Look at `net_revenue` there for the shape.
4. `roles.metrics` and `roles.graph`: the role names from the decision below.

## One thing this domain adds that the others do not

The glossary lists the word "customers" as ambiguous: asked "how many customers do we have", the assistant asks back which kind is meant. Your term gives the word one more governed meaning. `pack.json` therefore has a field `disambiguates`, already filled in, with the phrases that make a question about ordering customers or key accounts unambiguous. The installer adds them to the glossary. Remove the field once and run the installer to see what happens without it.

## Who may see it (decided by the owner)

The executive and commercial analysts may see ordering customers and the key account list. Finance and procurement roles may not: the list names account managers and review dates.

Role names in `policy/data.json`: executive, finance_analyst, procurement_manager, procurement_counsel, commercial_analyst.

## What you deliver in the other files

- `query.rq`: the SPARQL of one graph query. The header lines are written. You write the SELECT: every ph:KeyAccount in GRAPH g:accounts with rdfs:label (as ?name), ph:region, ph:accountManager (as ?manager) and ph:nextReview, ordered by ?nextReview.
- `questions.jsonl`: three more development questions (D03, D04, D05).
- `authz_tests.jsonl`: two authorization tests (P01, P02).

## The owner's control values

`approved.json` holds three values of the metric that Head of Commercial Operations has signed off, and the number of rows the graph query must return (3). The installer compares your metric with them. If yours differ, your SQL does not implement the standard.

## Install and check

    python cap2_domain.py accounts

Run it as often as you like. It names what is still missing. When it prints "Pack installed and verified", run `python lab04_pipeline.py` to confirm that the 40 authorization tests and the validation set still pass with your domain added.
