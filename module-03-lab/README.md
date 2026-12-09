# Module 3 lab: the metrics semantic layer

You need Python 3.11 or later, VS Code and Docker Desktop. The exercises read the course warehouse: the PostgreSQL
container in the repository's `warehouse` folder, which every module uses. The scripts use only the Python standard
library and send their SQL through Docker, so no dbt, MetricFlow, Cube, BI tool, pip package or API key is needed.
All data is fictional. It belongs to Veltra Retail, the course's fictional retailer.

`setup_warehouse.py` creates a schema named `m03` in the warehouse. It holds this module's star schema as views over
the warehouse tables: `dim_date`, `dim_store`, `dim_store_history`, `dim_customer`, `dim_promotion`, `fct_orders`,
`fct_returns`, `bridge_order_promotion` and `fct_inventory_snapshot`, plus the governed views the layer reads.
The warehouse tables themselves are never changed.

The folder contains a small semantic layer, `semantic_layer.py`, that reads metric definitions from
`semantic_model.json` and compiles them to SQL. It stands in for MetricFlow or Cube so that you can
read every step. You do not change it.

## Start

1. Start Docker Desktop and wait until it reports that it is running.
2. If the warehouse is not running yet, open a terminal in the repository's `warehouse` folder and run
   `docker compose up -d --build`, then `python check_warehouse.py`. If you started a version older than 1.0.1,
   run `python reset_warehouse.py` there once instead. The warehouse README explains more.
3. In VS Code choose File, Open Folder and open this folder. Open a terminal with Terminal, New Terminal.
4. Check Python: `python --version` (on macOS or Linux use `python3` if `python` is not found; on Windows `py` also works).
5. Create this module's views: `python setup_warehouse.py`
6. See the layer answer a query: `python semantic_layer.py`

## Exercises

| Exercise | Run | You write | You produce |
|---|---|---|---|
| 1 | `python lab1_fanout.py` | One SQL query and one test | The inflated figure, the fixed figure, and tests that catch the join and a source fault |
| 2 | `python lab2_metrics.py` | Three metric definitions in `semantic_model.json`, one given in full | A ratio, a cumulative metric and a semi-additive balance that return the expected values |
| 3 | `python lab3_scd_bridge.py` | One SQL query | Sales by region as it was and as it is; sales by promotion without double counting |
| 4 | `python lab4_interop.py` | Fixes in `consumers/bi_report.py` and `consumers/notebook.py` | Five passing cases and `interop_notes.md` |
| 5 | `python lab5_versioning.py` | Version 2 of net revenue in `semantic_model.json` | The series three ways, and `restatement_note.md` after the session |
| 6 | `python check_adr.py` | `adr/0002-metric-layer-or-direct-sql.md` | ADR 2 |

`python case_reconciliation.py` reproduces the case study in section 3.8 of the page. There is nothing to write in it.

Each script prints what is still to do. Worked answers are in the `solutions` folder.
To run an exercise against the worked semantic model and the fixed consumers, add `--answers`,
for example `python lab2_metrics.py --answers` or `python lab4_interop.py --answers`.
Run a worked script from this folder, for example `python solutions/lab1_fanout.py`.

`semantic_model.json` is JSON: entries are separated by commas and the last entry in a list has none.
If the file does not parse, the script names the line. If a metric or measure name is mistyped, the layer names it. To start again, copy `baseline_model.json` over it.
To look inside the warehouse, run `docker exec -it esi-warehouse psql -U lab -d retail`, type `SET search_path = m03;`
and then SQL at the prompt (`\q` to leave).

## Doing the lab again

Run `python reset.py`. It saves the files you changed to a new folder named `my_work_<date>_<time>`, deletes the files
the scripts generated, drops the schema `m03` from the warehouse, and puts every lab file back as it was when you received it.
Run `python setup_warehouse.py` again before the first exercise. Then start again from the top of this page.
Add `--yes` to skip the question it asks. Do not edit the `reset_files` folder, which holds the original files.

## Where this was tested

The scripts and the outputs on the module page were run on Linux with Docker 29 and Python 3.11 and 3.13. They have not
been run on macOS or Windows by the author of this material. On Windows, in Git Bash, `docker exec -it` needs `winpty`
in front of it.
