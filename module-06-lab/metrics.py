"""The metrics layer and its typed tool, provided. It stands in for MetricFlow or Cube: metrics are defined once in
semantic_model.json and compiled to SQL here, which runs on the course warehouse. The assistant can ask only for what the
model defines.

A request names a metric, the dimensions to group by and filters on dimension values. It never contains SQL."""
import json
from pathlib import Path
from pydantic import BaseModel, Field
import labkit, wh

HERE = Path(__file__).resolve().parent
MODEL = json.loads((HERE / "semantic_model.json").read_text(encoding="utf-8"))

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

def fmt(value, unit):
    """How a value is written in an answer and found again when the answer is verified: rupees without decimals, percentages with one."""
    return f"{value:.1f}" if unit == "percent" else f"{value:,.0f}"

def dimension_values(name):
    """The values a dimension can take. For supplier they are read from the warehouse's master data."""
    values = MODEL["dimensions"][name]["values"]
    if isinstance(values, list): return values
    return [f"{r['golden_key']} {r['supplier_name']}" for r in wh.rows("SELECT golden_key, supplier_name FROM mdm.golden_supplier ORDER BY 1")]

def catalog():
    """The capabilities of the metrics layer in a form that can be shown to a planner: names, descriptions, dimensions."""
    return {name: {"label": m["label"], "description": m["description"], "unit": m["unit"], "dimensions": m["dimensions"], "domain": m["domain"]}
            for name, m in MODEL["metrics"].items()}

validate_request = labkit.use("lab01_metric_tool", "validate_request")

def compile_sql(req):
    m = MODEL["metrics"][req.metric]
    where, params = [], []
    for dim, values in req.filters.items():
        where.append(f"{dim} IN ({', '.join(['%s'] * len(values))})"); params += values
    quarters = req.filters.get("quarter") or MODEL["dimensions"]["quarter"]["values"]
    expr = m["expression"].replace("{quarter_filter}", "d.fiscal_year || ' ' || d.fiscal_quarter IN (" + ", ".join(f"'{q}'" for q in quarters) + ")")
    cols = ", ".join(req.group_by)
    sql = (f"SELECT {cols + ', ' if cols else ''}{expr} AS value\nFROM ({m['base']}) base"
           + (f"\nWHERE {' AND '.join(where)}" if where else "") + (f"\nGROUP BY {cols}\nORDER BY {cols}" if cols else ""))
    return sql, params

def query_metric(req):
    """Run a metric request. Raises ValueError listing the problems when the request asks for something the model does not define."""
    problems = validate_request(req, MODEL)
    if problems:
        raise ValueError("; ".join(problems))
    m = MODEL["metrics"][req.metric]
    sql, params = compile_sql(req)
    rows = wh.rows(sql, params)
    for r in rows:
        if r["value"] is not None: r["value"] = float(r["value"])
    shown = sql
    for p in params: shown = shown.replace("%s", f"'{p}'", 1)
    return MetricResult(request=req, rows=rows, sql=shown, unit=m["unit"], label=m["label"], definition=m["description"], version=m["version"])
