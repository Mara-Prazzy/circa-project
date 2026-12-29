#!/usr/bin/env bash
# Starts the Streamlit dashboards on port 8501, reading the circa_test database.
# Stop them with Ctrl+C.
set -euo pipefail
cd "$(dirname "$0")/../streamlit_app"

echo "Open the dashboards from the Ports tab: port 8501, globe icon."
echo "(The Local, Network and External URLs Streamlit prints don't open from outside the codespace.)"
echo

# --server.address 0.0.0.0: listen on IPv4, which Codespaces port forwarding uses
#   (left to itself, this Streamlit version listens on IPv6 "::").
# CORS/XSRF flags: let Streamlit work behind the Codespaces forwarded address.
DB_NAME=circa_test exec streamlit run app.py \
  --server.headless true \
  --server.address 0.0.0.0 \
  --server.port 8501 \
  --server.enableCORS false \
  --server.enableXsrfProtection false \
  --browser.gatherUsageStats false
