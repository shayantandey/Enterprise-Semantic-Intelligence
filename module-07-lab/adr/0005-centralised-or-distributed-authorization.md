# ADR 5: Centralised or distributed authorization

Status: TODO (proposed, accepted or superseded)
Date: TODO
Deciders: TODO (roles, for example: head of information security, data platform lead, product owner of the assistant)

## Context

TODO: two or three sentences. The assistant reads three kinds of store on behalf of users with different entitlements.
Say what goes wrong when each store and each tool holds its own copy of the rules, and what the course's authorization
matrix asks for (one policy source, a named enforcement point for each resource).

## Decision

TODO: state where an authorization decision is taken, where it is enforced, and which stores keep an enforcement of
their own. Say what happens when the decision point gives no answer.

## Evidence

TODO: copy at least three measurements from the output of lab06_adr5.py: the cost of a decision in milliseconds, what one
change of entitlement did and did not reach, and what happened with the decision point down. Add the result of the
authorization tests (how many of 40) and what that number can and cannot show.

## Consequences

TODO: what the decision costs and what it obliges you to run. Think about: the decision point as a service with its own
availability objective, the synchronisation of database grants, who may change the policy and how a change is tested,
and what a new data source has to do to join.

## Alternatives considered

TODO: at least two, each with the reason it was not chosen. For example: rules in each tool, the catalog as the policy
source, a prompt instruction.

## Revisit when

TODO: the observations that would reopen this decision.
