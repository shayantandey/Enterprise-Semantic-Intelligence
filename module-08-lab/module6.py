"""Module 6 in worked form, provided. These are the functions you wrote in the Module 6 lab: the metric tool's request
check, source selection and routing, the composition of the supplier review question, provenance labels, the quote check
and the sufficiency rule. Module 7 does not change them. The authorization decision of Module 6 (decide) is gone: Module 7
replaces it with the policy decision point and the enforcement points of lab 1."""
import re
from datetime import date

def validate_request(req, model):
    """Return a list of problems with a metric request; an empty list means it may run.

    req has .metric (str), .group_by (list of dimension names) and .filters (dict: dimension name -> list of values).
    model is semantic_model.json as a dict: model["metrics"][name]["dimensions"] lists the dimensions a metric supports,
    model["dimensions"][name]["values"] lists a dimension's values (for supplier it is the string "golden_supplier": accept any value),
    and a metric may carry "requires_group_by", a list of dimensions that must be in group_by.
    Report, in plain words: a metric that is not in the model; a group_by or filter dimension the metric does not support;
    a filter value the dimension does not have; a missing required group_by. Report every problem, not only the first."""
    problems = []
    m = model["metrics"].get(req.metric)
    if m is None:
        return [f"'{req.metric}' is not a metric in the semantic model. Modelled metrics: {', '.join(model['metrics'])}"]
    for dim in list(req.group_by) + list(req.filters):
        if dim not in m["dimensions"]:
            problems.append(f"metric {req.metric} cannot be broken down or filtered by '{dim}'. Its dimensions: {', '.join(m['dimensions'])}")
    for dim, values in req.filters.items():
        allowed = model["dimensions"].get(dim, {}).get("values")
        if isinstance(allowed, list):
            problems += [f"'{v}' is not a value of {dim}. Values: {', '.join(allowed)}" for v in values if v not in allowed]
    for dim in m.get("requires_group_by", []):
        if dim not in req.group_by:
            problems.append(f"metric {req.metric} must be grouped by {dim}")
    return problems

# Two statements of the kind a language model writes for "net revenue in the South region last quarter". The lab's author wrote
# them to show errors a model typically makes. No model produced them, and both run without error.

def select_sources(question, terms):
    """Return the sources a question needs, as a list in the order metrics, graph, documents.

    terms is routing_terms.json: {"metrics": [...], "graph": [...], "documents": [...]}, each a list of lower-case words or phrases.
    A source is needed when at least one of its terms occurs in the question as a whole word or phrase, ignoring case:
    'spend' must not match inside 'suspended'. A question can need several sources. Return [] when nothing matches."""
    q = question.lower()
    return [source for source in ("metrics", "graph", "documents")
            if any(re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", q) for t in terms[source])]

def route_after_plan(state):
    """Return "authorize" when the plan has at least one step, otherwise "abstain". state["plan"].steps is the list of steps."""
    return "authorize" if state["plan"].steps else "abstain"

def route_after_authorize(state):
    """Return "execute" when at least one step was allowed, otherwise "refuse". state["allowed"] is the list of allowed steps."""
    return "execute" if state["allowed"] else "refuse"

def route_after_execute(state):
    """Return "abstain" when state["abstention"] holds a reason (a string), otherwise "compose"."""
    return "abstain" if state.get("abstention") else "compose"

def policy_terms(passage):
    """Provided. Read the three grounds for review out of the retrieved policy passage. Returns None if any is missing,
    in which case the assistant abstains: it must not fall back on grounds it was not shown."""
    a = re.search(r"MAJOR audit finding was recorded at one of its sites in the last (\d+) months", passage)
    r = re.search(r"issued an alert naming the supplier in the last (\d+) days", passage)
    q = re.search(r"quality approval is ([A-Z]+) or ([A-Z]+)", passage)
    if not (a and r and q): return None
    return {"audit_months": int(a.group(1)), "alert_days": int(r.group(1)), "approval_states": [q.group(1), q.group(2)]}

def supplier_key(text):
    """Provided. 'G-SUP-0006 Deccan Spice Mills' or 'https://example.org/id/G-SUP-0006' -> 'G-SUP-0006'."""
    return re.search(r"G-SUP-\d{4}", text).group(0)

def months_before(day, months):
    """Provided. The same day of the month, `months` months earlier: months_before(date(2026, 11, 1), 12) is 2025-11-01."""
    y, m = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(y, m + 1, min(day.day, 28))

def review_grounds(terms, finding_rows, alert_rows, approval_rows, today):
    """Return {supplier key: [reason, ...]} for every supplier that meets at least one ground for review.

    terms          the dict from policy_terms(): {"audit_months": 12, "alert_days": 90, "approval_states": ["INACTIVE", "SUSPENDED"]}
    finding_rows   graph rows: {"supplier": "<iri>", "finding": "<iri>", "grade": "MAJOR", "findingDate": "2026-09-02", ...}
                   a finding counts when its grade is MAJOR and its date is on or after months_before(today, terms["audit_months"])
    alert_rows     graph rows: {"supplier": "<iri>", "alert": "<iri>", "issuedOn": "2026-10-20", ...}
                   an alert counts when it was issued no more than terms["alert_days"] days before today
    approval_rows  graph rows: {"supplier": "<iri>", "status": "APPROVED" or "INACTIVE" or "SUSPENDED", ...}
    today          a datetime.date
    A reason is a dict: {"kind": "audit", "id": "AF-02"}, {"kind": "regulator", "id": "RN-2026-014"} or {"kind": "approval", "status": "INACTIVE"}.
    The id is the last part of the finding's or the alert's IRI. Use supplier_key() for the supplier, and date.fromisoformat(row["findingDate"][:10]) for a date."""
    out = {}
    since = months_before(today, terms["audit_months"])
    for r in finding_rows:
        if r["grade"] == "MAJOR" and date.fromisoformat(r["findingDate"][:10]) >= since:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "audit", "id": r["finding"].rsplit("/", 1)[-1]})
    for r in alert_rows:
        if (today - date.fromisoformat(r["issuedOn"][:10])).days <= terms["alert_days"]:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "regulator", "id": r["alert"].rsplit("/", 1)[-1]})
    for r in approval_rows:
        if r["status"] in terms["approval_states"]:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "approval", "status": r["status"]})
    return out

def above_threshold(share_rows, threshold):
    """Return {supplier key: share} for the suppliers whose share of procurement spend is MORE than threshold percent.
    share_rows are metric rows: {"supplier": "G-SUP-0006 Deccan Spice Mills", "value": 19.0}."""
    return {supplier_key(r["supplier"]): r["value"] for r in share_rows if r["value"] > threshold}

def label_for(evidence):
    """Return the provenance label of a piece of evidence, from evidence.kind:
         "metric"          -> "calculated metric"       a number computed by the metrics layer from a governed definition
         "passage"         -> "retrieved fact"          text quoted from a document
         "graph_stated"    -> "retrieved fact"          a fact stated in the graph
         "graph_inferred"  -> "inferred relationship"   a relationship the reasoner or a query derived from stated facts
       Any other kind is a programming error: raise ValueError. Never return "model interpretation" here: that label is for
       text that has no evidence behind it."""
    labels = {"metric": "calculated metric", "passage": "retrieved fact", "graph_stated": "retrieved fact", "graph_inferred": "inferred relationship"}
    if evidence.kind not in labels:
        raise ValueError(f"no provenance label for evidence of kind '{evidence.kind}'")
    return labels[evidence.kind]

def verify_quote(quote, source_text):
    """Return True when the quote really is in the source text.

    Compare after collapsing every run of whitespace to one space and ignoring case, so that a line break in the source does
    not fail a correct quote. Nothing else is forgiven: every number and every word of the quote must be present, in order.
    An empty quote is never verified."""
    norm = lambda t: " ".join(t.split()).lower()
    return bool(quote.strip()) and norm(quote) in norm(source_text)

def unknown_names(query, passage):
    """Provided. Capitalised names in the query (after its first word) that the passage does not mention: 'Acme Foods'."""
    names = re.findall(r"(?<!^)(?<![.?!] )\b[A-Z][a-zA-Z]+\b", query.strip())
    return [n for n in names if n.lower() not in passage.lower()]

def insufficient(step, found):
    """Return a reason (a string) when the evidence found for one step is not enough to answer from, or None when it is.

    step is a Step (with .purpose, and .doc.query for a documents step); found is the list of Evidence the step produced.
    A passage carries .values["coverage"], the share of the question's word stems that occur in it, and .values["text"].
    Test in this order:
      1. nothing was found                              -> "No evidence was found for: <purpose>."
      2. a passage has coverage below 0.5               -> "The best passage found does not cover the question (coverage 0.36): <purpose>."
      3. the question names something the passage does not mention: unknown_names(step.doc.query, text) is not empty
                                                        -> "The best passage found does not mention Acme, Foods: <purpose>."
    The assistant answers from the steps that have enough evidence and lists the others as not answered. When no step has
    enough, or a composed question lacks any one of its parts, it abstains."""
    if not found:
        return f"No evidence was found for: {step.purpose}."
    for e in found:
        if e.kind != "passage": continue
        if e.values.get("coverage", 1.0) < 0.5:
            return f"The best passage found does not cover the question (coverage {e.values['coverage']:.2f}): {step.purpose}."
        missing = unknown_names(step.doc.query, e.values.get("text", ""))
        if missing:
            return f"The best passage found does not mention {', '.join(missing)}: {step.purpose}."
    return None
