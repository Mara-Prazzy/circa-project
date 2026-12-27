"""
Quick database check: connects with the settings in .env and prints how many
rows the main tables hold.

Usage:
    python scripts/test_db_connection.py            # checks DB_NAME (circa)
    python scripts/test_db_connection.py circa_test # checks another database
"""

import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from db.connection import get_connection, get_db_settings  # noqa: E402

TABLES = [
    "artefacttype",
    "artefact",
    "artefacttypeattribute",
    "artefactloginstance",
    "artefactlogattributevalue",
    "panel",
    "panelproduction",
]


def main():
    db_name = sys.argv[1] if len(sys.argv) > 1 else None
    settings = get_db_settings(db_name)
    target = f"{settings['database']} on {settings['host']}:{settings['port']}"

    try:
        connection = get_connection(db_name)
    except Exception as exc:  # noqa: BLE001
        print(f"Connection Failed ({target}): {exc}")
        sys.exit(1)

    print(f"DB Connection Successful ({target})")
    with connection, connection.cursor() as cursor:
        for table in TABLES:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM public.{table}")
                print(f"  {table:<28} {cursor.fetchone()[0]:>12,}")
            except Exception as exc:  # noqa: BLE001
                connection.rollback()
                print(f"  {table:<28} missing ({exc.__class__.__name__})")
    connection.close()


if __name__ == "__main__":
    main()
