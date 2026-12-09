# Module 4 lab: build a knowledge graph in WebProtege and GraphDB

You build every part of a knowledge graph: competency questions, a vocabulary, an ontology, shapes, a
repository with inference and validation, the data, queries, a virtual graph and a refresh.
The company is Veltra Retail, the course's fictional retailer, and the data comes from the course warehouse.
Step-by-step instructions are in section 4.11 of the Module 4 page.

## What you need

- Docker Desktop, running, with the course warehouse started from the repository's `warehouse` folder
  (`docker compose up -d --build`, then `python check_warehouse.py`). GraphDB is this lab's only container, and
  `docker-compose.yml` in this folder starts it on the warehouse's Docker network `esi-net`.
- A web browser, for the GraphDB Workbench at http://localhost:7200 and for WebProtege at https://webprotege.stanford.edu (a free account, and internet access).
- Python 3.11 or later and VS Code. Every script uses only the Python standard library.

GraphDB runs here as version 10.8.14, whose Free edition starts without a licence file. Its image is built from
`Dockerfile`, which adds the PostgreSQL JDBC driver (`graphdb/jdbc`, BSD 2-clause licence) for the virtual graph.
No folder on your laptop is shared with the container.

## Start

1. In VS Code choose File, Open Folder and open this folder. Open a terminal with Terminal, New Terminal.
2. `python setup_lab.py` creates the schema `m04` in the course warehouse, writes the warehouse extract and checks Docker.
   On macOS or Linux use `python3` if `python` is not found.
3. `docker compose up -d --build` starts GraphDB. The first start downloads the image (about 550 MB) and builds the lab's image.
4. Open http://localhost:7200.

## Exercises

| No. | What you build | Where | Check |
|---|---|---|---|
| 1 | Eight competency questions | `01_competency_questions.md` | by reading |
| 2 | A SKOS vocabulary | `02_vocabulary/vocabulary.ttl` | `python check.py 2` |
| 3 | The ontology | WebProtege, then `03_ontology/ontology.ttl` | `python check.py 3` |
| 4 | Version control of the files, and an optional CI check | Git or `python diff_versions.py`; `ci/README.md` | by reading the diff |
| 5 | SHACL shapes | `05_shapes/shapes.ttl` | `python check.py 5` |
| 6 | A repository with OWL 2 RL and SHACL | GraphDB Workbench | `python check.py 6` |
| 7 | The data, and a rejected load | `lab07_load.py` | `python check.py 7` |
| 8 | Validity periods and an as-of query | Workbench, `queries/cq4.rq` | `python lab09_competency.py` |
| 9 | Eight questions in SPARQL | Workbench, `queries/cq6.rq` | `python lab09_competency.py` |
| 10 | A virtual graph | `virtual/mapping.obda`, `python lab10_virtual.py` | the script's output |
| 11 | Comparison and ADR 3 | `comparison.md`, `adr/` | `python check_adr.py` |
| 12 | Refresh and quality metrics | `queries/metrics/currency.rq`, `python lab12_refresh.py` | the script's output |
| 13 | The graph called from code | `python lab13_ask_graph.py` | the script's output |

Worked answers are in the `solutions` folder. Most scripts accept `--answers`, which uses the worked files:
for example `python check.py 3 --answers` publishes the worked ontology if WebProtege is unreachable.
`gdb.py` and `warehouse.py` are helper files that you read and do not change.

## Stopping and starting again

- `docker compose stop` stops GraphDB and keeps your repositories. `docker compose start` brings it back.
- Run one copy of the lab at a time on a machine: the container name, the data volume and the port are fixed.
- `python reset.py` puts the lab back as you received it: it saves the files you changed to a `my_work` folder,
  restores every lab file, deletes the warehouse extract, drops the schema `m04` from the course warehouse and
  removes the GraphDB container with its repositories. The downloaded image is kept. Then start again from step 2 above.
  Your WebProtege project is on Stanford's server and is not touched. Delete it there, or create a new one.

## If something does not work

| What you see | What to do |
|---|---|
| `Cannot reach GraphDB at http://localhost:7200` | Start Docker, run `docker compose up -d`, wait 30 seconds |
| Port 7200 is already in use | Stop the other program, or change `"7200:7200"` to `"7201:7200"` in `docker-compose.yml` and set the environment variable `GRAPHDB_URL=http://localhost:7201` |
| A check says the file is not valid Turtle | Read the line GraphDB names. A statement ends with a full stop, and `;` continues the same subject |
| A file is missing in `graphdb/import` | Run the check for that exercise. It copies the file there when all checks pass. In the Workbench, import it with Import, Upload RDF files |
| The virtual repository cannot connect to the warehouse | Start the warehouse first, then GraphDB: `docker compose down` and `docker compose up -d` here. GraphDB reaches the warehouse as `esi-warehouse:5432` on the network `esi-net` |
| GraphDB reports critically low disk space | Free some disk space. The compose file already lowers GraphDB's limits to 1, 2 and 3 percent free |
