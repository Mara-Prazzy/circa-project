"""
Creates and initialises the test database (circa_test) for safe V2 pipeline testing.

Two modes:

  Copy mode (default) — needs an existing `circa` database:
    1. Drop and recreate circa_test
    2. Restore the full schema + reference/metadata data from circa
    3. Truncate all time-series tables so ingestion starts from a clean slate

  Fresh mode (--from-schema) — for a new machine with no `circa` database:
    1. Drop and recreate circa_test
    2. Apply schema.sql
    3. Load seeds/reference_data.sql (device types, devices, attributes)

Production data in `circa` is NEVER modified.

Connection settings come from .env (DB_USER, DB_PASSWORD, DB_HOST, DB_PORT,
DB_NAME for the source DB, TEST_DB_NAME for the test DB).

Usage:
    python scripts/setup_test_db.py                # copy from circa
    python scripts/setup_test_db.py --from-schema  # build from schema.sql
"""

import argparse
import logging
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.append(os.path.join(ROOT, "src"))

from db.connection import get_db_settings, get_test_db_name  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

SCHEMA_FILE = os.path.join(ROOT, "schema.sql")
REFERENCE_DATA_FILE = os.path.join(ROOT, "seeds", "reference_data.sql")
DUMP_FILE = os.path.join(ROOT, "schema_and_data.sql")

# Tables that hold time-series data — will be emptied in the test DB.
# These are the only tables the V2 pipeline writes to.
TIME_SERIES_TABLES = [
    "artefactlogattributevalue",   # must come before artefactloginstance (FK)
    "artefactloginstance",
    "panelproduction",
]


def run(cmd: list, env: dict, check=True) -> subprocess.CompletedProcess:
    log.debug("Running: " + " ".join(cmd))
    return subprocess.run(cmd, env=env, check=check, capture_output=False)


def setup_test_db(from_schema=False):
    settings = get_db_settings()
    source_db = settings["database"]
    test_db = get_test_db_name()

    if test_db == source_db:
        raise SystemExit(
            f"TEST_DB_NAME and DB_NAME are both '{test_db}'. Refusing to drop it."
        )

    env = os.environ.copy()
    env["PGPASSWORD"] = settings["password"]
    base_args = ["-U", settings["user"], "-h", settings["host"], "-p", str(settings["port"])]
    # -X skips ~/.psqlrc; connect to the 'postgres' DB for CREATE/DROP DATABASE
    admin_args = ["-X"] + base_args + ["-d", "postgres"]

    # 1. Drop and recreate test DB
    log.info(f"Dropping '{test_db}' if it exists...")
    run(["psql"] + admin_args + ["-c", f'DROP DATABASE IF EXISTS "{test_db}";'], env=env)

    log.info(f"Creating '{test_db}'...")
    run(["psql"] + admin_args + ["-c", f'CREATE DATABASE "{test_db}";'], env=env)

    if from_schema:
        # 2. Apply the schema. A few SET lines in the dump are for newer
        #    Postgres versions; psql reports them and carries on.
        log.info(f"Applying {os.path.basename(SCHEMA_FILE)}...")
        run(["psql", "-X", "-q"] + base_args + ["-d", test_db, "-f", SCHEMA_FILE], env=env)

        # 3. Load reference data (device types, devices, attribute definitions)
        log.info(f"Loading {os.path.relpath(REFERENCE_DATA_FILE, ROOT)}...")
        run(
            ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1"] + base_args
            + ["-d", test_db, "-f", REFERENCE_DATA_FILE],
            env=env,
        )
        log.info(f"Done — '{test_db}' has the schema and reference data, no time-series data.")
        return

    # 2. Dump source DB (simpler to dump everything and then truncate)
    log.info(f"Dumping '{source_db}' to {os.path.basename(DUMP_FILE)} ...")
    run(["pg_dump"] + base_args + ["-f", DUMP_FILE, source_db], env=env)

    # 3. Restore into test DB
    log.info(f"Restoring into '{test_db}'...")
    run(["psql", "-X"] + base_args + ["-d", test_db, "-f", DUMP_FILE], env=env)

    # 4. Truncate time-series tables so the test DB starts empty for ingestion
    log.info("Truncating time-series tables in test DB...")
    truncate_sql = "; ".join(
        [f"TRUNCATE TABLE {t} CASCADE" for t in TIME_SERIES_TABLES]
    ) + ";"
    run(["psql", "-X"] + base_args + ["-d", test_db, "-c", truncate_sql], env=env)

    # 5. Cleanup dump file
    if os.path.exists(DUMP_FILE):
        os.remove(DUMP_FILE)
        log.info(f"Removed {os.path.basename(DUMP_FILE)}")

    log.info(
        f"Done — '{test_db}' is ready with all metadata but empty time-series tables."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create the CIRCA test database")
    parser.add_argument(
        "--from-schema",
        action="store_true",
        help="Build from schema.sql + seeds/reference_data.sql instead of copying 'circa'.",
    )
    args = parser.parse_args()
    setup_test_db(from_schema=args.from_schema)
