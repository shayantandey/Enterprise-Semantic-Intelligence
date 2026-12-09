"""The document store and its retrieval, provided. It is Module 5 in small: policy documents are parsed into chunks, each
chunk inherits its document's audience, and a question is answered by hybrid search (pgvector and full-text search fused by
reciprocal rank fusion) in one PostgreSQL statement. The asker's document roles are a filter inside the query.

Module 7 adds the enforcement point: search() takes the asking user and asks the policy decision point first, and the
list of documents and their file hashes in doc_index shows whether the index is in step with docs/.

The index is the table chunks in the schema m08 of the course warehouse. It holds the policy files in docs/ and two documents
that the warehouse already keeps in its schema docs, in the versions in force on the lab's today: the supplier quality manual
and the audit report on Deccan Spice Mills. Those two keep the audience the warehouse gives them (quality and legal)."""
import re
from pathlib import Path
import embedder, enforce, pdp, wh

HERE = Path(__file__).resolve().parent
WAREHOUSE_DOCS = ["SUPPLIER-QM", "SUPPLIER-AUDIT"]
TODAY = "2026-11-01"

def connect(wait=30):
    return wh.connect(wait)

def vec(v):
    return "[" + ",".join(f"{x:.7f}" for x in v) + "]"

def chunks_of(meta, body):
    """One document -> chunks. One chunk per paragraph; the search text carries the document title and section heading."""
    if not meta["audience"]:
        raise ValueError(f"{meta['doc_id']}: no audience, refusing to index it")
    chunks = []
    for sec in re.split(r"\n(?=## )", body):
        h = re.match(r"## (.+)\n<!-- section: (\S+) -->\n", sec)
        if not h: continue
        for n, para in enumerate(p.strip() for p in sec[h.end():].split("\n\n") if p.strip()):
            chunks.append(dict(chunk_key=f"{meta['doc_id']}:{h.group(2)}:{n}", section=h.group(2), heading=h.group(1), text=para,
                               search_text=f"{meta['title']}. {h.group(1)}. {para}"))
    return chunks

def parse(path):
    """One policy file -> (meta, chunks)."""
    text = Path(path).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    meta = dict(line.split(": ", 1) for line in m.group(1).splitlines())
    meta["version"] = int(meta["version"]); meta["audience"] = [a.strip() for a in meta["audience"].split(",") if a.strip()]
    return meta, chunks_of(meta, text[m.end():])

def from_warehouse(con):
    """The warehouse documents in WAREHOUSE_DOCS, in the version in force on the lab's today -> [(meta, chunks)]."""
    out = []
    for doc_id, title, version, start, body, roles in con.execute("""
            SELECT d.doc_id, d.title, v.version, v.effective_from, v.body, array_agg(a.role ORDER BY a.role)
            FROM docs.document d JOIN docs.document_version v USING (doc_id) JOIN docs.document_access a USING (doc_id)
            WHERE d.doc_id = ANY(%s) AND v.effective_from <= %s AND (v.effective_to IS NULL OR v.effective_to > %s)
              AND (d.withdrawn_on IS NULL OR d.withdrawn_on > %s)
            GROUP BY 1, 2, 3, 4, 5 ORDER BY 1""", (WAREHOUSE_DOCS, TODAY, TODAY, TODAY)).fetchall():
        meta = {"doc_id": doc_id, "title": title, "version": version, "effective_date": start.isoformat(), "audience": list(roles)}
        out.append((meta, chunks_of(meta, body)))
    return out

def file_hash(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]

def out_of_sync(con):
    """Documents whose file in docs/ differs from what the index holds: changed, new or removed. An empty list means in step.
    The two warehouse documents are not files in docs/ and are not compared."""
    indexed = {r[0]: r[1] for r in con.execute("SELECT doc_id, file_hash FROM m08.doc_index")}
    files = {parse(p)[0]["doc_id"]: file_hash(p) for p in sorted((HERE / "docs").glob("*.md"))}
    return sorted([f"{d} changed" for d in files if d in indexed and files[d] != indexed[d]] + [f"{d} not indexed" for d in files if d not in indexed]
                  + [f"{d} removed from docs" for d in indexed if d not in files])

def build_index(con):
    """Drop and rebuild the chunks table from the files in docs/ and the warehouse documents. Returns the number of chunks."""
    con.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
    con.execute("DROP TABLE IF EXISTS m08.chunks")
    con.execute("DROP TABLE IF EXISTS m08.doc_index")
    con.execute("CREATE TABLE m08.doc_index (doc_id text PRIMARY KEY, version int NOT NULL, file_hash text NOT NULL, indexed_at timestamptz NOT NULL DEFAULT now())")
    con.execute(f"""CREATE TABLE m08.chunks (
        chunk_key text PRIMARY KEY, doc_id text NOT NULL, title text NOT NULL, version int NOT NULL, effective_date date NOT NULL,
        section text NOT NULL, heading text NOT NULL, text text NOT NULL, search_text text NOT NULL,
        allowed_roles text[] NOT NULL, embedding vector({embedder.DIM}) NOT NULL,
        tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', search_text)) STORED)""")
    con.execute("CREATE INDEX ON chunks USING gin (tsv)"); con.execute("CREATE INDEX ON chunks USING gin (allowed_roles)")
    rows = []
    docs = []
    for path in sorted((HERE / "docs").glob("*.md")):
        meta, chunks = parse(path); docs.append((meta, chunks))
        con.execute("INSERT INTO m08.doc_index (doc_id, version, file_hash) VALUES (%s,%s,%s)", (meta["doc_id"], meta["version"], file_hash(path)))
    docs += from_warehouse(con)
    for meta, chunks in docs:
        rows += [(c, meta) for c in chunks]
    vectors = embedder.embed_documents([c["search_text"] for c, _ in rows])
    for (c, meta), v in zip(rows, vectors):
        con.execute("INSERT INTO chunks (chunk_key, doc_id, title, version, effective_date, section, heading, text, search_text, allowed_roles, embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)",
                    (c["chunk_key"], meta["doc_id"], meta["title"], meta["version"], meta["effective_date"], c["section"], c["heading"], c["text"], c["search_text"], meta["audience"], vec(v)))
    return len(rows)

HYBRID_SQL = """
WITH q AS (SELECT to_tsquery('english', replace(plainto_tsquery('english', %(qtext)s)::text, ' & ', ' | ')) AS t,
                  tsvector_to_array(to_tsvector('english', %(qtext)s)) AS words),
v AS (SELECT chunk_key, row_number() OVER (ORDER BY embedding <=> %(qvec)s::vector) AS rank
      FROM chunks WHERE allowed_roles && %(roles)s::text[] ORDER BY embedding <=> %(qvec)s::vector LIMIT 20),
f AS (SELECT chunk_key, row_number() OVER (ORDER BY ts_rank_cd(tsv, q.t) DESC, chunk_key) AS rank
      FROM chunks, q WHERE tsv @@ q.t AND allowed_roles && %(roles)s::text[] ORDER BY ts_rank_cd(tsv, q.t) DESC, chunk_key LIMIT 20),
fused AS (SELECT chunk_key, sum(1.0 / (60 + rank)) AS score FROM (SELECT * FROM v UNION ALL SELECT * FROM f) u GROUP BY chunk_key)
SELECT c.chunk_key, c.doc_id, c.title, c.version, c.effective_date, c.section, c.heading, c.text, c.allowed_roles, fused.score,
       c.embedding <=> %(qvec)s::vector AS distance,
       (SELECT count(*) FROM unnest(q.words) w WHERE w = ANY(tsvector_to_array(c.tsv)))::float / greatest(cardinality(q.words), 1) AS coverage
FROM fused JOIN chunks c USING (chunk_key), q
ORDER BY fused.score DESC, c.chunk_key
LIMIT %(k)s"""

def search(con, question, user, audience="all_staff", k=4, point="retrieval"):
    """The k best chunks this user may read. Raises enforce.Denied when the user may not read the audience asked for.

    guard() asks the policy decision point about the audience. The search itself is then limited, inside the SQL of both
    branches, to the audiences the decision point lists for the user, so a chunk the user may not read is never a candidate.
    Each row carries the fused score, the cosine distance to the question and 'coverage': the share of the question's
    word stems that occur in the chunk."""
    decision = enforce.guard(user, "documents", audience, point, {"query": question[:200]})
    roles = pdp.entitled(user, "documents") if audience == "all_staff" else [audience]
    cur = con.execute(HYBRID_SQL, dict(qtext=question, qvec=vec(embedder.embed_query(question)), roles=list(roles), k=k))
    names = [d.name for d in cur.description]
    hits = [dict(zip(names, r)) for r in cur.fetchall()]
    if isinstance(decision, dict) and decision.get("audit_id"):          # the audit row names the chunks that were returned
        import ops
        ops.add_detail(decision["audit_id"], {"chunks": [h["chunk_key"] for h in hits]})
    return hits

def fetch(con, chunk_key, user):
    """The current text of one chunk, if this user may read it. Used to verify a citation after the answer is written."""
    row = con.execute("SELECT text, version FROM chunks WHERE chunk_key = %s AND allowed_roles && %s::text[]", (chunk_key, pdp.entitled(user, "documents"))).fetchone()
    return None if row is None else {"text": row[0], "version": row[1]}
