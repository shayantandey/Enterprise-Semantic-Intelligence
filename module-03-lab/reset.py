"""Reset this lab to the state it was in when you received it, so that you can do the exercises again.

Run:  python reset.py          asks you to confirm first
      python reset.py --yes    resets without asking

What it does:
1. Saves your current work: every file you changed or created is copied to a new folder named
   my_work_<date>_<time> inside this folder. Nothing you wrote is lost.
2. Deletes the files that the lab scripts generate (CSV, JSON and Turtle output). In the shared course warehouse
   it drops only this module's schema (m03 for Module 3, and so on) and, for Module 7, the database roles whose names
   start with m07_. The warehouse's own tables are not touched; its reset_warehouse.py reloads them.
   If the lab has a docker-compose.yml, it also removes the lab's containers and their data volumes: the GraphDB
   repositories of Modules 4, 6, 7 and 8, and in Modules 7 and 8 the policy loaded into Open Policy Agent.
   The downloaded images and any downloaded model files are kept.
3. Puts back the original version of every lab file from the reset_files folder.

It does not touch the solutions folder, earlier my_work folders, or any file that is not part of the lab,
such as a page you saved here. Needs only the Python standard library. Do not edit the reset_files folder.
"""
import filecmp
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINALS = HERE / "reset_files"
GENERATED = ["retail.db", "failures.csv", "review_queue.csv", "golden_records.csv",
             "crosswalk.csv", "decisions.csv", "published.json"]
GENERATED_PATTERNS = ["failures_old_*.csv",                                                                           # Module 1 lab
                      "warehouse/*.csv", "graphdb/import/*.ttl", "03_ontology/ontology.ttl",      # Module 4 lab
                      "results/*.json", "corpus/*.md", "incoming/*.md", "incoming/withdrawn.txt", "capstone/adr-table.md",   # Module 5 and 6 labs
                      "entity_index.json",                                                     # Module 6 lab
                      "graph/export/*.ttl", "semantic_model.before-drill.json", "dbt/target/**/*", "dbt/logs/*", "dbt/.user.yml",   # Module 7 lab
                      "eval/test_set.jsonl", "results/before_pack/*", "results/*.md", "docs/STD-RETURNS.md", "docs/STD-REBATE.md", "docs/STD-LOYALTY.md",
                      "graph/queries/open_return_reviews.rq", "graph/queries/rebate_agreements.rq", "graph/queries/tier_changes.rq"]      # Module 8 lab


def module_schema():
    """The warehouse schema this module creates (module-03-lab creates m03), if it or a database role named after it exists. None otherwise."""
    m = re.fullmatch(r"module-(\d\d)-lab", HERE.name)
    if not m:
        return None
    name = f"m{m.group(1)}"
    try:
        r = subprocess.run(["docker", "exec", "esi-warehouse", "psql", "-U", "lab", "-d", "retail", "-tAXc",
                            f"SELECT 1 WHERE EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = '{name}') OR EXISTS (SELECT 1 FROM pg_roles WHERE rolname LIKE '{name}\\_%')"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return name if r.returncode == 0 and r.stdout.strip() == "1" else None


def drop_module_schema(name):
    """Drop the module's schema, then any database roles named after it (Module 7 creates m07_asha, m07_dom_finance and others)."""
    r = subprocess.run(["docker", "exec", "esi-warehouse", "psql", "-U", "lab", "-d", "retail", "-qc",
                        f"DROP SCHEMA IF EXISTS {name} CASCADE"], capture_output=True, text=True)
    print(f"  Dropped schema {name} from the course warehouse." if r.returncode == 0 else f"  Could not drop schema {name}: {r.stderr.strip()}")
    drop = (f"DO $$ DECLARE r text; BEGIN FOR r IN SELECT rolname FROM pg_roles WHERE rolname LIKE '{name}\\_%' LOOP "
            "EXECUTE format('DROP OWNED BY %I', r); EXECUTE format('DROP ROLE %I', r); END LOOP; END $$")
    r = subprocess.run(["docker", "exec", "esi-warehouse", "psql", "-U", "lab", "-d", "retail", "-qc", drop], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  Could not remove the database roles {name}_*: {r.stderr.strip()}")


def main():
    if not ORIGINALS.is_dir():
        raise SystemExit("The reset_files folder is missing, so the lab cannot be reset. Copy the lab folder again from the facilitator.")
    originals = sorted(p.relative_to(ORIGINALS) for p in ORIGINALS.rglob("*") if p.is_file())
    changed = [rel for rel in originals if not (HERE / rel).exists() or not filecmp.cmp(HERE / rel, ORIGINALS / rel, shallow=False)]
    edited = [rel for rel in changed if (HERE / rel).exists()]
    generated = [Path(name) for name in GENERATED if (HERE / name).exists()]
    generated += sorted(p.relative_to(HERE) for pattern in GENERATED_PATTERNS for p in HERE.glob(pattern)
                        if p.is_file() and not (ORIGINALS / p.relative_to(HERE)).exists())
    compose = HERE / "docker-compose.yml"
    caches = [p for p in HERE.rglob("__pycache__") if p.is_dir() and "reset_files" not in p.parts and not p.relative_to(HERE).parts[0].startswith("my_work_")]

    schema = module_schema()
    if not changed and not generated and not caches and not compose.exists() and not schema:
        print("Nothing to reset. Every lab file is already in its original state.")
        return
    print(f"Lab folder: {HERE.name}")
    print(f"  files you changed, to be saved and then restored:  {len(edited)}")
    for rel in edited:
        print(f"     {rel.as_posix()}")
    print(f"  generated files, to be saved and then deleted:     {len(generated)}")
    if (HERE / "eval" / "test_set.jsonl").exists():
        print("  eval/test_set.jsonl and results/heldout.json hold the sealed questions: they are deleted without a copy")
    for rel in generated:
        print(f"     {rel.as_posix()}")
    if compose.exists():
        print("  Docker: the lab's containers and their data volumes will be removed, with everything stored in them")
    if schema:
        setup = "setup_lab.py" if (HERE / "setup_lab.py").exists() else "setup_warehouse.py"
        print(f"  course warehouse: this module's schema {schema} will be dropped; {setup} creates it again")
    if len(changed) > len(edited):
        print(f"  missing files, to be put back:                     {len(changed) - len(edited)}")
    if "--yes" not in sys.argv:
        answer = input("Reset the lab? Your work is saved to a my_work folder first. Type yes to continue: ")
        if answer.strip().lower() not in ("yes", "y"):
            print("Nothing was changed.")
            return

    to_save = [rel for rel in edited + generated if rel.suffix != ".db" and rel.parts[0] != "warehouse" and rel.parts[:2] not in (("dbt", "target"), ("dbt", "logs"))
               and rel.as_posix() not in ("eval/test_set.jsonl", "results/heldout.json")]     # setup rebuilds the database and the warehouse extract; Module 8's unsealed questions are not kept
    backup = None
    if to_save:
        backup = HERE / f"my_work_{datetime.now():%Y%m%d_%H%M%S}"
        for rel in to_save:
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(HERE / rel, backup / rel)

    for rel in generated:
        try:
            (HERE / rel).unlink()
        except PermissionError:
            raise SystemExit(f"{rel} is open in another program. Close it (for example a spreadsheet or an editor) "
                             "and run reset.py again. Your work has already been saved"
                             + (f" to {backup.name}." if backup else "."))
    for cache in caches:
        shutil.rmtree(cache, ignore_errors=True)
    for rel in changed:
        (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ORIGINALS / rel, HERE / rel)

    if compose.exists():
        docker = shutil.which("docker")
        try:
            done = docker and subprocess.run([docker, "compose", "down", "-v"], cwd=HERE, capture_output=True, text=True, timeout=180)
            if done and done.returncode == 0:
                print("Docker: containers and data volumes removed.")
            else:
                print("Docker: could not remove the containers. Start Docker, then run in this folder:  docker compose down -v")
        except (subprocess.TimeoutExpired, OSError):
            print("Docker: could not remove the containers. Start Docker, then run in this folder:  docker compose down -v")

    if schema:
        drop_module_schema(schema)
    print(f"\nReset done: {len(changed)} file(s) restored, {len(generated)} generated file(s) deleted.")
    if backup:
        print(f"Your earlier work is in {backup.name}.")
    compose = (HERE / "docker-compose.yml").exists()
    if (HERE / "requirements.txt").exists() and compose:
        print("Start again with:  docker compose up -d   and then   python setup_lab.py")
    elif (HERE / "setup_lab.py").exists() and compose:
        build = " --build" if (HERE / "Dockerfile").exists() else ""
        print(f"Start again with:  python setup_lab.py   and then   docker compose up -d{build}")
    elif (HERE / "setup_lab.py").exists():
        print("Start again with:  python setup_lab.py")
    elif (HERE / "setup_warehouse.py").exists():
        print("Start again with:  python setup_warehouse.py")
    else:
        print("Start again with exercise 1 in README.md.")


if __name__ == "__main__":
    main()
