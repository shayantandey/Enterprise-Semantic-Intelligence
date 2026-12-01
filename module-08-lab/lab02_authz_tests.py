"""Lab 2. Prove the matrix with the 40 authorization tests.

Run:  python lab02_authz_tests.py          all tests
      python lab02_authz_tests.py T24 T25  only the tests named
You write tests T39 and T40 in authz/tests.jsonl. The other 38 are provided and run against your policy and your guard."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

def main():
    import authz_runner, labkit
    only = [a for a in sys.argv[1:] if a.startswith("T")]
    results = authz_runner.run(only=only)
    labkit.table([[i, "pass" if ok else "FAIL", name if ok else f"{name}  ->  {detail}"] for i, name, ok, detail in results], ["test", "result", "what it proves"])
    passed = sum(1 for r in results if r[2])
    print(f"\n{passed} of {len(results)} authorization tests pass." + ("" if only else f" The course threshold is 40 of 40: any failure blocks a release."))
    if not only and len(results) < 40:
        print(f"The file holds {len(results)} tests. Write T39 and T40 in authz/tests.jsonl.")
    if not only:
        paths = [r for r in results if "Metric but not contract" in r[1] or "Context filter" in r[1]]
        print(f"\nThe metric-but-not-contract case, path by path: {sum(1 for r in paths if r[2])} of {len(paths)} pass")
        for i, name, ok, _ in paths: print(f"   {'pass' if ok else 'FAIL'}  {i}  {name}")
    print("\nThis is the Module 7 suite. In the capstone, lab 4 runs it again with your domain's tests.")
    return 0 if passed == len(results) and (only or len(results) >= 40) else 1

if __name__ == "__main__":
    sys.exit(main())
