"""The metrics layer and its typed tool, provided. It stands in for MetricFlow or Cube: metrics are defined once in
semantic_model.json and compiled to SQL here, which runs on the lab's views in the course warehouse (schema m08). The
assistant can ask only for what the model defines.

Module 7 adds the enforcement point. query_metric() takes the asking user. It asks the policy decision point through
guard(), and then runs the SQL under the user's own database role, so PostgreSQL's grants and row-level security apply
to every metric query. A request never contains SQL."""
import json
from pathlib import Path
from pydantic import BaseModel, Field
import psycopg
import enforce, module6, ops, warehouse

HERE = Path(__file__).resolve().parent

def model():
    """semantic_model.json, read on every call so that a change to a definition takes effect without restarting anything."""
    return json.loads((HERE / "semantic_model.json").read_text(encoding="utf-8"))
MODEL = model()

class MetricRequest(BaseModel):
    """What the assistant may ask of the metrics layer."""
    metric: str = Field(description="Name of a metric in the semantic model, for example net_revenue")
    group_by: list[str] = Field(default_factory=list, description="Dimensions to break the metric down by")
    filters: dict[str, list[str]] = Field(default_factory=dict, description="Dimension name to the values to keep, for example {'region': ['South'], 'quarter': ['FY26-27 Q2']}")

class MetricResult(BaseModel):
    request: MetricRequest
    rows: list[dict]
    sql: str
    unit: str
    label: str
    definition: str
    version: int
    scope: str = ""          # set when row-level security limited the rows this user's role could see

def fmt(value, unit):
    """How a value is written in an answer and found again when the answer is verified: rupees and counts without decimals,
    percentages with one."""
    return f"{value:.1f}" if unit == "percent" else f"{value:,.0f}"

def dimension_values(name):
    """The values a dimension can take. For supplier they are read from the warehouse's master data."""
    values = model()["dimensions"][name]["values"]
    if isinstance(values, list): return values
    return [f"{k} {n}" for k, n in ops.con().execute("SELECT supplier_key, supplier_name FROM m08.dim_supplier ORDER BY 1")]

def catalog():
    """The capabilities of the metrics layer in a form that can be shown to a planner: names, descriptions, dimensions."""
    return {name: {"label": m["label"], "description": m["description"], "unit": m["unit"], "dimensions": m["dimensions"], "domain": m["domain"]}
            for name, m in model()["metrics"].items()}

def compile_sql(req, mdl=None):
    mdl = mdl or model(); m = mdl["metrics"][req.metric]
    where, params = [], []
    for dim, values in req.filters.items():
        where.append(f"{dim} IN ({', '.join(['%s'] * len(values))})"); params += values
    quarters = req.filters.get("quarter") or mdl["dimensions"]["quarter"]["values"]
    expr = m["expression"].replace("{quarter_filter}", "quarter IN (" + ", ".join(f"'{q}'" for q in quarters) + ")")
    cols = ", ".join(req.group_by)
    sql = (f"SELECT {cols + ', ' if cols else ''}{expr} AS value\nFROM ({m['base']}) base"
           + (f"\nWHERE {' AND '.join(where)}" if where else "") + (f"\nGROUP BY {cols}\nORDER BY {cols}" if cols else ""))
    return sql, params

def run_as(user, sql, params=()):
    """Run one statement as the user's database role. The role lasts for this transaction only."""
    con = ops.con()
    with con.transaction():
        con.execute(psycopg.sql.SQL("SET LOCAL ROLE {}").format(psycopg.sql.Identifier(warehouse.role(user))))
        con.execute("SET LOCAL search_path = m08")
        cur = con.execute(sql, params)
        names = [d.name for d in cur.description]
        return [dict(zip(names, (float(v) if hasattr(v, "as_tuple") else v for v in row))) for row in cur.fetchall()]

def compute_for_pipeline(req):
    """Compile and run a metric as the pipeline's own identity, the owner of the tables. No user is being answered, so no
    user's entitlement applies. Only the pipeline and the monitor call this: it is how a metric is checked before release,
    including while it is withdrawn from users."""
    mdl = model(); sql, params = compile_sql(req, mdl)
    con = ops.con()
    with con.transaction():
        con.execute("SET LOCAL search_path = m08")
        cur = con.execute(sql, params); names = [d.name for d in cur.description]
        return [dict(zip(names, (float(v) if hasattr(v, "as_tuple") else v for v in row))) for row in cur.fetchall()]

def query_metric(req, user, point="metrics tool"):
    """Run a metric request for a user. Raises ValueError when the request asks for something the model does not define,
    and enforce.Denied when the user may not use the metric's domain."""
    mdl = model()
    problems = module6.validate_request(req, mdl)
    if problems:
        raise ValueError("; ".join(problems))
    m = mdl["metrics"][req.metric]
    decision = enforce.guard(user, "metrics", m["domain"], point, {"metric": req.metric, "version": m["version"], "filters": req.filters, "group_by": req.group_by})
    sql, params = compile_sql(req, mdl)
    try:
        rows = run_as(user, sql, params)
    except psycopg.errors.InsufficientPrivilege as e:            # the decision point said yes and the database says no: the two disagree
        ops.record(user, decision.get("role"), "database", "metrics", m["domain"], "deny", f"PostgreSQL refused the query: {str(e).splitlines()[0]}", {"metric": req.metric})
        raise enforce.Denied(f"The database role {warehouse.role(user)} has no grant for the views of {req.metric}. The grants are out of step with the policy: run sync_grants.", "metrics", m["domain"])
    scope = ""
    if m.get("row_scope"):                                        # which values of the scoped dimension this role can see at all
        seen = [r["v"] for r in run_as(user, f"SELECT DISTINCT {m['row_scope']} AS v FROM ({m['base']}) base ORDER BY 1")]
        if len(seen) < len(mdl["dimensions"][m["row_scope"]]["values"]): scope = f"only the rows this user may see: {m['row_scope']} {', '.join(seen) or 'none'}"
    if decision.get("audit_id"):
        ops.add_detail(decision["audit_id"], {"result_hash": ops.result_hash(rows), "rows": len(rows)})
    shown = sql
    for p in params: shown = shown.replace("%s", f"'{p}'", 1)
    return MetricResult(request=req, rows=rows, sql=shown, unit=m["unit"], label=m["label"], definition=m["description"], version=m["version"], scope=scope)
