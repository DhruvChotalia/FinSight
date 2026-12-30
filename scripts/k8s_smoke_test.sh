#!/usr/bin/env bash
# Checks a FinSight deployment on Kubernetes from the outside in:
#   1. every service is healthy, through the frontend and gateway
#   2. a test filing sent to Kafka reaches the knowledge graph
#   3. the app still answers while a gateway pod is replaced
set -euo pipefail

NS=finsight
APP=http://localhost:8080

forward() {
  pkill -f "port-forward.*svc/frontend" 2>/dev/null || true
  kubectl -n "$NS" port-forward svc/frontend 8080:80 >/dev/null 2>&1 &
  sleep 3
}

# retry <seconds> <what> <command...>: run the command until it succeeds
retry() {
  local limit=$1 what=$2 start=$SECONDS
  shift 2
  until "$@"; do
    if (( SECONDS - start > limit )); then
      echo "FAILED after ${limit}s: $what"
      return 1
    fi
    sleep 5
  done
  echo "OK ($((SECONDS - start))s): $what"
}

healthy() {
  local body
  body=$(curl -sf -m 10 "$APP/api/health") || return 1
  [ "$(jq -r .status <<<"$body")" = "ok" ]
}

filing_in_graph() {
  curl -sf -m 10 "$APP/api/graph/company/AAPL/risk-profile" \
    | jq -e '(.riskFactors | index("supply chain risk")) and .documentCount == 1' >/dev/null
}

forward
retry 180 "all six backend services are healthy through the frontend and gateway" healthy
curl -s "$APP/api/health" | jq -c .

# There is no AI key here, so this also proves the phrase-list fallback works.
echo '{"eventId":"k8s-smoke-1","source":"sec-filing","ticker":"AAPL","publishedAt":"2026-01-01","url":"https://example.com","rawContent":"Test filing: the company faces supply chain risk and credit risk."}' \
  | kubectl -n "$NS" exec -i kafka-0 -- kafka-console-producer --bootstrap-server kafka:29092 --topic raw-filings
retry 240 "a filing sent to Kafka reached Neo4j through the Java consumer and NLP pipeline" filing_in_graph
curl -s "$APP/api/graph/company/AAPL/risk-profile" | jq -c .

old=$(kubectl -n "$NS" get pod -l app=gateway -o jsonpath='{.items[0].metadata.name}')
kubectl -n "$NS" delete pod "$old" --wait=false
kubectl -n "$NS" rollout status deployment/gateway --timeout=120s
if kubectl -n "$NS" get pods -l app=gateway --field-selector=status.phase=Running -o name | grep -q "$old"; then
  kubectl -n "$NS" wait --for=delete "pod/$old" --timeout=60s
fi
retry 60 "the app works after Kubernetes replaced a deleted gateway pod" healthy
echo "All Kubernetes checks passed"
