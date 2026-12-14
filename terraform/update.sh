#!/bin/bash
# Runs ON the backend instance (sent by .github/workflows/backend.yml or backend-deploy.ps1 after `git reset`).
# Usage: update.sh <docs-bucket> <region>
set -euxo pipefail
DOCS_BUCKET="$1"
REGION="$2"
cd /opt/impactmesh/backend

.venv/bin/pip install -r requirements.txt --quiet          # only installs what changed
aws s3 sync "s3://$DOCS_BUCKET/knowledge/" knowledge/ --region "$REGION" --delete
chown -R impactmesh:impactmesh /opt/impactmesh

systemctl restart impactmesh-api impactmesh-payments impactmesh-customers impactmesh-inventory
for _ in $(seq 1 30); do                                   # wait for the API to answer again
  curl -fsS http://127.0.0.1:8000/api/health && exit 0
  sleep 5
done
echo "backend did not come back after the update" >&2
exit 1
