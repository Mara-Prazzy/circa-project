"""
Shared test setup.

Tests that need no database run anywhere. Tests marked `db` need a PostgreSQL
server and the `psql` command; they build a throwaway database from schema.sql
and seeds/reference_data.sql, load DUMMY data written by
scripts/generate_dummy_data.py, and drop nothing else.

Database settings come from the usual DB_HOST / DB_PORT / DB_USER /
DB_PASSWORD variables (or .env). The throwaway database is called
`circa_pytest` (set CIRCA_PYTEST_DB to change it). It is dropped and
recreated on every run, so never point it at a database you care about.

Without a reachable server the `db` tests are skipped. Set
CIRCA_REQUIRE_DB=1 (the GitHub workflow does) to make them fail instead.
"""

import contextlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "src", ROOT / "streamlit_app"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

TEST_DB = os.getenv("CIRCA_PYTEST_DB", "circa_pytest")
GENERATOR = ROOT / "scripts" / "generate_dummy_data.py"
START = "2024-10-01"
DAYS = 3  # enough for every dashboard (the daily decomposition needs 2 days)

# Point the code at the throwaway database before db.connection is imported.
# load_dotenv() never overrides variables that are already set.
os.environ["TEST_DB_NAME"] = TEST_DB
os.environ.setdefault("MPLBACKEND", "Agg")


def generate_dummy_data(out_dir, days=DAYS, start=START, seed=42):
    """Write dummy source files into <out_dir>/data/sample and return that folder."""
    sample = Path(out_dir) / "data" / "sample"
    subprocess.run(
        [sys.executable, str(GENERATOR), "--days", str(days), "--start", start,
         "--seed", str(seed), "--out", str(sample)],
        check=True, capture_output=True, text=True,
    )
    return sample


@contextlib.contextmanager
def working_dir(path):
    """The pipeline reads data/sample/... relative to the current folder."""
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


@pytest.fixture(scope="session")
def dummy_data(tmp_path_factory):
    """Folder holding data/sample/ with DAYS days of dummy files."""
    root = tmp_path_factory.mktemp("circa_data")
    generate_dummy_data(root)
    return root


def _server_problem():
    """None if a PostgreSQL server and psql are usable, else the reason."""
    if shutil.which("psql") is None:
        return "psql is not on PATH"
    try:
        import psycopg2
        from db.connection import get_db_settings
    except ImportError as e:  # pragma: no cover
        return f"missing package: {e}"
    s = get_db_settings("postgres")
    try:
        psycopg2.connect(connect_timeout=3, **s).close()
    except Exception as e:
        return f"cannot connect to PostgreSQL at {s['host']}:{s['port']} ({e})"
    return None


@pytest.fixture(scope="session")
def pg_available():
    problem = _server_problem()
    if problem:
        if os.getenv("CIRCA_REQUIRE_DB") == "1":
            pytest.fail(f"CIRCA_REQUIRE_DB=1 but {problem}")
        pytest.skip(problem)


@pytest.fixture(scope="session")
def loaded_db(pg_available, dummy_data):
    """
    Build circa_pytest from schema.sql + seeds, seed metadata and run every
    pipeline step on the dummy data. Yields a SQLAlchemy engine.

    While the session runs, DB_NAME points at circa_pytest so the dashboards
    (which read DB_NAME) see the test data.
    """
    from db.connection import get_sqlalchemy_engine
    from scripts.setup_test_db import setup_test_db
    from scripts.seed_metadata_v2 import seed_kaatru_metadata, seed_panel_metadata
    import scripts.backfill_data_v2 as pipeline

    old_db_name = os.environ.get("DB_NAME")
    # setup_test_db refuses to run when DB_NAME == TEST_DB_NAME
    if old_db_name == TEST_DB:
        os.environ["DB_NAME"] = "circa"
    setup_test_db(from_schema=True)

    engine = get_sqlalchemy_engine(TEST_DB)
    with working_dir(dummy_data):
        seed_kaatru_metadata(engine)
        seed_panel_metadata(engine)
        pipeline.process_studer(engine)
        pipeline.process_enphase_gateway(engine)
        pipeline.process_enphase_panels(engine)
        pipeline.process_open_weather(engine)
        pipeline.process_kaatru_weather(engine)

    os.environ["DB_NAME"] = TEST_DB
    try:
        yield engine
    finally:
        engine.dispose()
        if old_db_name is None:
            os.environ.pop("DB_NAME", None)
        else:
            os.environ["DB_NAME"] = old_db_name
