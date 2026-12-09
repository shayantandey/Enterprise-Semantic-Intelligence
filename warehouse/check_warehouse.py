"""Check that the course warehouse is running and holds exactly the data it should.

Run:  python check_warehouse.py
Needs Docker and the Python standard library only: queries go through psql inside the container.
Prints one line per check, then a summary. Exit code 0 when every check passes.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTAINER = "esi-warehouse"


def psql(sql):
    r = subprocess.run(["docker", "exec", CONTAINER, "psql", "-U", "lab", "-d", "retail", "-tAX", "-c", sql],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return r.stdout.strip()


def main():
    control = json.loads((HERE / "control.json").read_text(encoding="utf-8"))
    try:
        subprocess.run(["docker", "version"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Docker is not running. Start Docker Desktop, wait until it says it is running, and run this again.")
    try:
        psql("SELECT 1")
    except RuntimeError as e:
        sys.exit(f"The warehouse container is not answering ({e}).\n"
                 "In this folder run:  docker compose up -d --build   then wait about half a minute and run this again.")
    passed = failed = 0

    def report(ok, text, hint=""):
        nonlocal passed, failed
        passed, failed = passed + ok, failed + (not ok)
        print(("PASS  " if ok else "FAIL  ") + text + ("" if ok or not hint else f"\n      {hint}"))

    version = psql("SELECT obj_description('ref'::regnamespace)") or "unknown"
    report(version == control["version"], f"data version {version} (expected {control['version']})",
           "the container holds older data: run  python reset_warehouse.py")
    for table, expected in control["row_counts"].items():
        try:
            n = int(psql(f"SELECT count(*) FROM {table}"))
        except RuntimeError as e:
            report(False, f"{table}: cannot be read", str(e).splitlines()[0])
            continue
        report(n == expected, f"{table}: {n:,} rows" + ("" if n == expected else f" (expected {expected:,})"),
               "run  python reset_warehouse.py  to reload the data")
    for name, (expected, sql) in control["checks"].items():
        got = psql(sql)
        ok = (abs(float(got) - float(expected)) < 0.005) if got else False
        report(ok, f"control value {name}: {got}" + ("" if ok else f" (expected {expected})"), "run  python reset_warehouse.py  to reload the data")
    print(f"\n{passed} of {passed + failed} checks pass." + ("" if not failed else " See the lines marked FAIL."))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
