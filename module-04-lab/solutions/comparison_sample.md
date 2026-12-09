# Physical graph and virtual graph compared (sample answer for exercise 11)

Figures are from runs on one Linux machine on 8 December 2026, before the refresh of exercise 12. Yours will differ.

| Criterion | Physical graph (repository veltra) | Virtual graph (repository veltra-virtual) |
|---|---|---|
| Query latency: cq1 and cq4, in ms (measured) | cq1 16 ms, cq4 14 ms | cq1 776 ms, cq4 120 ms |
| Freshness: rows for cq1 after a new agreement is added to the warehouse (measured) | 3 rows: the new agreement appears only after the next load | 4 rows: the new agreement appears at once |
| Operational complexity (observed) | A repository with a ruleset and shapes, a load script, a refresh, and monitoring of rejected loads | A mapping file, a JDBC driver, a network route from GraphDB to the warehouse and a database account. Query load lands on the warehouse. A renamed column breaks the mapping. FILTER NOT EXISTS is not supported, so one query had to be rewritten. |
| Semantic consistency (observed) | OWL 2 RL inference (41 organizations found), SHACL on every write, identifiers reconciled once in the load | No inference in this set-up (0 organizations found), no write to validate, identifiers reconciled only where a mapping joins the crosswalk |

Both graphs here read a small warehouse on the same laptop. The direction of the latency difference carries over to a real system. The size of it does not.
