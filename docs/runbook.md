# Runbook

One section per alert. `<ns>` is `demo-dev` or `demo-prod`.

## DemoAppWebDown

No web pod is passing its readiness check.

1. `kubectl -n <ns> get pods -l app.kubernetes.io/component=web`
2. Pods in `CrashLoopBackOff` or `ImagePullBackOff`: `kubectl -n <ns> describe pod <pod>` and `kubectl -n <ns> logs <pod> --previous`.
3. Pods running but not ready: `/readyz` fails when Redis is unreachable. Check `kubectl -n <ns> get pods -l app.kubernetes.io/component=redis` and the NetworkPolicies (`kubectl -n <ns> get networkpolicy`).
4. A bad release: roll back by reverting the image tag commit in Git. Argo CD syncs the revert. Don't edit the cluster by hand, because self-heal will undo it.

## DemoAppHighErrorRate

More than 5% of HTTP responses are 5xx.

1. Open the Grafana "Demo App" dashboard and find when the error ratio rose.
2. Compare with recent syncs: `kubectl -n argocd get application demo-app-<env> -o jsonpath='{.status.history}'`.
3. Check web logs: `kubectl -n <ns> logs deploy/demo-app-web --since=15m`.
4. If a deploy caused it, revert the commit.

## DemoAppQueueBacklog

More than 50 Celery tasks have been waiting for 10 minutes.

1. Are workers running? `kubectl -n <ns> get pods -l app.kubernetes.io/component=worker`
2. Worker logs: `kubectl -n <ns> logs deploy/demo-app-worker --since=15m`
3. Workers healthy but slow: scale out by raising `worker.replicas` in the environment's values file and merging the change.

## DemoAppPodRestarting

A pod restarted more than 3 times in 15 minutes.

1. `kubectl -n <ns> describe pod <pod>` and look at "Last State" for `OOMKilled` or the exit code.
2. `OOMKilled`: raise the memory limit in values and check the quota in `platform/overlays/prod/resource-quota.yaml`.
3. Failed liveness probe: check `/healthz` latency and the logs from the previous container.
