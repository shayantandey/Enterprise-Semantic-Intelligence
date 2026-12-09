"""Lab 1. Three ways to get one number, and the check that keeps the metrics tool to what the model defines.

Run:  python lab01_metric_tool.py
You write validate_request. The rest is provided."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))

def validate_request(req, model):
    """Return a list of problems with a metric request; an empty list means it may run.

    req has .metric (str), .group_by (list of dimension names) and .filters (dict: dimension name -> list of values).
    model is semantic_model.json as a dict: model["metrics"][name]["dimensions"] lists the dimensions a metric supports,
    model["dimensions"][name]["values"] lists a dimension's values (for supplier it is the string "golden_supplier": accept any value),
    and a metric may carry "requires_group_by", a list of dimensions that must be in group_by.
    Report, in plain words: a metric that is not in the model; a group_by or filter dimension the metric does not support;
    a filter value the dimension does not have; a missing required group_by. Report every problem, not only the first."""
    # Answer. Hint given: start with problems = []; if the metric is unknown return one problem naming the modelled metrics; then loop over group_by, filters and requires_group_by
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
RAW_SQL = """SELECT SUM(o.gross_amount) FROM sales.order_header o JOIN ref.store s USING (store_id)
WHERE s.region_id = 'S' AND o.order_date BETWEEN '2026-07-01' AND '2026-09-30'"""
                       # given only the question: gross for net, and cancelled orders are counted as sales
SCHEMA_AWARE_SQL = """SELECT SUM(o.gross_amount) - SUM(r.refund_amount)
FROM sales.order_header o JOIN ref.store s USING (store_id) LEFT JOIN sales.return_line r USING (order_id)
WHERE s.region_id = 'S' AND o.status = 'COMPLETED' AND o.order_date BETWEEN '2026-07-01' AND '2026-09-30'"""
                       # given the schema: cancelled orders left out, but discounts forgotten, refunds dated by the sale and not the
                       # return, and an order with two returned lines has its whole value counted twice

def main():
    import metrics, wh
    raw = float(wh.rows(RAW_SQL)[0]["sum"]); aware = float(wh.rows(SCHEMA_AWARE_SQL)[0]["?column?"])
    res = metrics.query_metric(metrics.MetricRequest(metric="net_revenue", filters={"region": ["South"], "quarter": ["FY26-27 Q2"]}))
    right = res.rows[0]["value"]
    print("Net revenue in the South region last quarter (FY26-27 Q2), INR, three ways:\n")
    import labkit
    labkit.table([["raw text-to-SQL", f"{raw:,.0f}", f"{raw - right:+,.0f}", "gross amount, and cancelled orders counted as sales"],
                  ["schema-aware text-to-SQL", f"{aware:,.0f}", f"{aware - right:+,.0f}", "discounts not deducted; refunds dated by the sale; orders with two returned lines counted twice"],
                  ["semantic-layer query", f"{right:,.0f}", "+0", "the governed definition, version " + str(res.version)]],
                 ["pattern", "answer", "difference", "why"])
    print("\nThe request the assistant sends, and the SQL the metrics layer compiles from it:\n")
    print("  " + res.request.model_dump_json()); print("\n  " + res.sql.replace("\n", "\n  ")[:1800])
    print("\nRequests for things the model does not define are refused before any SQL is written:\n")
    for req in (metrics.MetricRequest(metric="ebitda"), metrics.MetricRequest(metric="net_revenue", group_by=["supplier"]),
                metrics.MetricRequest(metric="net_revenue", filters={"region": ["South India"]}), metrics.MetricRequest(metric="procurement_spend_share")):
        try:
            metrics.query_metric(req); print("  ran:", req.model_dump_json())
        except ValueError as e:
            print(f"  refused {req.model_dump_json(exclude_defaults=True)}\n          {e}")
    print("\nNext: python check.py 1")

if __name__ == "__main__":
    main()
