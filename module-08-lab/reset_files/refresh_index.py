"""Rebuild the document index from the files in docs/, provided.   python refresh_index.py

The corpus is the ten files in docs/ and two documents from the warehouse, so the whole index is rebuilt. Module 5 showed the incremental refresh a real corpus needs."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import docstore, ops

if __name__ == "__main__":
    n = docstore.build_index(ops.con()); ops.loaded("document index", "built from docs/")
    print(f"Indexed {n} chunks from docs/. Out of step with docs/: {', '.join(docstore.out_of_sync(ops.con())) or 'nothing'}")
