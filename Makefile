CLUSTER ?= platform
export CLUSTER_NAME := $(CLUSTER)

.DEFAULT_GOAL := help
.PHONY: help up down status test lint argocd argocd-password grafana prometheus app

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

up: ## Create the kind cluster, install Calico + Argo CD, start GitOps sync
	./scripts/bootstrap.sh

down: ## Delete the kind cluster
	kind delete cluster --name $(CLUSTER)

status: ## Show Argo CD applications and demo pods
	kubectl -n argocd get applications
	kubectl get pods -n demo-dev
	kubectl get pods -n demo-prod

test: ## Run the app's unit tests locally
	cd app && pytest -q

lint: ## Lint the Helm chart and render the Kustomize overlays
	helm lint charts/demo-app -f charts/demo-app/values-dev.yaml
	helm lint charts/demo-app -f charts/demo-app/values-prod.yaml
	kubectl kustomize platform/overlays/dev > /dev/null
	kubectl kustomize platform/overlays/prod > /dev/null

argocd: ## Open Argo CD at https://localhost:8080
	kubectl -n argocd port-forward svc/argocd-server 8080:443

argocd-password: ## Print the initial Argo CD admin password
	@kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo

grafana: ## Open Grafana at http://localhost:3000 (admin / admin)
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80

prometheus: ## Open Prometheus at http://localhost:9090
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 9090:9090

app: ## Open the dev demo app at http://localhost:8000
	kubectl -n demo-dev port-forward svc/demo-app-web 8000:80
