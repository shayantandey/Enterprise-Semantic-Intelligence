# Authorization matrix template

One row for each data source your assistant reads. A source with an empty cell is a way around the other rows.
The first row is filled in from this lab as an example. Replace it with your own.

| Data source | How the user's identity reaches it | Where the decision is taken | Where it is enforced | Where it is recorded | Test that proves it |
|---|---|---|---|---|---|
| Warehouse and metrics (PostgreSQL, the lab's views in schema m07) | The service sets the database session role to the user's role, m07_<user> | Open Policy Agent, policy/authz.rego | The metrics tool's guard; PostgreSQL grants and row-level security | m07.audit, with metric, filters and result hash | T01 to T03, T10 to T13, T22 |
| | | | | | |
| | | | | | |
| | | | | | |
| Composed answers | | | | | |

Questions to answer under the table:

1. Which source can be reached without passing an enforcement point? (In this lab: GraphDB through the shared service account lab_service, which reads every named graph.)
2. Which enforcement point holds a copy of a rule, and how is the copy kept in step with the policy?
3. What does a user see, and what is recorded, when one source of a composed answer is denied?
4. What happens at each enforcement point when the decision point gives no answer?
