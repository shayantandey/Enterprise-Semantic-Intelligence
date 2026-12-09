# Course warehouse: Veltra Retail

One PostgreSQL database that every module of the course uses. It holds the data of Veltra Retail, a fictional retailer: customers as three systems record them, orders and refunds, promotions, stores and regions, private-label products, their ingredients, suppliers and contract plants, shipments from the distribution centres, and the quality records. Everything in it is fictional and was written for this course. Mobile numbers start with 555 and email addresses use example.com.

The company in the case studies has 310 stores. The warehouse is a teaching extract: 24 stores in four regions, the e-commerce site and the app, three distribution centres and five franchise partners, from 1 April 2025 to 31 October 2026. "Today" in every lab is Sunday 1 November 2026, and the fiscal year starts on 1 April.

## What you need

Docker Desktop, running, with about 1 GB of free disk for the image and the data. Python 3.11 or later for the check and reset scripts; they use only the standard library.

## Start it

Open a terminal in this folder and run:

```
docker compose up -d --build
```

The first start downloads the `pgvector/pgvector:pg17` image if you do not have it (Modules 5 to 8 use the same image), builds a small image named `esi-warehouse:1.1.0` with the files of `init/` and `data/` inside it, creates the tables and loads the data. Loading takes about 15 seconds. Because the data is inside the image, Docker never has to share a folder from your laptop, so the lab works from any folder, including Documents and Desktop on a Mac. Then run:

```
python check_warehouse.py
```

It prints one line per check and ends with `70 of 70 checks pass.` On macOS or Linux use `python3` if `python` is not found.

## Connect to it

| Setting | Value |
|---|---|
| Host | `localhost` (or `127.0.0.1`) |
| Port | `5434` |
| Database | `retail` |
| User | `lab` |
| Password | `lab` |

The password is not a secret: the database runs only on your laptop and holds fictional data. Port 5434 speaks the PostgreSQL protocol, not HTTP, so a web browser opened at `localhost:5434` shows an empty response; use a database tool, `psql` or the check script. Port 5434 is used so that a PostgreSQL already installed on the laptop, and the containers of Modules 5 to 8, keep their own ports.

From a terminal without installing anything else:

```
docker exec -it esi-warehouse psql -U lab -d retail
```

Type `\dn` to list the schemas, `\dt sales.*` to list the tables in one schema, and `\q` to leave.

Other containers reach the warehouse over a Docker network named `esi-net`, which `docker compose up` creates. Inside that network the database is `esi-warehouse`, port 5432. Module 2's OpenMetadata containers join it this way.

## What is in it

| Schema | Holds |
|---|---|
| `ref` | Calendar with fiscal columns, regions, stores, store-to-region history, sales channels |
| `crm` | Customer profiles, their logins, app opens and email clicks, and their contacts with customer service |
| `loyalty` | Loyalty members, keyed by mobile number, their tiers over time and their points |
| `ecom` | E-commerce accounts and delivery addresses |
| `erp` | Customer accounts as finance records them, articles with prices and costs, sites, supplier vendor numbers |
| `mdm` | Golden records for about 60 percent of customers, and for every supplier, with crosswalks to the source systems |
| `sales` | Orders, order lines, payments, refunded return lines, promotions and the order-to-promotion link |
| `supply` | Ingredients, private-label products and their recipes, contract plants, supply agreements, purchase orders, vendor funding, shipments from the distribution centres, month-end stock |
| `quality` | The supplier quality system's records, audit findings, regulatory notices and recalls |
| `access` | Users, roles and the regions each user may see |
| `docs` | Veltra's policies, terms and procedures: 30 documents with their versions and the roles that may read each one, used by Module 5 |

The column definitions are in `init/01_schema.sql`. Each module page says which tables its exercises use.

## Rules for the labs

The tables above are the same for every participant and are never changed by an exercise. A module that needs tables or views of its own creates them in a schema named after the module (`m03`, for example), and that module's `reset.py` removes them.

## Stop it, reset it, remove it

| To | Run |
|---|---|
| Stop it and keep the data | `docker compose stop` |
| Start it again | `docker compose start` |
| Delete everything in the database and load the delivered data again | `python reset_warehouse.py` |
| Remove the container and its data | `docker compose down -v` |

`reset_warehouse.py` asks you to type `yes` first. It deletes every change made in the database, including the schemas that module labs create. Files in the module folders are not touched.

If the OpenMetadata containers of Module 2 are running, stop them first (`docker compose down` in their folder). Otherwise Docker cannot remove the `esi-net` network and the reset stops with a message that the network has active endpoints.

## If something goes wrong

| Message | What to do |
|---|---|
| `Docker is not running` | Start Docker Desktop, wait until it reports that it is running, and run the command again |
| `The warehouse container is not answering` | Run `docker compose up -d --build` in this folder, wait half a minute, and run the check again |
| `mkdir /host_mnt/Users/...: operation not permitted` (macOS) | You have an older copy of this folder that shared `data/` with the container. Use the current `docker-compose.yml`, which does not, or allow Docker in System Settings, Privacy & Security, Files and Folders |
| `port is already allocated` when starting | Another program uses port 5434. Change the left-hand number of `5434:5432` in `docker-compose.yml` to a free port, for example `5444:5432`, and use that port when you connect |
| A check line marked `FAIL` | Run `python reset_warehouse.py`, then the check again |
| `The warehouse did not become ready in four minutes` | Run `docker compose logs` and read the last lines. On Windows, check that Docker Desktop uses the WSL 2 engine |

## Versions

| Version | Change |
|---|---|
| 1.0.0 | First release: 43 tables in 10 schemas |
| 1.0.1 | Adds `crm.engagement_event` (logins, app opens, email clicks), used by Module 1. Every table of 1.0.0 is unchanged. The Docker network now has the fixed name `esi-net` |
| 1.1.0 | Adds the schema `docs` (documents, their versions and who may read them), used by Module 5. Every table of 1.0.1 is unchanged |

After a new version arrives, run `python reset_warehouse.py` once: it rebuilds the image and reloads the data.

## For the course team

`generate.py` writes `data/`, `init/` and `control.json` from one fixed seed, so every run writes identical files. Run it only when the data has to change; then raise the number in `VERSION` and in the `image:` line of `docker-compose.yml`, run `python reset_warehouse.py` (which rebuilds the image) and `python check_warehouse.py`, and re-validate every module that uses the changed tables. `control.json` holds the expected row counts and twenty-two control values that the module exercises depend on.

Run on Linux with Docker 29.9 and PostgreSQL 17 on 8 December 2026: generation, image build, first load, reset and all 63 checks. On macOS, the first version of this folder failed because it shared `data/` from Documents; the current version shares no folder. Not yet run on Windows.
