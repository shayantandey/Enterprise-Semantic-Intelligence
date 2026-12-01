# Incident runbook: the assistant gave a wrong metric value

Corvane Pharma is fictional. The commands are those of the lab.

Severity: high when a wrong value reached an executive or left the company, medium otherwise. It rises if the value was used in a decision or a filing.
Owner of this runbook: assistant product owner, with the data steward of the metric's domain

## 1. Detect

Signals: the reconciliation check fails in the pipeline or the monitor (metrics layer against the finance ledger's control totals); a user reports a number that differs from a published report; a definition changed without a pipeline run.

Confirm within five minutes: run `python lab04_pipeline.py --fast` and read stage 4. If the metric's totals differ from the control totals, the value is wrong. A verified citation on the answer proves nothing here: verification re-runs the same calculation.

## 2. Contain

Withdraw the metric at the policy decision point. Add the metric to `withdrawn_metrics` in the policy data with the incident number as the reason and load it into Open Policy Agent. One change stops the value at every enforcement point. The on-call engineer may do this without approval. Users who ask for the metric get a refusal that names the incident. Other metrics keep working.

## 3. Scope

Find when the wrong values started and who received them from the audit table `ops.audit`: rows with point 'metrics tool', decision 'allow' and detail->>'metric' equal to the metric, ordered by `at`. The field detail->>'result_hash' changes at the moment the calculation changed, which dates the fault. List user_id, request_id and detail->>'filters' for every row since then. `ops.spans` gives the full trace of each request.

## 4. Fix

Find the change: compare semantic_model.json, the dbt project and the glossary with the last versions that passed the pipeline. A change of SQL without a change of version is the usual cause. Correct it as a normal change: through the pipeline, never by editing production.

## 5. Verify and release

The pipeline must pass in full: dbt tests, SHACL shapes, consistency, reconciliation against the control totals, the 40 authorization tests and the validation set. The data owner of the metric's domain then approves the release, and the on-call engineer removes the metric from `withdrawn_metrics` and loads the policy. Ask the question once as a test user and compare with the ledger.

## 6. Communicate

Within one hour of containment the product owner tells every user on the scope list which of their answers were wrong, the wrong value, the right value and the period affected. The data owner is told at once. If a wrong value went into a board paper or an external report, the head of the function and compliance are told the same day.

## 7. Review

Within five working days, record the timeline, the cause, how long the wrong value was live and how it was found. Change one control so that the same fault is caught earlier. Here: the reconciliation check runs on every change to semantic_model.json and hourly in the monitor, and a change to a metric's SQL without a new version fails the pipeline.
