"""The connection to the course warehouse, provided. The lab reads the warehouse's tables and keeps its own tables (the
document index and the audit log) in the schema m06 of the same database.

The address is the warehouse's: port 5434 on this machine, database retail, user and password lab. Set LAB_DSN to use another."""
import os, sys, time
import psycopg

DSN = os.environ.get("LAB_DSN", "host=localhost port=5434 dbname=retail user=lab password=lab options=-csearch_path=m06,public")

def connect(wait=30):
    """An autocommit connection to the warehouse, with the schema m06 first on the search path."""
    last = None
    for _ in range(wait):
        try:
            con = psycopg.connect(DSN, autocommit=True)
            con.execute("CREATE SCHEMA IF NOT EXISTS m06")
            return con
        except psycopg.OperationalError as e:
            last = e; time.sleep(1)
    sys.exit("Cannot reach the course warehouse on port 5434.\nIn the repository's warehouse folder run:  docker compose up -d --build"
             f"   then   python check_warehouse.py\nLast error: {last}")

_con = None
def shared():
    """One connection for the whole process."""
    global _con
    if _con is None or _con.closed:
        _con = connect()
    return _con

def rows(sql, params=()):
    """Run a query and return a list of dicts."""
    cur = shared().execute(sql, params)
    names = [d.name for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]
