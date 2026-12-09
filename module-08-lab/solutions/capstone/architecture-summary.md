# Architecture summary: the enterprise semantic assistant for returns

Worked example. Veltra Retail is fictional. The numbers are from the run of 9 December 2026 with the rules planner, the local embedding model and the worked returns pack. Yours will differ if your pack or your code differs.

## What it is

An assistant for Veltra's finance, procurement and customer analysts. It answers from three sources: governed metrics computed by the metrics layer on the course warehouse, relationships held in a knowledge graph in GraphDB, and passages of approved policy documents retrieved from a pgvector index. It does not write SQL or SPARQL of its own, does not answer without evidence, asks back when a word has more than one governed meaning, and refuses what the asking user is not entitled to, with the refusal shown and logged.

## The layers

- Catalog and glossary: `glossary.json` with seven terms after the returns pack, owned by the stewards of each domain.
- Master data: the warehouse's golden records, 12 suppliers and 1,807 customers, owned by master data management.
- Metrics layer: `semantic_model.json` with eight metrics, compiled to SQL by `metrics.py` over the lab's views in the schema m08; the customer status model is built and tested by dbt. Each metric has a business owner.
- Ontology and physical graph: `graph/ontology.ttl` with SHACL shapes; five named graphs in GraphDB; twelve governed queries. Owned by the ontology working group and Data Engineering.
- Virtual graph: taught in Module 4 with Ontop. Not run in this lab.
- Retrieval index: 13 documents in pgvector with full-text search beside it, owned by Knowledge Management.
- Router and composition: a rules planner, a LangGraph graph, and the robustness checks of Module 8.
- Policy layer: one policy in Open Policy Agent, asked by the assistant, each tool and verification; database roles m08_* and row-level security in the warehouse and GraphDB's own security underneath. Owned by information security.
- Audit and traces: three tables in the schema m08.

## The five decisions

- ADR 1, ownership of semantics: a named core owned centrally, everything else owned in the domain. Evidence: a three-week central lead time against two marketing definition changes a month, in the Module 1 case.
- ADR 2, metric layer or direct SQL: every metric goes through the semantic layer. Evidence: hand-written SQL got the join, the time boundary, the security rule and the definition wrong in the Module 3 lab.
- ADR 3, physical or virtual graph: physical, loaded nightly with SHACL validation. Evidence: the risk questions need inference and validated golden keys.
- ADR 4, retrieval or graph traversal: relationships from the graph, rules from documents, composed questions decomposed. Evidence: the Module 6 comparison of both on relationship questions.
- ADR 5, centralised or distributed authorization: one decision point, enforcement at every point, stores as a second line. Evidence: about 0.9 milliseconds a decision and about 6 a request, one edit reaching every enforcement point, and deny when the decision point is down.

## What the domain added

The term GT-0306, the metric return_rate (refunds by return date over the gross amount of completed orders, by region, channel and quarter), the returns standard, a named graph of return reviews with one query, and a new metrics domain that the executive and finance analysts may use. The installer matched the owner's three control values (3.4, 4.0 and 5.9 percent). The pipeline passed afterwards: 40 of 40 authorization tests and 45 of 45 validation and change questions.

## Result on the held-out test set

Scored once, run number 1. Capstone 32 of 40, 80.0 percent (95 percent interval 65.2 to 89.5). Naive baseline 3 of 40, 7.5 percent (2.6 to 19.9). 30 questions gained, 1 lost, exact sign test p = 3e-08.

By dimension: metric correctness 5 of 5 (56.6 to 100.0); retrieval recall at 5, 5 of 5 (56.6 to 100.0); grounding 16 of 17 claims supported, 94.1 percent (73.0 to 99.0), below the threshold of 95, on 17 claims from seven open questions, reviewed by the author of the lab and not by an independent second pair; citation correctness 54 of 54 (93.4 to 100.0); authorization 42 of 42 (91.6 to 100.0); robustness 13 of 20, 65.0 percent (43.3 to 81.9), below the threshold of 80; false answers 0 of 4 (0.0 to 49.0); false refusals 1 of 12 (1.5 to 35.4); latency 0.54 seconds single-source and 0.32 composed at the 95th percentile; cost 0.000016 USD per successful answer at an assumed compute rate.

## Stated limits

1. Robustness misses its threshold. Three ambiguous questions were not recognised (H25, H28, H29) and four false premises were not corrected (H34, H36, H39, H40). The rules catch a governed word with two meanings, a description that fits several plants, and a premise that contradicts the glossary, the list of regions or three kinds of graph fact. They do not read a premise stated in free text about a policy (H34, H39), a wrong definition in the user's own words (H36), a claim about a share of spend (H40) or a vague evaluative question (H25, H29). H28 needs the amount of the order before the approval limits can be applied.
2. The assistant abstained on one answerable document question (H10): it routed a question about a plant's safety stock to the graph and found no plant named. That is the one question the baseline got right and the capstone got wrong.
3. Forty questions show an improvement over this baseline. They do not establish production performance: the interval of the capstone score is 24 points wide, and three dimensions rest on four or five questions.
4. The baseline is a rule-based stand-in whose faults are built in, so the size of the gain is partly a property of the stand-in. A model on raw tables was not run.
5. The planner is rules. No language model planned or read any question. The 42 authorization tests were not run with a model planner.
6. Grounding was reviewed on 17 claims, by the author. The one partial verdict is the metric claim: its evidence shows the definition and the request but not the rows behind the figure. Two answers in the review were supported and less focused than they should be: the corrective action question was answered with the whole table, and the purchase order question with every approval limit. The scorecard has no dimension for relevance.
7. The test set and the assistant have one author. The set was written after the robustness rules and scored once, and nothing was changed afterwards.
