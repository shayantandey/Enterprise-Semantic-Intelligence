# OpenMetadata 2.1.0 for exercise 6

This folder starts OpenMetadata, the open-source data catalog, on your laptop with Docker. Exercise 6 of Module 2
uses it to catalog the course warehouse. The steps of the exercise are in section 2.9 of the Module 2 page.

| File | What it is |
|---|---|
| `docker-compose.yml` | The PostgreSQL compose file of the OpenMetadata 2.1.0 release, unchanged (Apache License 2.0, Collate). Source: `https://github.com/open-metadata/OpenMetadata/releases/download/2.1.0-release/docker-compose-postgres.yml` |
| `docker-compose.override.yml` | The course's changes. Docker Compose applies it automatically. Its comments say what it changes and why |

OpenMetadata is licensed under the Apache License 2.0. The licence text is at https://www.apache.org/licenses/LICENSE-2.0
and in the OpenMetadata repository at https://github.com/open-metadata/OpenMetadata/blob/main/LICENSE.

## What you need

- Docker with at least 6 GB of memory and 4 CPUs. This is OpenMetadata's own minimum. On macOS, set them in Docker
  Desktop under Settings, Resources. On Windows with the WSL 2 backend, Docker Desktop has no memory setting there: the
  limit is set in the file `.wslconfig` in your user folder (`%UserProfile%\.wslconfig`), with the lines `[wsl2]` and
  `memory=8GB`, followed by `wsl --shutdown` and a restart of Docker Desktop.
- About 12 GB of free disk for the images, which are downloaded once.
- Docker Compose 2.24.4 or later: `docker compose version`.
- Docker Hub allows a limited number of image downloads per network address without a login. In a classroom that
  shares one internet address, pull the images before the session, or have each participant run `docker login`.
- The course warehouse, running. Start it first, in the repository's `warehouse` folder, because OpenMetadata joins
  the warehouse's Docker network `esi-net`.

## Start it

In a terminal in this folder:

    docker compose up -d

The first start downloads about 3 GB and takes 5 to 15 minutes, most of it the download. Later starts take 2 to 3
minutes. OpenMetadata is ready when this command lists `openmetadata_server` as `healthy`:

    docker compose ps

Then open http://localhost:8585 in a browser on the same laptop (the override makes OpenMetadata answer only there) and sign in as `admin@open-metadata.org` with the password `admin`.
These are the default credentials of a fresh installation on your own laptop. Do not reuse them on a shared server.

Inside OpenMetadata the warehouse is host `esi-warehouse`, port `5432`, database `retail`, user `lab`, password `lab`.
From your laptop it stays `localhost:5434`, as in the warehouse README.

## Stop it, remove it

| To | Run, in this folder |
|---|---|
| Stop it and keep everything you did in it | `docker compose stop` |
| Start it again | `docker compose start` |
| Remove the containers and keep the catalog data | `docker compose down` |
| Remove the containers and the catalog data | `docker compose down --volumes` |

Before you run `reset_warehouse.py` in the warehouse folder, run `docker compose down` here (without `--volumes`, so
the catalog data is kept). The reset creates the `esi-net` network again, and containers that were only stopped
still point at the old network and cannot start. After the reset, run `docker compose up -d` here again.

## If something goes wrong

| What you see | What to do |
|---|---|
| `network esi-net declared as external, but could not be found` | The warehouse is not running. Start it in the `warehouse` folder with `docker compose up -d --build`, then run `docker compose up -d` here again |
| An error that mentions `!reset` or `!override` | Docker Compose is older than 2.24.4. Update Docker Desktop |
| `failed to set up container networking: network ... not found` | The warehouse was reset while OpenMetadata was stopped. Run `docker compose up -d --force-recreate` |
| `toomanyrequests: You have reached your unauthenticated pull rate limit` | Docker Hub's download limit. Run `docker login` with a free Docker account, or wait and try again |
| `openmetadata_server` never becomes `healthy`, or exits | Docker has less than 6 GB of memory. Raise it in Docker Desktop, then run `docker compose down` and `docker compose up -d` |
| `execute_migrate_all` keeps running for more than 15 minutes | Run `docker compose logs elasticsearch`. If it mentions a watermark or low disk, free some disk space. The override already tells Elasticsearch to ignore the disk watermark, so this should be rare |
| `port is already allocated` for 8585 or 8586 | Another program uses that port. Stop it, or change the middle number of that port in `docker-compose.override.yml`, for example `127.0.0.1:8595:8585`, and set `OM_URL=http://localhost:8595/api/v1` in the terminal where you run the lab scripts |
| Test Connection reports 8 of 9 checks, with a warning on query history | Expected. The warehouse does not record query history (`pg_stat_statements`), so the Usage agent fails and can be ignored. Metadata and lineage still work |
| A page in OpenMetadata stays empty after an agent finished | Reload the browser page. Search results can lag a few seconds behind ingestion |

## What was tested

The course team ran this folder on Linux with Docker 29 and Docker Compose 2, on 8 December 2026: the start, the
connection to the warehouse, the metadata and lineage agents created by the Add New Service screens, the glossary,
term assignment and column descriptions, through the screens and through `solutions/lab6_openmetadata_answers.py`.
It has not been run on macOS or Windows by the author of this material.
