# Phenobase Dataplatform

[![Python](https://img.shields.io/badge/python-3.12-blue)](environment.yml)
[![CI](https://github.com/EOA-team/035_phenobase/actions/workflows/ci.yml/badge.svg)](https://github.com/EOA-team/035_phenobase/actions/workflows/ci.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL%20v3-blue)](LICENSE)

Data platform for UAV hyperspectral trials at Agroscope. It stores structural data
in a PostgreSQL/PostGIS database and orthomosaics on NAS/local storage, and makes
everything accessible through a FastAPI gateway — so crop researchers can develop
and evaluate crop trait retrieval models instead of wrestling with unorganized
data, scripts, and models.

## What's Included (Proof of Concept)

This repository implements the catalog data upload cycle:

- **FastAPI gateway** with interactive OpenAPI docs (`/docs`)
- **API-key authentication** with `reader` / `writer` / `admin` roles
- **Upload cycle for catalog tables** (`crop_type`, `treatment`, `unit`,
  `variable`, `user`): CSV upload with row-level validation, atomic
  insert/update/delete transactions
- **CSV export & upload templates** for every registered table
- **Extensible table registry** — register a new table and the API supports
  it automatically (src/models/registry.py)
- **Upload archiving** to local storage or NAS (SMB)
- **Database management scripts** (reset, seed, inspect) and a **pytest suite**
  with CI quality gates (mypy, ruff)

Not yet included (planned, see thesis): design & trial tables, orthomosaic
management, MLflow model registry, trait retrieval pipeline.

The full system design and database schema are described in the master thesis
*Designing a Data Platform Prototype for UAV Hyperspectral Crop Trait Retrieval
Model Development and Evaluation at Agroscope* (Hochschule Luzern, MSc in
Applied Data Science and AI).

<img width="906" height="307" alt="image" src="https://github.com/user-attachments/assets/3e48367e-f584-40f8-80f0-de135cc26f4f" />

## Repository Structure

```
.
├── src/                  # source code (FastAPI app, db access, scripts)
│   └── scripts/database/ # database reset / seed / inspect scripts
├── tests/                # unit & integration tests (pytest)
├── seeds/                # seed data (test users)
├── docker/               # docker-compose for local PostgreSQL + PostGIS
├── docs/                 # cheatsheets, ERM
├── data/                 # input data (gitignored)
├── results/              # outputs (gitignored)
├── environment.yml       # conda environment
└── README.md
```

## Installation

```bash
git clone https://github.com/EOA-team/035_phenobase.git
cd 035_phenobase
conda env create -f environment.yml
conda activate 035_phenobase
```

## Run Locally (Development Setup)

**1. Start PostgreSQL (incl. PostGIS)** — requires [Docker Compose](https://docs.docker.com/compose/install/):

```bash
docker compose -f docker/docker-compose.yml up -d
```

**2. Configure the environment** (defaults match the docker container):

```bash
cp .env.template .env
```

**3. Initialize the database** (reset, seed, verify):

```bash
python -m src.scripts.database.00_reset        # drop & recreate all tables
python -m src.scripts.database.01_load_users   # seed test users
python -m src.scripts.database.inspect_users   # print tables & users to verify
```

**4. (Optional) Run the tests** — independent of Agroscope FOLA infrastructure:

```bash
pytest -s -v -m "not ags_fola"
```

**5. Start the API** — runs on http://localhost:8000/:

```bash
uvicorn src.main:app --host localhost --port 8000
```

**6. (Optional) Start MLflow** — planned model/recipe registry component:

```bash
mlflow server --host localhost --port 5000
```

Steps 1–3 and 5 are the minimum to run the platform locally; steps 4 and 6 are optional.

## Run on Agroscope FOLA Infrastructure (Production)

The platform runs on the drone workstation and needs access to the FOLA PostgreSQL
server, the NAS, and the Gamarello cluster. The following components must be
provisioned (via Agroscope IT):

- PostgreSQL server with PostGIS (databases `phenobase` and `test_phenobase`)
- NAS share with a normal user (read) and a service user (read/write)
- Service account on the Gamarello cluster (SSH)
- Traefik reverse proxy on the workstation (Windows service via NSSM, TLS
  certificate), forwarding HTTPS port 443 to the local services

**1. Configure the environment** — set in `.env`:

```ini
INFRASTRUCTURE=ags_fola
DEPLOY_STAGE=production            # use test while setting up
DB_HOST=<fola-postgres-host>       # plus DB_PORT / DB_USER / DB_PASSWORD
STORAGE_HOST=<nas-host>            # plus STORAGE_SHARE / STORAGE_FOLDER
FOLA_BASE_DOMAIN=<workstation>     # plus FOLA_GAMARELLO_DOMAIN
FOLA_NORMAL_USER=<read-account>     # plus FOLA_NORMAL_PASSWORD (NAS read-only)
FOLA_SERVICE_USER=<write-account>  # plus FOLA_SERVICE_PASSWORD (NAS write + SSH)
```

**2. Initialize the production database** — the scripts ask for confirmation in
production; in FOLA mode users are loaded from the NAS seed
(`drone\phenobase\production\seed\users.json`):

```bash
python -m src.scripts.database.00_reset
python -m src.scripts.database.01_load_users
python -m src.scripts.database.inspect_users
```

**3. Verify infrastructure connectivity** — NAS permissions (read vs. write) and
SSH to Gamarello. Run with `DEPLOY_STAGE=test`, since the production safeguard
skips all tests otherwise:

```bash
pytest -s -v -m ags_fola
```

**4. Start the API on the workstation** (reachable through the reverse proxy):

```bash
uvicorn src.main:app --host localhost --port 8000
```

**5. (Optional) Start MLflow** — behind the same proxy, port 5000:

```bash
mlflow server --host localhost --port 5000
```

## Usage

Requests are authenticated with an `X-API-Key` header. `.env.template` ships three
test users: `HANS_MUELLER_API_KEY` (reader), `MAX_MUSTERMANN_API_KEY` (writer),
`SABRINA_SCHINDLER_API_KEY` (admin).

Sample upload (treatment table):

1. Open http://localhost:8000/docs and authorize with the writer key
2. Download the CSV template: `GET /data/export/template/treatment`
3. Upload the filled CSV: `POST /data/upload/csv/treatment`
4. Verify: `GET /data/export/table/treatment` — the raw upload is also logged to `STORAGE_LOCAL_PATH`

## Development

Quality gates (as run by [CI](.github/workflows/ci.yml)):

```bash
ruff check && ruff format --check && mypy .
pytest --cov=src/ -m "not ags_fola"
```

See [docs/cheatsheet.md](docs/cheatsheet.md) for more commands.

## License

Distributed under the AGPL-3.0 License — see [LICENSE](LICENSE).
