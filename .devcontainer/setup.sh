#!/usr/bin/env bash
# Runs once when the codespace is created. Safe to run again by hand.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== Installing the PostgreSQL command-line tools (psql)"
# The base image lists a Yarn package source whose signing key has expired,
# which makes apt-get update fail. Yarn isn't needed here, so drop that source.
sudo rm -f /etc/apt/sources.list.d/yarn.list
sudo apt-get update -qq
sudo apt-get install -y -qq postgresql-client > /dev/null

echo "== Installing Python packages"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements-dev.txt

if [ ! -f .env ]; then
  echo "== Writing .env for the codespace database"
  cat > .env <<'ENV'
# Made by .devcontainer/setup.sh for the codespace's own PostgreSQL container.
DB_HOST=localhost
DB_PORT=5432
DB_NAME=circa
DB_USER=postgres
DB_PASSWORD=postgres
TEST_DB_NAME=circa_test
ENV
fi

echo "== Waiting for PostgreSQL"
for _ in $(seq 1 30); do
  pg_isready -h localhost -p 5432 -U postgres -q && break
  sleep 2
done
pg_isready -h localhost -p 5432 -U postgres

if [ ! -d data/sample ]; then
  echo "== Writing DUMMY data into data/sample"
  python scripts/generate_dummy_data.py
fi

echo "== Building circa_test and loading the dummy data"
python scripts/run_pipeline.py --from-schema

echo
echo "Ready. The dummy data is loaded into circa_test, so there's no need to run"
echo "the pipeline again. Start the dashboards with:"
echo "    bash .devcontainer/start-dashboards.sh"
