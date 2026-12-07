#!/bin/sh
set -eu

kubectl "$@" rollout status deployment \
    -l app.kubernetes.io/part-of=delivery-lab --timeout=180s
kubectl "$@" exec -i deployment/gateway -- python - < ci/smoke.py
