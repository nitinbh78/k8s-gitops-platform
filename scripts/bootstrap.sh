#!/usr/bin/env bash
# kind + Calico + Argo CD, then Argo takes over from Git
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../versions.env
source "$ROOT/versions.env"
CLUSTER_NAME="${CLUSTER_NAME:-platform}"

for cmd in docker kind kubectl; do
  command -v "$cmd" >/dev/null || { echo "error: '$cmd' is not installed" >&2; exit 1; }
done

if grep -rq "YOUR_GITHUB_USERNAME" "$ROOT/argocd"; then
  echo "error: run ./scripts/set-repo-url.sh <your-github-username> first" >&2
  exit 1
fi

step() { printf '\n==> %s\n' "$*"; }

step "Creating kind cluster '$CLUSTER_NAME'"
if kind get clusters | grep -qx "$CLUSTER_NAME"; then
  echo "cluster already exists, reusing it"
else
  kind create cluster --name "$CLUSTER_NAME" --config "$ROOT/kind/cluster.yaml"
fi
kubectl config use-context "kind-$CLUSTER_NAME" >/dev/null

step "Installing Calico $CALICO_VERSION"
kubectl apply -f "https://raw.githubusercontent.com/projectcalico/calico/${CALICO_VERSION}/manifests/calico.yaml"
kubectl -n kube-system rollout status daemonset/calico-node --timeout=300s
kubectl wait --for=condition=Ready nodes --all --timeout=300s

step "Installing Argo CD ($ARGOCD_VERSION)"
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=300s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=300s

step "Handing over to GitOps (root app-of-apps)"
kubectl apply -f "$ROOT/argocd/root-app.yaml"

cat <<EOF

Done. Argo CD is now syncing everything else from Git (allow 3-5 minutes).

  Watch progress:   kubectl -n argocd get applications -w
  Argo CD UI:       make argocd     -> https://localhost:8080  (user: admin, password: make argocd-password)
  Grafana:          make grafana    -> http://localhost:3000   (admin / admin)
  Demo app (dev):   make app        -> http://localhost:8000/healthz
EOF
