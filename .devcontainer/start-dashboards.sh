#!/usr/bin/env bash
# Starts the Streamlit dashboards on port 8501, reading the circa_test database.
# Stop them with Ctrl+C.
set -euo pipefail
cd "$(dirname "$0")/../streamlit_app"
# The two server flags let Streamlit work behind the Codespaces port forwarding.
DB_NAME=circa_test exec streamlit run app.py \
  --server.headless true \
  --server.port 8501 \
  --server.enableCORS false \
  --server.enableXsrfProtection false
