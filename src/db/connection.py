"""
Database connection helpers.

All settings come from environment variables, loaded from the `.env` file in
the project root (see `.env.example`). Every script and dashboard gets its
connection from here, so credentials live in one place.
"""

import os
from urllib.parse import quote_plus

import psycopg2
from dotenv import find_dotenv, load_dotenv
from sqlalchemy import create_engine

# Load .env from the current folder or the nearest parent folder that has one.
load_dotenv(find_dotenv(usecwd=True))


def get_db_settings(db_name=None):
    """Return the connection settings, optionally overriding the database name."""
    return {
        "database": db_name or os.getenv("DB_NAME", "circa"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
    }


def get_test_db_name():
    """Name of the safe test database that the ingestion scripts target."""
    return os.getenv("TEST_DB_NAME", "circa_test")


def get_connection(db_name=None):
    return psycopg2.connect(**get_db_settings(db_name))


def get_sqlalchemy_engine(db_name=None):
    s = get_db_settings(db_name)
    connection_string = (
        f"postgresql+psycopg2://{s['user']}:{quote_plus(s['password'])}"
        f"@{s['host']}:{s['port']}/{s['database']}"
    )
    return create_engine(connection_string)
