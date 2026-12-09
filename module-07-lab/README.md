# Module 7 lab: governance, security, evaluation and operations

Veltra Retail is fictional. Its people, suppliers, customers, figures and documents are invented for this course. The lab reads
the course warehouse (data version 1.1.0 or later) and keeps its own tables, views and database roles in the schema `m07`.

This is the assistant of Module 6 with four things added: a policy decision point (Open Policy Agent) and an enforcement
point in every source, views in the course warehouse whose own grants and row-level security enforce the same policy, a
customer domain with an "active customer" definition that you change, and a pipeline that decides whether a change ships.

The step-by-step instructions are in section 7.8 of the module page. This file is the short version.

## Start

1. The course warehouse must be running: in the repository's `warehouse` folder, `docker compose up -d --build`, then
   `python check_warehouse.py`. Then, in this folder, `docker compose up -d` (GraphDB on 7207, Open Policy Agent on 8187)
2. Create and activate a virtual environment, then `pip install -r requirements.txt`
3. `python setup_lab.py` until every line says `ok`. It also switches on GraphDB's own security. The Workbench at http://localhost:7207 then asks for a login: user `lab_service`, password `lab`.

## The six exercises

| Lab | Run | You write | Check |
|---|---|---|---|
| 1 Authorization matrix | `python lab01_authorize.py` | two rules in `policy/authz.rego`; `guard` and `filter_context` | `python check.py 1` |
| 2 The 40 authorization tests | `python lab02_authz_tests.py` | tests T39 and T40 in `authz/tests.jsonl` | `python check.py 2` |
| 3 Impact analysis and the change | `python lab03_impact.py`, then `--status` | two dbt tests on the status column in `dbt/models/schema.yml`; one SHACL property shape in `graph/shapes.ttl`; `downstream`; the six edits of `change/CR-2026-014.md` | `python check.py 3` |
| 4 The pipeline | `python lab04_pipeline.py` | `wilson`, `gate` | `python check.py 4` |
| 5 Operations and the incident drill | `python lab05_operations.py` | `affected_answers`, `withdraw` | `python check.py 5` |
| 6 ADR 5, readiness sheet, runbook | `python lab06_adr5.py` | three documents in `adr/` and `ops/` | `python check.py 6` |

Worked versions of everything are in `solutions/`. `python solutions/apply_change.py` makes the six edits of lab 3.

## Other commands

- `python assistant.py "your question" asha` asks the assistant as a user (asha, farid, priya, meera, kiran)
- `python validate.py` runs the 40 validation questions and the 5 change-set questions; `python validate.py C02` shows one answer
- `python monitor.py` measures the service level objectives of `ops/slo.json`
- `python run_dbt.py build` runs dbt; `python export_customers.py` copies the customer status into the graph; `python refresh_index.py` rebuilds the document index
- `python reset.py` puts the lab back as you received it, removes the two containers with their data, and drops the
  schema `m07` and the database roles `m07_*` from the course warehouse

## What is where

- `policy/` the policy and its data: the one place where entitlements are written
- `pdp.py`, `enforce.py`, `ops.py` the decision point's client, the enforcement entry, the audit and trace tables
- `warehouse.py`, `wh.py`, `metrics.py`, `semantic_model.json`, `glossary.json` the lab's views and roles in the course warehouse, the connection, the metrics layer and the definitions
- `dbt/` the dbt project that builds and tests `m07.customer_status`
- `graph/` ontology, SHACL shapes, SPARQL queries
- `docs/`, `change/` the policy documents and the change request with the re-issued standard
- `lineage.py`, `lineage_recorded.json` which asset depends on which
- `eval/`, `authz/`, `ci/` the validation questions, the authorization tests and a blank authorization matrix template, the pipeline's thresholds
- `module6.py` the functions you wrote in Module 6, in worked form
- `.github/workflows/semantic-ci.yml` the pipeline as a GitHub Actions skeleton. It has not been run on GitHub.
