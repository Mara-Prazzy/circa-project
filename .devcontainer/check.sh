#!/usr/bin/env bash
# Quick check that the codespace setup worked: data is loaded and the
# dashboards answer on port 8501. Used by .github/workflows/codespace.yml.
set -euo pipefail
cd "$(dirname "$0")/.."

python - <<'PY'
import sys
sys.path.insert(0, "src")
from sqlalchemy import text
from db.connection import get_sqlalchemy_engine

with get_sqlalchemy_engine("circa_test").connect() as conn:
    n = conn.execute(text("SELECT COUNT(*) FROM artefactlogattributevalue")).scalar()
print("values loaded:", n)
assert n > 0, "no data in circa_test"
PY

nohup bash .devcontainer/start-dashboards.sh > /tmp/streamlit.log 2>&1 &
# Check over IPv4 (127.0.0.1), the way Codespaces port forwarding connects
for _ in $(seq 1 30); do
  curl -4sf http://127.0.0.1:8501/_stcore/health > /dev/null && break
  sleep 2
done
curl -4sf http://127.0.0.1:8501/_stcore/health || { cat /tmp/streamlit.log; exit 1; }
echo
# The page itself loads, not only the health check
curl -4sf http://127.0.0.1:8501/ | grep -qi "<html" || { echo "dashboard page did not load"; exit 1; }
echo
echo "dashboards answer on port 8501"
