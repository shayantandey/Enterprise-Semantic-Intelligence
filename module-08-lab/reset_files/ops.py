"""Audit, traces and load records, provided. Everything the operations exercises read is in schema ops of the lab's database:

  ops.audit   one row for every authorization decision at every enforcement point, allow and deny, with what was asked
  ops.spans   one row for every node of the assistant in every request, with its duration (a trace kept in the database)
  ops.loads   when each asset was last loaded: warehouse, dbt model, each named graph, the document index

In production the trace would go to an observability service such as Langfuse. The audit table stays in a store the
security team controls."""
import hashlib, json, uuid
import docstore

DDL = """
CREATE SCHEMA IF NOT EXISTS ops;
CREATE TABLE IF NOT EXISTS ops.audit (id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), request_id text, user_id text NOT NULL, role text,
    point text NOT NULL, source text NOT NULL, resource text NOT NULL, decision text NOT NULL, reason text, detail jsonb NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS ops.spans (id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), request_id text NOT NULL, user_id text, node text NOT NULL, ms numeric(10,1) NOT NULL, note text);
CREATE TABLE IF NOT EXISTS ops.answers (id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), request_id text, user_id text NOT NULL, status text NOT NULL, claims jsonb NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS ops.loads (asset text PRIMARY KEY, loaded_at timestamptz NOT NULL DEFAULT now(), detail text);
"""
_con = None
REQUEST = {"id": None}          # the request the assistant is working on, so that tools can stamp their audit rows with it

def con():
    global _con
    if _con is None or _con.closed:
        _con = docstore.connect()
    return _con

def setup():
    con().execute(DDL)

def new_request():
    REQUEST["id"] = uuid.uuid4().hex[:12]; return REQUEST["id"]

def record(user, role, point, source, resource, decision, reason, detail=None):
    """Write one audit row. Returns its id."""
    return con().execute("INSERT INTO ops.audit (request_id, user_id, role, point, source, resource, decision, reason, detail) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                         (REQUEST["id"], user, role, point, source, resource, decision, reason, json.dumps(detail or {}))).fetchone()[0]

def answered(user, status, claims):
    """The audit record of an answer: for every claim shown, its provenance label and the identifiers of its evidence."""
    con().execute("INSERT INTO ops.answers (request_id, user_id, status, claims) VALUES (%s,%s,%s,%s)", (REQUEST["id"], user, status, json.dumps(claims, default=str)))

def add_detail(audit_id, more):
    con().execute("UPDATE ops.audit SET detail = detail || %s::jsonb WHERE id = %s", (json.dumps(more), audit_id))

def span(user, node, ms, note=None):
    con().execute("INSERT INTO ops.spans (request_id, user_id, node, ms, note) VALUES (%s,%s,%s,%s,%s)", (REQUEST["id"], user, node, round(ms, 1), note))

def loaded(asset, detail=None, age_hours=0):
    con().execute("""INSERT INTO ops.loads (asset, loaded_at, detail) VALUES (%s, now() - make_interval(hours => %s), %s)
                     ON CONFLICT (asset) DO UPDATE SET loaded_at = EXCLUDED.loaded_at, detail = EXCLUDED.detail""", (asset, age_hours, detail))

def result_hash(rows):
    """A short fingerprint of a result, so that two answers can be compared without storing the numbers in the audit table."""
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()[:16]
