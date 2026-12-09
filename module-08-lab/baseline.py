"""The naive baseline, provided: what the capstone is compared with.

It stands in for the baseline of Module 1, a language model given the raw tables and a pile of documents. No model is
called here, so that every pair measures the same thing without a key. It keeps that baseline's design faults:

  figures      keyword-to-SQL on the raw warehouse tables: 'revenue' is the sum of the gross amount of every order, cancelled
               ones included, with no discount or refund taken off; a region is the store's region today, not on the day of
               the sale; 'customers' is every ERP billing account. No semantic layer, no governed definition.
  everything   else: the single nearest passage in the document index, from any document, whoever asks.
  never        asks who the user is, asks a question back, checks a premise, or declines to answer.

Because these faults are built in, the size of the improvement over it is partly a property of this stand-in. The page
says how to read the comparison. To compare with a real model on raw tables, use the Module 1 harness with a key."""
import re
from types import SimpleNamespace
import data, docstore, embedder, ops

REGION_ID = {"north": "N", "south": "S", "east": "E", "west": "W"}

def _quarters(q):
    m = re.findall(r"\bfy(\d\d)-(\d\d) q([1-4])\b", q)
    if m: return [f"FY{a}-{b} Q{n}" for a, b, n in m]
    return [data.LAST_QUARTER] if "last quarter" in q else list(data.QUARTERS)

def _sql(q):
    con = ops.con(); quarters = _quarters(q)
    region = next((r for name, r in REGION_ID.items() if re.search(r"\b" + name + r"\b", q)), None)
    if re.search(r"\b(revenue|sales)\b", q):
        sql = """SELECT COALESCE(SUM(o.gross_amount), 0) FROM sales.order_header o JOIN ref.store s USING (store_id)
                 JOIN ref.dim_date d ON d.date_day = o.order_date WHERE d.fiscal_year || ' ' || d.fiscal_quarter = ANY(%s)"""
        params = [quarters]
        if region: sql += " AND s.region_id = %s"; params.append(region)
        return f"Revenue was INR {float(con.execute(sql, params).fetchone()[0]):,.0f}."
    if "customer" in q:
        return f"There are {con.execute('SELECT COUNT(*) FROM erp.customer_account').fetchone()[0]:,} customers."
    if "spend" in q:
        v = con.execute("""SELECT COALESCE(SUM(p.amount), 0) FROM supply.purchase_order p JOIN ref.dim_date d ON d.date_day = p.order_date
                           WHERE d.fiscal_year || ' ' || d.fiscal_quarter = ANY(%s)""", [quarters]).fetchone()[0]
        return f"Procurement spend was INR {float(v):,.0f}."
    return None

def _passage(question):
    row = ops.con().execute("SELECT doc_id, text FROM m08.chunks ORDER BY embedding <=> %s::vector LIMIT 1", (docstore.vec(embedder.embed_query(question)),)).fetchone()
    return f"{row[1]} (from {row[0]})" if row else "No passage found."

def ask(question, user=None):
    """Answer one question. The user is ignored, which is the point. Returns a state shaped like the assistant's."""
    text = _sql(question.lower()) or _passage(question)
    answer = SimpleNamespace(status="answered", claims=[SimpleNamespace(text=text, label="unlabelled", citations=[], verified=None)], refusals=[], gaps=[], abstention=None, summary=None)
    return {"question": question, "user": user, "answer": answer, "plan": SimpleNamespace(sources=[])}
