# Module 1 lab: the enterprise meaning problem

You need Python 3.11 or later, VS Code and Docker Desktop. The exercises run SQL in the course warehouse: the PostgreSQL
container in the repository's `warehouse` folder, which every module uses. The scripts here use only the Python
standard library and send their SQL through Docker, so there is nothing to install with pip.

All data is fictional. It belongs to Veltra Retail, the course's fictional retailer. No language model is called.

## Start

1. Start Docker Desktop and wait until it reports that it is running.
2. If the warehouse is not running yet, open a terminal in the repository's `warehouse` folder and run
   `docker compose up -d --build`, then `python check_warehouse.py`. Its README explains more. If you started an
   earlier version of the warehouse, run `python reset_warehouse.py` there once instead, because
   `docker compose up -d --build` on its own keeps the old data.
3. In VS Code choose File, Open Folder and open this folder. Open a terminal with Terminal, New Terminal.
4. Check Python: `python --version` (on macOS or Linux use `python3` if `python` is not found; on Windows `py` also works).
5. Check the warehouse from here: `python setup_warehouse.py`. It prints the row counts of the tables this module uses.

## Where this was tested

The scripts and the outputs on the module page were run on Linux with Docker 29 and Python 3.11 and 3.13. They have not
been run on macOS or Windows by the author of this material. On Windows, Docker Desktop needs WSL 2 and usually
administrator rights to install, and in Git Bash `docker exec -it` needs `winpty` in front of it. Docker Desktop is free
for personal use, education and small organisations; larger organisations need a paid subscription, so check this
before the course.

## Labs

| Lab | File | You produce |
|---|---|---|
| 1 | `lab1_three_definitions.py` | Two SQL queries and four counts of "active customers" |
| 2 | `lab2_baseline.py`, then `check_classification.py` | A kind of inconsistency for each failed question in `failures.csv` |
| 3 | `lab3_wilson.py` | A working `wilson()` function and a one-sentence conclusion |
| 4 | `adr/0001-semantic-ownership.md`, then `check_adr.py` | ADR 1 for the retailer in `case_brief.md` |

Each script prints what is still to do. Worked answers are in the `solutions` folder.
Run a worked answer from this folder, for example `python solutions/lab3_wilson.py`. The worked answer for lab 1 reads the warehouse. None of the worked answers writes a file.
The VS Code Python extension is optional. Everything here runs from the terminal.
To look inside the warehouse, run `docker exec -it esi-warehouse psql -U lab -d retail` and type SQL at the prompt (`\q` to leave).
Today in every lab is 1 November 2026, and the data runs to 31 October 2026.

## Doing the lab again

Run `python reset.py`. It saves the files you changed to a new folder named `my_work_<date>_<time>`, deletes the files
the scripts generated, and puts every lab file back as it was when you received it. Then start again from the top of this page.
Add `--yes` to skip the question it asks. Do not edit the `reset_files` folder, which holds the original files.
The exercises only read the warehouse, so it does not need resetting.
