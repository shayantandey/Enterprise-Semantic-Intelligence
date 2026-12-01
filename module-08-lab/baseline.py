"""The naive baseline, provided: what the capstone is compared with.

It stands in for the baseline of Module 1, a language model given the raw tables and a pile of documents. No model is
called here, so that every pair measures the same thing without a key. It keeps that baseline's design faults:

  figures      keyword-to-SQL on the raw tables: 'revenue' is the sum of invoice amounts, a region is the code stored on
               the invoice, 'customers' is every row of the customer table. No semantic layer, no governed definition.
  everything   else: the single nearest passage in the document index, from any document, whoever asks.
  never        asks who the user is, asks a question back, checks a premise, or declines to answer.

Because these faults are built in, the size of the improvement over it is partly a property of this stand-in. The page
says how to read the comparison. To compare with a real model on raw tables, use the Module 1 harness with a key."""
import re
from types import SimpleNamespace
import data, docstore, embedder, ops

REGION_CODE = {"europe": "EU", "india": "IN", "north america": "NA", "america": "NA", "rest of world": "ROW"}     # the code on the invoice: 'EU' leaves out GB and CH

def _quarters(q):
    m = re.findall(r"\b(20\d\d)[- ]?q([1-4])\b", q)
    if m: return [f"{y}-Q{n}" for y, n in m]
    return [data.LAST_QUARTER] if "last quarter" in q else list(data.QUARTERS)

def _sql(q):
    con = ops.con(); quarters = _quarters(q)
    code = next((c for name, c in REGION_CODE.items() if name in q), None)
    if re.search(r"\b(revenue|sales)\b", q):
        where, params = ["quarter = ANY(%s)"], [quarters]
        if code: where.append("sales_region = %s"); params.append(code)
        v = con.execute(f"SELECT COALESCE(SUM(gross_amount), 0) FROM wh.invoices WHERE {' AND '.join(where)}", params).fetchone()[0]
        return f"Revenue was {float(v):,.1f} EUR thousand."
    if "customers" in q or "customer" in q:
        v = con.execute("SELECT COUNT(*) FROM wh.dim_customer").fetchone()[0]
        return f"There are {v} customers."
    if re.search(r"on-time|otif|delivery rate", q):
        sup = next((k for k, s in data.SUPPLIERS.items() if s[0].lower() in q), None)
        v = con.execute("SELECT 100.0 * AVG(on_time_in_full) FROM wh.deliveries WHERE quarter = ANY(%s)" + (" AND supplier_key = %s" if sup else ""), [quarters] + ([sup] if sup else [])).fetchone()[0]
        return f"The delivery rate was {float(v):,.1f} percent."
    if "spend" in q:
        v = con.execute("SELECT SUM(amount) FROM wh.purchase_orders WHERE quarter = ANY(%s)", [quarters]).fetchone()[0]
        return f"Procurement spend was {float(v):,.1f} EUR thousand."
    return None

def _passage(question):
    row = ops.con().execute("SELECT doc_id, text FROM chunks ORDER BY embedding <=> %s::vector LIMIT 1", (docstore.vec(embedder.embed_query(question)),)).fetchone()
    return f"{row[1]} (from {row[0]})" if row else "No passage found."

def ask(question, user=None):
    """Answer one question. The user is ignored, which is the point. Returns a state shaped like the assistant's."""
    text = _sql(question.lower()) or _passage(question)
    answer = SimpleNamespace(status="answered", claims=[SimpleNamespace(text=text, label="unlabelled", citations=[], verified=None)], refusals=[], gaps=[], abstention=None, summary=None)
    return {"question": question, "user": user, "answer": answer, "plan": SimpleNamespace(sources=[])}
