# Module 2 lab: glossary, metadata, lineage and master data

You need Python 3.11 or later and VS Code for exercises 1 to 5, and Docker Desktop with the course warehouse for
exercises 4 and 6. Every script uses only the Python standard library. Exercises 1, 2, 3 and 5 work on small CSV and
JSON files in this folder. Exercise 4 reads two counts from the course warehouse. Exercise 6 runs OpenMetadata, the
open-source data catalog, in Docker and catalogs the warehouse; it needs a laptop with at least 6 GB of memory for
Docker (see `openmetadata/README.md`). No pip package or API key is needed.

The company is Veltra Retail, the course's fictional retailer. The records in the CSV files, the catalog file and the
drafted descriptions are fictional teaching samples written for this lab, and are not rows of the warehouse. Phone
numbers and email addresses are made up. No language model is called.

## Start

1. In VS Code choose File, Open Folder and open this folder.
2. Open a terminal with Terminal, New Terminal.
3. Check Python: `python --version` (on macOS or Linux use `python3` if `python` is not found; on Windows `py` also works).
4. Start Docker Desktop and the course warehouse: in the repository's `warehouse` folder run `docker compose up -d --build`,
   then `python check_warehouse.py`. If you started a version older than 1.0.1, run `python reset_warehouse.py` there once instead.
5. Create this module's views in the warehouse: `python setup_warehouse.py`
6. Before exercise 6, start OpenMetadata: see `openmetadata/README.md`. The first start downloads about 3 GB, so do it
   before the session if you can.

## Exercises

| Exercise | Run | You write | You produce |
|---|---|---|---|
| 1 | `python lab1_catalog_checks.py` | Three checks over `catalog.json` | The five planted inconsistencies, each with a reason |
| 2 | `python lab2_matching.py` (twice) | `match_weight()` | Decisions in `review_queue.csv`, then `golden_records.csv` and `crosswalk.csv` |
| 3 | `python lab3_link_terms.py` | Six links in `term_links.json` | Six term-to-column links and the dashboards each term reaches |
| 4 | `python lab4_skos.py` | `exact_closure()` and three mapping statements | A SKOS mapping for Payer, Member and Party, with a rationale |
| 5 | `python lab5_review_drafts.py` (twice) | One automatic check | Decisions in `decisions.csv`, then `published.json` |
| 6 | `python lab6_openmetadata.py` | Steps in the OpenMetadata screens | The warehouse in the catalog, its lineage, three glossary terms assigned, one column description |

Each script prints what is still to do. Worked answers are in the `solutions` folder.
Run a worked answer from this folder, for example `python solutions/lab1_catalog_checks.py`. It reads the same data files and overwrites the output files in this folder.
`python solutions/lab6_openmetadata_answers.py` does every step of exercise 6 through OpenMetadata's API.
The VS Code Python extension is optional. Everything here runs from the terminal.
CSV files open in VS Code as text. Edit the last columns, keep the commas, and save before you run the script again.
If the text you type contains a comma, put double quotes around it: `"first, second"`.

The `solutions` folder also holds three answer files. To see a worked second stage, copy an answer file over
your own file, for example copy `solutions/review_queue_answers.csv` to `review_queue.csv`, and run the script.
The matching files are `decisions_answers.csv` for `decisions.csv` and `term_links_answers.json` for `term_links.json`.

## Doing the lab again

Run `python reset.py`. It saves the files you changed to a new folder named `my_work_<date>_<time>`, deletes the files
the scripts generated, drops the schema `m02` from the warehouse, and puts every lab file back as it was when you received it.
It does not touch OpenMetadata: to empty the catalog, run `docker compose down --volumes` in the `openmetadata` folder. Then start again from the top of this page.
Add `--yes` to skip the question it asks. Do not edit the `reset_files` folder, which holds the original files.

## Where this was tested

The scripts, the outputs on the module page and the OpenMetadata folder were run on Linux with Docker 29 and Python
3.11 and 3.13 on 8 December 2026. They have not been run on macOS or Windows by the author of this material.
