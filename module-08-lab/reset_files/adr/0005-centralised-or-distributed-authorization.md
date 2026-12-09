# ADR 5: Centralised or distributed authorization

Status: accepted
Date: 1 November 2026
Deciders: head of information security, data platform lead, product owner of the assistant

## Context

The assistant reads the warehouse, the supply graph and the document index for users with different entitlements. In
Module 6 the rule lived in one Python function over a JSON file and the tools trusted the assistant. A user entitled to
a metric and not to the supplier contract must not receive the contract through any path: graph traversal, retrieval,
intermediate state or the final answer. With a copy of the rules in each tool and each store, a change has to be made in
several places and languages, and the copies can disagree without anyone noticing. The course's authorization matrix
asks for one policy source and a named enforcement point for each resource.

## Decision

Decisions are centralised and enforcement is distributed. One policy (policy/authz.rego with policy/data.json) is
evaluated by one decision point, Open Policy Agent. Every enforcement point asks it and holds no rule of its own: the
assistant before each step, the metrics tool, the graph tool, retrieval and citation verification. The stores keep
their own enforcement underneath as a second line: PostgreSQL grants and row-level security on the lab's views in the course warehouse, the
entitlement filter inside the retrieval SQL, and a dataset limited to the entitled named graphs in GraphDB. The
database grants are generated from the policy data by sync_grants. When the decision point gives no answer, the request
is denied.

## Evidence

Measured with lab06_adr5.py on the lab machine:

- A decision costs about 0.9 ms (median of 200, 95th percentile 1.1 ms) against 0.0001 ms for a lookup in the
  application. The audit table shows about 6 decisions a request, so about 6 ms a request.
- One edit to the policy data, loaded into OPA, changed the finance analyst's answer on audit findings from refused
  to answered at every enforcement point, with no tool changed or restarted.
- The same kind of edit for a metric domain did not reach the database: the decision point said allow and PostgreSQL
  still refused until sync_grants had run. The two disagreed in between.
- With the decision point unreachable every decision was a deny, so the assistant answered nothing. PostgreSQL's grants
  kept working.

The authorization tests pass 40 of 40. The 95 percent Wilson interval for 40 of 40 is 91.2 to 100 percent, so the suite
shows that every cell and path we wrote a test for behaves as specified. It does not show that no path exists that we
did not think of.

## Consequences

- The decision point is a production service. It needs an availability objective at least as high as the assistant's,
  more than one instance, and a monitor, because the assistant fails closed with it.
- Database grants are a copy of the policy. sync_grants runs on every policy change, and test T22 and the monitor check
  that the copy agrees.
- A policy change is a change to code: it is reviewed, it runs the 40 tests in the pipeline, and it has an owner in
  information security with the data owner of each domain.
- A new source joins by calling guard() at its entry and by declaring its resources in the policy data. It does not
  write rules.
- Every decision adds about a millisecond and one audit row. At the lab's volume that is nothing. At production volume
  the audit table needs retention and partitioning.
- Inference crosses named graphs. Inferred relationships have to be given a home graph, or access control by named
  graph does not cover them.

## Alternatives considered

- Rules in each tool and store (fully distributed). Rejected: Module 6 showed one function is easy, and five copies in
  Python, SQL, SPARQL and Rego are five things to keep equal. No single place answers "who can see contracts".
- The catalog as the policy source. Rejected for enforcement: the catalog records the policies and enforces access to
  its own metadata. It does not enforce access in the warehouse, the graph or the index.
- A prompt instruction telling the model what each role may see. Rejected: a prompt is an input the model weighs, and
  text in a question or a document can outweigh it. The restricted evidence would already be in the model's context.
- Central decision without native enforcement in the stores. Rejected: one missed call to guard() would then expose a
  table. The grants are the second line.

## Revisit when

- The decision point's availability falls below the assistant's objective, or its latency shows up in the 95th
  percentile of requests.
- A store cannot be made to enforce the policy natively and the application check becomes the only line.
- Entitlements need attributes the role model cannot express, such as purpose of use or time-limited access.
- A second assistant or another consumer needs the same decisions: the case for the central point gets stronger.
