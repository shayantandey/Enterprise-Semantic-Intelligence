"""Run dbt on the lab's project, provided.   python run_dbt.py build     (build = run the models, then their tests)

It is the dbt command line with the project and profile folders filled in, so that the same line works on every system:
python run_dbt.py build   is   dbt build --project-dir dbt --profiles-dir dbt"""
import subprocess, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent

def run(args, quiet=False):
    """Returns (exit code, output). dbt's exit code is 0 only when every model built and every test passed."""
    p = subprocess.run([sys.executable, "-W", "ignore::RuntimeWarning", "-m", "dbt.cli.main", *args, "--project-dir", str(LAB / "dbt"), "--profiles-dir", str(LAB / "dbt"), "--no-use-colors", "--log-path", str(LAB / "dbt" / "logs")],
                       capture_output=True, text=True, cwd=LAB)
    out = p.stdout + p.stderr
    if not quiet: print(out)
    if p.returncode == 0 and args[:1] in (["build"], ["run"]):          # the monitor's freshness objective reads this record
        sys.path.insert(0, str(LAB)); import ops
        ops.loaded("dbt: customer_status", "built by dbt")
    return p.returncode, out

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:] or ["build"])[0])
