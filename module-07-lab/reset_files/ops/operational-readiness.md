# Operational-readiness sheet: executive Q&A assistant

Fill in every TODO. The objectives are in ops/slo.json and the measured values come from `python monitor.py`.

## Service level objectives

| Objective | Target | Measured today | How it is measured | Owner |
|---|---|---|---|---|
| Freshness of the warehouse and the customer status model | TODO | TODO | TODO | TODO |
| Freshness of each named graph | TODO | TODO | TODO | TODO |
| Document index in step with the approved documents | TODO | TODO | TODO | TODO |
| Latency, single-source question, 95th percentile | TODO | TODO | TODO | TODO |
| Latency, composed question, 95th percentile | TODO | TODO | TODO | TODO |
| Availability of the assistant | TODO | TODO | TODO | TODO |

## Semantic asset owners

| Asset | Business owner | Steward | What they approve |
|---|---|---|---|
| Glossary term and metric definitions | TODO | TODO | TODO |
| Ontology and SHACL shapes | TODO | TODO | TODO |
| Policy documents and their index | TODO | TODO | TODO |
| Authorization policy | TODO | TODO | TODO |

## Recovery steps

For each failure, the first three actions and who takes them.

1. The policy decision point does not answer: TODO
2. A named graph is older than its objective: TODO
3. The document index is out of step with the documents: TODO
4. The pipeline fails on a change that is already in production: TODO

## Escalation

| Level | Who | When they are called | Decision they can take |
|---|---|---|---|
| 1 | TODO | TODO | TODO |
| 2 | TODO | TODO | TODO |
| 3 | TODO | TODO | TODO |

## Not ready until

TODO: the conditions that must hold before the assistant is opened to executives, each one checkable.
