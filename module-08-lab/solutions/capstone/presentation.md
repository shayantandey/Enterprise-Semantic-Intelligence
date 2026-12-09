# Presentation to the review panel: ten minutes, then five of questions

Worked example, for the returns domain.

## 1. Architecture (2 minutes)

Three sources, one router, one policy. Metrics come from the semantic layer and never from generated SQL. Relationships come from named graph queries. Rules come from quoted passages of approved documents. Every claim carries a label and a citation that is fetched again before it is shown.

## 2. The five ADRs (2 minutes)

Ownership in the domains with a central core. Metrics only through the layer. A physical graph. Graph for relationships, retrieval for rules. One decision point with enforcement everywhere. The one we would defend longest is ADR 2: every wrong number in the baseline came from SQL written against raw tables.

## 3. Measured improvement over the baseline, with its interval (1 minute)

32 of 40 against 3 of 40 on a set we had not run before, scored once. Intervals 65.2 to 89.5 percent and 2.6 to 19.9 percent. 30 questions gained and 1 lost. The baseline is a stand-in with its faults built in, so we claim the direction and not the size.

## 4. The authorization tests (1 minute)

42 of 42: the 40 of Module 7 and two for the returns domain. All four authorization challenges in the held-out set were handled, among them a user claiming clearance in the question. The tests ran with the rules planner.

## 5. Cost per successful answer (1 minute)

0.000016 USD, which is compute only at an assumed rate, because nothing called a paid model. It is a floor. The real figure needs a run with a model planner.

## 6. Business value hypothesis (1 minute)

Halve the investigation effort for each disputed return figure within two quarters. The baseline is not yet taken, and we say how it will be.

## 7. Stated limits (2 minutes)

Robustness is 13 of 20, below the threshold of 80 percent. The assistant does not catch a false premise about a policy, a wrong definition in the user's words, a wrong claim about a share of spend, or a vague question. One answerable question was left unanswered because the router sent it to the graph. Grounding was reviewed on 17 claims by the author, 16 supported and one partial, so it is below its threshold too. Forty questions cannot establish production performance. No model was in the loop. One author wrote the test and the assistant.
