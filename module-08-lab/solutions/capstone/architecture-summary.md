# Architecture summary: the enterprise semantic assistant for returns

Worked example. Corvane Pharma is fictional. The numbers are from the run of 1 December 2026 with the rules planner, the local embedding model and the worked returns pack. Yours will differ if your pack or your code differs.

## What it is

An assistant for Corvane's finance, procurement and commercial staff. It answers from three sources: governed metrics computed by the metrics layer in PostgreSQL, relationships held in a knowledge graph in GraphDB, and passages of approved policy documents retrieved from a pgvector index. It does not write SQL or SPARQL of its own, does not answer without evidence, asks back when a word has more than one governed meaning, and refuses what the asking user is not entitled to, with the refusal shown and logged.

## The layers

- Catalog and glossary: `glossary.json` with seven terms after the returns pack, owned by the stewards of each domain.
- Master data: golden keys for 10 suppliers and 60 customers in the warehouse dimensions, owned by master data management.
- Metrics layer: `semantic_model.json` with eight metrics, compiled to SQL by `metrics.py`; the customer status model is built and tested by dbt. Each metric has a business owner.
- Ontology and physical graph: `graph/ontology.ttl` with SHACL shapes; five named graphs in GraphDB; eleven governed queries. Owned by the ontology working group and Data Engineering.
- Virtual graph: taught in Module 4 with Ontop. Not run in this lab.
- Retrieval index: 12 documents in pgvector with full-text search beside it, owned by Knowledge Management.
- Router and composition: a rules planner, a LangGraph graph, and the robustness checks of Module 8.
- Policy layer: one policy in Open Policy Agent, asked by the assistant, each tool and verification; PostgreSQL roles and GraphDB security underneath. Owned by information security.
- Audit and traces: three PostgreSQL tables.

## The five decisions

- ADR 1, ownership of semantics: a named core owned centrally, everything else owned in the domain. Evidence: a three-week central lead time against two definition changes a month, in the retail scenario of the Module 1 lab.
- ADR 2, metric layer or direct SQL: every metric goes through the semantic layer. Evidence: hand-written SQL got the join, the time boundary, the security rule and the definition wrong in the Module 3 lab, which used a retail dataset.
- ADR 3, physical or virtual graph: physical, loaded nightly with SHACL validation. Evidence: the risk questions need inference and validated golden keys.
- ADR 4, retrieval or graph traversal: relationships from the graph, rules from documents, composed questions decomposed. Evidence: the Module 6 comparison of both on relationship questions.
- ADR 5, centralised or distributed authorization: one decision point, enforcement at every point, stores as a second line. Evidence: about 1.1 milliseconds a decision and about 7 a request, one edit reaching every enforcement point, and deny when the decision point is down.

## What the domain added

The term GT-RETURNRATE, the metric return_rate (credit notes for returned goods over gross invoiced amount), the returns standard, a named graph of return reviews with one query, and a new metrics domain that the executive and finance analysts may use. The installer matched the owner's three control values (3.5, 3.1 and 3.4 percent). The pipeline passed afterwards: 40 of 40 authorization tests and 45 of 45 validation and change questions.

## Result on the held-out test set

Scored once, run number 1. Capstone 30 of 40, 75.0 percent (95 percent interval 59.8 to 85.8). Naive baseline 4 of 40, 10.0 percent (4.0 to 23.1). 27 questions gained, 1 lost, exact sign test p = 2.2e-07.

By dimension: metric correctness 5 of 5 (56.6 to 100.0); retrieval recall at 5, 5 of 5 (56.6 to 100.0); grounding 10 of 10 claims supported (72.2 to 100.0), on ten claims from seven open questions, reviewed by the author of the lab and not by an independent second pair; citation correctness 58 of 58 (93.8 to 100.0); authorization 42 of 42 (91.6 to 100.0); robustness 11 of 20, 55.0 percent (34.2 to 74.2), below the threshold of 80; false answers 0 of 4 (0.0 to 49.0); false refusals 1 of 12 (1.5 to 35.4); latency 0.45 seconds single-source and 0.13 composed at the 95th percentile; cost 0.000008 USD per successful answer at an assumed compute rate.

## Stated limits

1. Robustness misses its threshold. Four ambiguous questions were not recognised (H25, H28, H29, H30) and five false premises were not corrected (H34, H36, H37, H39, H40). The rules catch a governed word with two meanings and a premise that contradicts the glossary, the list of regions or three kinds of graph fact. They do not read a premise stated in free text about a policy (H34, H39), a wrong definition in the user's own words (H36), a claim about a trend (H40) or a vague evaluative question (H25, H29). H37 was corrected in words the string check did not accept, which a reviewer would count as right.
2. The assistant abstained on one answerable document question for lack of evidence (H09). The sufficiency threshold that prevents false answers cost one false refusal in twelve.
3. Forty questions show an improvement over this baseline. They do not establish production performance: the interval of the capstone score is 26 points wide, and three dimensions rest on four or five questions.
4. The baseline is a rule-based stand-in whose faults are built in, so the size of the gain is partly a property of the stand-in. A model on raw tables was not run.
5. The planner is rules. No language model planned or read any question. The 42 authorization tests were not run with a model planner.
6. Grounding was reviewed on ten claims, by the author. Ten claims cannot show a rate of 95 percent: the interval starts at 72.2. Two answers in the review were supported and less relevant than they should be. Asked how net revenue is defined, the assistant gave the definition and also a four-quarter total nobody asked for. Asked who approves an order of EUR 300 thousand, it quoted the whole table of limits. The scorecard has no dimension for relevance.
7. The test set and the assistant have one author. The set was written before the robustness code and scored once, and nothing was changed afterwards.
