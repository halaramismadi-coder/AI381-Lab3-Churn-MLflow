# AI381 Lab 5 Runbook (WSL2 Ubuntu + Minikube)

Follow this end-to-end guide in **WSL2 Ubuntu** from the repository root.

---

## 0. Prerequisites & Push to GitHub

1. Ensure the GitHub Actions CI/CD workflow has write permissions so the `gitops` job can commit image tags back to `main`:
   - On GitHub: **Repo → Settings → Actions → General → Workflow permissions → Read and write permissions → Save**.
2. If you make the GHCR package public after the first CI push (recommended for minikube), go to **GitHub Profile → Packages → `ai381-lab3-churn-mlflow` → Package settings → Change visibility → Public** (otherwise create an `imagePullSecret` in namespace `churn-ml`).
3. Commit and push all Lab 5 files to `main`:
   ```bash
   git add -A
   git commit -m "feat(lab5): add k8s manifests, gateway api, argocd, observability, drift, cost"
   git push origin main
   ```
   Wait for the GitHub Actions `ci` workflow (`test` → `build` → `gitops`) to finish green, then `git pull` locally so you have the CI-bumped image tag in `deploy/deployment.yaml`.

---

## 1. Start Minikube + Gateway API Controller (Tasks 1–2)

```bash
minikube start --driver=docker --cpus=4 --memory=6144
minikube addons enable metrics-server

# Install Gateway API CRDs + Envoy Gateway (ingress-nginx successor)
kubectl apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.2.0/standard-install.yaml
helm install eg oci://docker.io/envoyproxy/gateway-helm --namespace envoy-gateway-system --create-namespace
kubectl wait --timeout=5m -n envoy-gateway-system deployment/envoy-gateway --for=condition=Available
```

---

## 2. Install Argo CD & Sync `deploy/` (Task 3 / Checkpoint 1 & 2)

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --timeout=5m -n argocd deployment/argocd-server --for=condition=Available

# Point Argo CD at the deploy/ folder in this repo
kubectl apply -f argocd/application.yaml

# Get initial admin password & open Argo CD UI (keep running in another terminal)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
kubectl port-forward svc/argocd-server -n argocd 8443:443
```

Verify Checkpoint 1:
```bash
kubectl get all,hpa,gateway,httproute -n churn-ml
kubectl describe pod -n churn-ml -l app=churn-api
```

Test the live service through the **Gateway API HTTPRoute**:
```bash
ENVOY_SVC=$(kubectl get svc -n envoy-gateway-system --selector=gateway.envoyproxy.io/owning-gateway=churn-gateway -o jsonpath='{.items[0].metadata.name}')
kubectl port-forward -n envoy-gateway-system svc/$ENVOY_SVC 8080:80
```
In another terminal:
```bash
curl -s http://localhost:8080/health | jq .
curl -s -X POST http://localhost:8080/predict -H "Content-Type: application/json" -d @sample_request.json
curl -s http://localhost:8080/metrics | head -n 30
```

---

## 3. Bad Rollout & Rollback Demo (Task 4 / Checkpoint 2)

1. **Good CI → Argo CD sync:** Make a small change in `src/app/main.py` (e.g., update `FastAPI(title=...)`), commit and push to `main`. Show CI building the new commit image, updating `deploy/deployment.yaml`, and Argo CD syncing it.
2. **Bad rollout on purpose:** Update `deploy/deployment.yaml` to a non-existent tag (e.g. `:bad-version-999`) or push a broken change, commit and push:
   ```bash
   sed -i 's|image: ghcr.io/.*|image: ghcr.io/halaramismadi-coder/ai381-lab3-churn-mlflow:bad-version-999|' deploy/deployment.yaml
   git commit -am "test: intentional bad rollout" && git push origin main
   ```
   Watch Argo CD sync it and `kubectl get pods -n churn-ml` show the new pod failing (`ImagePullBackOff`) while the existing healthy pod keeps serving (`maxUnavailable: 0` + `readinessProbe`).
3. **Roll back:**
   ```bash
   git revert HEAD --no-edit && git push origin main
   ```
   (Or run `argocd app rollback churn-api <revision>` via Argo CD CLI.) Confirm the cluster returns to `Synced` + `Healthy`.

---

## 4. Standalone Prometheus and Grafana (Tasks 5–6)

The existing Helm releases in monitoring are prometheus and grafana. The Operator manifests and kube-prometheus-stack values are for a different installation. Keep each forward running in a separate terminal along with the Envoy forward from section 2.

```bash
kubectl port-forward -n monitoring svc/grafana 3000:80
kubectl port-forward -n monitoring svc/prometheus-server 9090:80
```

From the repository root, run `python3 observability/configure.py` with PyYAML installed. It reads the Grafana admin secret internally, sets up a Prometheus source and imports the four panels. It merges pod discovery and the SLO group into the server ConfigMap. Reapply after a Helm upgrade or loss of ephemeral Grafana data. Allow a minute for reload and two scrapes for rates.

Check [targets](http://localhost:9090/targets) for churn-api, [alerts](http://localhost:9090/alerts) for ChurnApiSLOLatencyBreach and the [dashboard](http://localhost:3000/d/ai381-churn-api-lab5). Use the test time range for historical results.

## 5. Load Test & HPA Scaling (Task 6 / Checkpoints 3 & 4)

Ensure Envoy Gateway port-forward (`8080:80`) is running, then in two terminals:
```bash
# Terminal 1: watch HPA and pods scale out
watch -n 2 "kubectl get hpa,pods -n churn-ml"

# Terminal 2: run k6 load test
k6 run -e BASE_URL=http://localhost:8080 loadtest/k6.js
```
Show the 4-panel Grafana dashboard (RPS, p95 latency, error rate, prediction distribution), HPA scaling from 1 to multiple replicas, and the `ChurnApiSLOLatencyBreach` rule in Prometheus Alerts / `observability/slo.md`.

---

## 6. Evidently Drift Report & AKS Cost Estimate (Tasks 7–8 / Checkpoint 5)

```bash
python3 -m venv .venv-drift && source .venv-drift/bin/activate
pip install -r drift/requirements.txt
python -m drift.drift_report --api-url http://localhost:8080 --n-samples 300
```
Open `drift/drift_report.html` in your browser and inspect `COST.md` alongside it.

### Local resource notes

On this WSL host, /tmp is RAM-backed. Put the drift virtual environment on the Linux disk under $HOME and finish generating the report before stressing the cluster. Grafana needed extra startup time after memory pressure. The following patch records the settings applied to the standalone deployment for recovery after a Helm upgrade.

```bash
kubectl patch deployment grafana -n monitoring --type=strategic -p '{"spec":{"template":{"spec":{"containers":[{"name":"grafana","resources":{"limits":{"cpu":"600m","memory":"384Mi"}},"startupProbe":{"httpGet":{"port":"grafana","path":"/api/health"},"periodSeconds":10,"failureThreshold":36,"timeoutSeconds":5}}]}}}}'
```
