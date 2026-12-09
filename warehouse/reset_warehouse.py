"""Delete the warehouse database and load it again from the CSV files in data/.

Run:  python reset_warehouse.py
Use it when a check fails or when you want the warehouse exactly as it was delivered. Every change made in the
database is lost, including the schemas that module labs create. Your files in the module folders are not touched.
Needs Docker and the Python standard library only.
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(*args):
    return subprocess.run(["docker", "compose", *args], cwd=HERE, capture_output=True, text=True)


def main():
    if input("This deletes the warehouse database and loads it again. Type yes to continue: ").strip().lower() != "yes":
        sys.exit("Nothing was changed.")
    try:
        r = run("down", "-v")
    except OSError:
        sys.exit("Docker is not installed or not on the PATH.")
    if r.returncode != 0:
        sys.exit("Docker did not respond. Start Docker Desktop and run this again.\n" + r.stderr.strip())
    print("Removed the container and its data volume.")
    r = run("up", "-d", "--build")
    if r.returncode != 0:
        sys.exit("Could not start the container:\n" + r.stderr.strip())
    print("Started a new container; loading the data", end="", flush=True)
    for _ in range(120):
        state = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "esi-warehouse"],
                               capture_output=True, text=True).stdout.strip()
        if state == "healthy":
            print("\nThe warehouse is ready. Run  python check_warehouse.py  to confirm.")
            return
        print(".", end="", flush=True)
        time.sleep(2)
    sys.exit("\nThe warehouse did not become ready in four minutes. Run  docker compose logs  and read the last lines.")


if __name__ == "__main__":
    main()
