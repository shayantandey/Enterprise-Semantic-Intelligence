"""Run SQL against the course warehouse. The same file is in every module lab that uses the warehouse.

The warehouse is the PostgreSQL container started from the repository's warehouse folder. This module sends each
query through psql inside that container, so it needs Docker and the Python standard library and nothing else.
connect() returns a small connection object with execute(), fetchone() and fetchall(), like Python's sqlite3,
so that lab code can pass parameters as ? (a list) or :name (a dict).
"""
import re
import subprocess

CONTAINER = "esi-warehouse"
NEEDS_VERSION = (1, 0, 1)
TODAY = "2026-11-01"          # "today" in every lab; the data runs to 31 October 2026
SEP = "\x1f"


class WarehouseError(Exception):
    pass


def _psql(sql, search_path=None, script=False):
    env = ["-e", "PGOPTIONS=-c search_path=" + search_path.replace(" ", "")] if search_path else []    # PGOPTIONS splits on spaces
    args = ["docker", "exec", "-i", *env, CONTAINER, "psql", "-U", "lab", "-d", "retail", "-tAXq", "-v", "ON_ERROR_STOP=1", "-F", SEP]
    try:
        if script:
            r = subprocess.run(args, input=sql, capture_output=True, text=True, encoding="utf-8")
        else:
            r = subprocess.run(args + ["-c", sql], capture_output=True, text=True, encoding="utf-8")
    except OSError:
        raise WarehouseError("Docker is not installed or not on the PATH. Install Docker Desktop and start it.")
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        if "No such container" in msg or "is not running" in msg or "Cannot connect" in msg or "daemon" in msg:
            raise WarehouseError("The course warehouse is not running. Start Docker Desktop, then in the repository's "
                                 "warehouse folder run:  docker compose up -d --build")
        raise WarehouseError(msg.replace("ERROR:  ", "SQL error: "))
    return r.stdout


def _value(text):
    if text == "":
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def query(sql, search_path=None):
    """Return the rows of a query as a list of tuples."""
    out = _psql(sql, search_path)
    return [tuple(_value(v) for v in line.split(SEP)) for line in out.splitlines() if line != ""]


def scalar(sql, search_path=None):
    """Return the single value of a query that returns one row with one column."""
    rows = query(sql, search_path)
    return rows[0][0] if rows else None


def run_script(sql):
    """Run several SQL statements, for example to create a module's schema."""
    _psql(sql, script=True)


def _literal(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def bind(sql, params=()):
    """Put parameter values into the SQL text: ? takes the next value of a list, :name the value of a dict."""
    out, i, n, k = [], 0, len(sql), 0
    while i < n:
        c = sql[i]
        if c == "'":                                   # copy a string literal unchanged
            j = i + 1
            while j < n and not (sql[j] == "'" and (j + 1 == n or sql[j + 1] != "'")):
                j += 2 if sql[j] == "'" else 1
            out.append(sql[i:j + 1])
            i = j + 1
        elif c == "?" and not isinstance(params, dict):
            out.append(_literal(params[k]))
            k += 1
            i += 1
        elif c == ":" and isinstance(params, dict) and i + 1 < n and (sql[i + 1].isalpha() or sql[i + 1] == "_") and sql[i - 1:i] != ":":
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            out.append(_literal(params[sql[i + 1:j]]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


class _Cursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class Connection:
    """Enough of the sqlite3 connection interface for the labs: execute(), fetchone(), fetchall(), close()."""

    def __init__(self, search_path=None):
        self.search_path = search_path

    def execute(self, sql, params=()):
        return _Cursor(query(bind(sql, params), self.search_path))

    def close(self):
        pass


def connect(search_path=None):
    return Connection(search_path)


def check_version():
    """Stop with a clear message unless the warehouse holds data version 1.0.1 or later."""
    version = scalar("SELECT obj_description('ref'::regnamespace)") or "0"
    if tuple(int(x) for x in version.split(".")) < NEEDS_VERSION:
        raise WarehouseError(f"The warehouse holds data version {version}; this module needs "
                             f"{'.'.join(map(str, NEEDS_VERSION))} or later. Copy the current warehouse folder from the "
                             "repository, then in it run:  python reset_warehouse.py")
    return version
