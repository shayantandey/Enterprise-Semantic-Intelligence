# Operational-readiness sheet: executive Q&A assistant

Veltra Retail is fictional. Targets are those of ops/slo.json. Measured values are from `python monitor.py` on the lab machine.

## Service level objectives

| Objective | Target | Measured today | How it is measured | Owner |
|---|---|---|---|---|
| Freshness of the warehouse and the customer status model | At most 24 hours old | Under 1 hour | m07.loads, rows "warehouse" and "dbt: customer_status", checked hourly by monitor.py | Data Engineering lead |
| Freshness of each named graph | At most 24 hours old | Under 1 hour for network, quality, contracts and customers | m07.loads, one row for each named graph | Data Engineering lead |
| Document index in step with the approved documents | 0 documents out of step | 0 | File hash of each document against m07.doc_index, hourly | Knowledge Management lead |
| Latency, single-source question, 95th percentile | Under 10 seconds | 0.36 seconds, rules planner, local tools | m07.spans, node "request", last 24 hours | Assistant product owner |
| Latency, composed question, 95th percentile | Under 20 seconds | 0.34 seconds, rules planner, local tools | m07.spans, requests with a composition decision | Assistant product owner |
| Availability of the assistant | 99.5 percent a month, which requires the decision point, the warehouse's PostgreSQL and GraphDB each to be higher | All three answer now. No history yet | Probe of the three services every minute | Platform operations lead |

The latency figures are without a model call. With a model planner they will be seconds, and must be measured again before go-live.

## Semantic asset owners

| Asset | Business owner | Steward | What they approve |
|---|---|---|---|
| Glossary term and metric definitions | Head of the owning function (finance controller, head of customer analytics, head of procurement) | Data steward of the domain | Any change of definition, with the restated figures |
| Ontology and SHACL shapes | Chair of the ontology working group | Ontology engineer | New classes, properties and shapes. A change that alters inference needs a pipeline run |
| Policy documents and their index | Document owner named in the header | Knowledge Management lead | Re-issue and withdrawal. The index follows within the freshness objective |
| Authorization policy | Head of information security with the data owner of each domain | Security engineer | Every change to policy/authz.rego and policy/data.json, after the 40 tests pass |

## Recovery steps

1. The policy decision point does not answer. The assistant fails closed and refuses everything. Platform on-call restarts the container (`docker compose up -d opa`), runs `python setup_lab.py` to reload the policy and its data, and runs `python lab02_authz_tests.py`. Nothing is released until 40 of 40 pass.
2. A named graph is older than its objective. Data Engineering on-call checks the load job, reloads the graph, runs `python export_customers.py` for the customers graph, and runs the reconciliation stage (`python lab04_pipeline.py --fast`). Until then graph answers carry the load date.
3. The document index is out of step with the documents. Knowledge Management on-call runs `python refresh_index.py` and checks `python monitor.py`. If a withdrawn document was still indexed, the audit table is searched for answers that cited it.
4. The pipeline fails on a change that is already in production. The change is reverted to the last version that passed, the pipeline is run, and the incident runbook for a wrong metric is opened if a metric or its definition was involved.

## Escalation

| Level | Who | When they are called | Decision they can take |
|---|---|---|---|
| 1 | On-call engineer of the owning team | At once, by the monitor's alert | Restart, reload, revert a change, withdraw a metric |
| 2 | Assistant product owner and the data owner of the domain | If not contained within 30 minutes, or at once for a wrong metric given to an executive | Take the assistant out of service, approve a correction notice to users |
| 3 | Head of information security and the chief data officer | Any suspected exposure of restricted data, or an incident open for more than 4 hours | Notify compliance, suspend a data source |

## Not ready until

- The authorization tests pass 40 of 40 against production policy data, and the result is on record.
- The decision point runs with more than one instance and has been stopped in a drill.
- Each objective above has an alert that reaches a named on-call rota.
- The wrong-metric runbook has been walked through once by the people who will be on call.
- Latency has been measured with the planner that will be used in production.
