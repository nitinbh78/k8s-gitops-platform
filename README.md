# k8s-gitops-platform

[![ci](https://github.com/nitinbh78/k8s-gitops-platform/actions/workflows/ci.yaml/badge.svg)](https://github.com/nitinbh78/k8s-gitops-platform/actions/workflows/ci.yaml)

At my last job I built and ran an on-prem Kubernetes cluster for a QA team of 70+ people. None of that work can go on GitHub, so this repo is a small version of the similar setup that anyone can run on a laptop.

It's a kind cluster where Argo CD deploys everything from this repo, plus a small Django/Celery app with monitoring, alerts and locked-down networking. GitHub Actions tests, scans and signs every image before it's deployed.

## How it fits together

```mermaid
flowchart LR
  gh[GitHub repo] --> ci[GitHub Actions]
  ci -->|signed image| ghcr[(GHCR)]
  ci -->|bumps dev image tag| gh
  gh -->|watched by| argo
  subgraph kind[kind cluster + Calico]
    argo[Argo CD] --> platform[namespaces + network policies]
    argo --> app[demo-app dev/prod]
    argo --> mon[Prometheus + Grafana]
    app --- web[Django] --> redis[(Redis)]
    worker[Celery worker] --> redis
  end
  ghcr --> app
```

The app is simple on purpose: you POST a number, a Celery worker calculates that Fibonacci number, and you poll for the result. It's only there so the platform has something real to run, scale and alert on.

## What's in it

- **Calico instead of kind's default CNI.** kind's built-in networking ignores NetworkPolicies, so without Calico they'd do nothing.
- **Default-deny networking.** Each namespace starts with everything blocked except DNS. The chart then opens only web → Redis, worker → Redis and Prometheus → web.
- **Argo CD app-of-apps.** One root app points at `argocd/apps/`, and everything else comes from there. Auto-sync, prune and self-heal are on.
- **Helm for the app, Kustomize for the platform.** dev and prod overlays, and prod gets a ResourceQuota and LimitRange.
- **Hardened pods.** Non-root, read-only filesystem, no capabilities, seccomp. Both namespaces enforce the `restricted` Pod Security level, so anything that doesn't comply is rejected.
- **Monitoring.** A ServiceMonitor, two custom metrics (queue depth and jobs submitted), a Grafana dashboard, and four alerts that each link to a section of [the runbook](docs/runbook.md).
- **CI.** pytest, `helm lint`, kubeconform (CRDs included), a Trivy scan gate, an SBOM, and keyless cosign signing through GitHub OIDC, so there are no keys to leak.
- **Promotion through Git.** Merging to main auto-deploys to dev. Prod only changes when a PR bumps its tag.

## Running it

You'll need Docker with about 8 GB of RAM (Prometheus is the hungry one), plus [kind](https://kind.sigs.k8s.io/) and kubectl.

1. Fork or push this repo to your own GitHub account (it needs to be public so Argo CD can read it without credentials).
2. Swap in your username and push:
   ```bash
   ./scripts/set-repo-url.sh <your-username>
   git commit -am "Point manifests at my repo" && git push
   ```
3. Under Settings → Actions → General, set workflow permissions to "Read and write". CI needs it to commit the dev image tag.
4. Wait for the first CI run on main to finish. It pushes the image to GHCR. Then make the package public (Profile → Packages → demo-app → Package settings).
5. Then:
   ```bash
   make up
   kubectl -n argocd get applications -w   # takes a few minutes
   ```

Once everything is Synced/Healthy:

```bash
make app   # leave running
curl -s -X POST localhost:8000/api/jobs -H 'Content-Type: application/json' -d '{"n": 90}'
curl -s localhost:8000/api/jobs/<id>
```

`make argocd`, `make grafana` and `make prometheus` open the UIs. `make help` lists the rest. `make down` deletes the cluster.

## Deploying a change

1. Open a PR. CI runs the tests and validates the manifests.
2. Merge it. CI builds, scans, pushes and signs the image, then commits the new tag to `values-dev.yaml`.
3. Argo CD picks up that commit and rolls it out to `demo-dev`.
4. To promote to prod, open a PR that copies the tag into `values-prod.yaml`.
5. Rolling back is a `git revert`.

To check that an image really came from this repo's CI:

```bash
cosign verify ghcr.io/<your-username>/k8s-gitops-platform/demo-app:<tag> \
  --certificate-identity-regexp 'https://github.com/<your-username>/k8s-gitops-platform/.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

## Things worth poking at

- **Network policies:** from the `default` namespace, `nc -zv -w 3 demo-app-redis.demo-dev 6379` (e.g. in a busybox pod) times out. From the web pod, Redis answers:
  `kubectl -n demo-dev exec deploy/demo-app-web -- python -c "import redis; print(redis.Redis(host='demo-app-redis').ping())"`
- **Self-heal:** scale `demo-app-web` to 0 with kubectl and Argo CD puts it back within a few seconds.
- **Alerts:** set `web.replicas: 0` in Git and watch `DemoAppWebDown` go pending, then firing.
- **Queue backlog:** scale the worker to 0, submit 60 jobs in a loop, and watch the queue panel climb.

## Shortcuts I took

- **Redis** is a plain Deployment in the chart, with no persistence. Fine here; in a real setup I'd use a managed service or an operator.
- **The Django secret key** sits in the values files. Wrong for anything real. External Secrets is on the list below.
- **No ingress.** Everything is reached through port-forward to keep the cluster light.
- **gunicorn runs one worker with threads,** so the Prometheus counters stay in one process. Running more workers would need `prometheus_client`'s multiprocess mode.

## TODO

- [ ] Gateway API (probably Envoy Gateway) in place of port-forwarding
- [ ] Kyverno policy that only admits images signed by this repo
- [ ] External Secrets Operator
- [ ] Same platform on EKS, built with Terraform

## Layout

```
app/               Django + Celery app, tests, Dockerfile
charts/demo-app/   Helm chart
platform/          Kustomize base + dev/prod overlays
argocd/            root app and child apps
kind/              cluster config
scripts/           bootstrap + setup
docs/runbook.md    what to do when an alert fires
```

## License

MIT
