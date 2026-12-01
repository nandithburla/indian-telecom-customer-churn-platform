# Monitoring Guide (Prometheus, Grafana, Alertmanager)

## How it fits together

```
backend pods ──/metrics──► Prometheus ──► Grafana (3 dashboards)
   (ServiceMonitor from          │
    the app's Helm chart)        └──► alert rules ──► Alertmanager
node-exporter, kube-state-metrics, kubelet ──► Prometheus   (infrastructure metrics)
```

| Component | Installed by | Purpose |
|---|---|---|
| metrics-server | Helm (`helm/metrics-server-values.yaml`) | Live CPU for the HPA |
| Prometheus, Grafana, Alertmanager, node-exporter, kube-state-metrics | Helm `kube-prometheus-stack` 94.2.2 (`helm/monitoring-values.yaml`) | Metrics, dashboards, alerts |
| ServiceMonitor | the app chart (`helm/churn-platform`) | Tells Prometheus to scrape `/metrics` on every backend pod |
| Alert rules + 3 dashboards | `kubectl apply -k monitoring/` | Our PrometheusRule and dashboard ConfigMaps |

## Install (local Docker Desktop cluster)

For EKS, follow [eks-setup.md](eks-setup.md) step 6. Always pass `--context docker-desktop` locally,
so nothing is applied to a cloud cluster by mistake.

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update

# metrics-server (LOCAL values file: skips kubelet TLS checks; not for EKS)
helm --kube-context docker-desktop upgrade --install metrics-server metrics-server/metrics-server \
  --version 3.14.0 -n kube-system -f helm/metrics-server-values.yaml

# Prometheus + Grafana + Alertmanager (second file is LOCAL ONLY: node-exporter fix for Docker Desktop)
helm --kube-context docker-desktop upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 94.2.2 -n monitoring --create-namespace \
  -f helm/monitoring-values.yaml -f helm/monitoring-values-local.yaml --wait --timeout 12m

# Alert rules and dashboards (after the app chart is installed)
kubectl --context docker-desktop apply -k monitoring/
```

## Open the tools

```bash
kubectl --context docker-desktop -n monitoring port-forward svc/monitoring-grafana 3001:80
kubectl --context docker-desktop -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9091:9090
kubectl --context docker-desktop -n monitoring port-forward svc/monitoring-kube-prometheus-alertmanager 9093:9093
```

Grafana: http://localhost:3001, user `admin`. The password is random and stored in a Kubernetes Secret:

```powershell
$p = kubectl --context docker-desktop -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p))
```

**On AWS EKS:** one command opens all three through a private tunnel and copies the Grafana password to the clipboard:

```powershell
powershell -File infra/aws/open-monitoring.ps1
```

Grafana http://localhost:3000, Prometheus http://localhost:9090, Alertmanager http://localhost:9093. They have no
public address on purpose.

## The three dashboards

Generated from code by `monitoring/grafana/build_dashboards.py` (edit the panel list, run the
script, then `kubectl apply -k monitoring/`).

| Dashboard | Panels |
|---|---|
| **1. Kubernetes Infrastructure** | Nodes ready, running and not-ready pods, restarts (1h), HPA current/max replicas, node CPU and memory, pod CPU and memory, network traffic, replicas current vs desired |
| **2. Application** | API availability, requests/second, 5xx error rate, p95 latency, requests by route, p95 latency by route, responses by status code, endpoint usage |
| **3. ML Model Monitoring** | Active model version, predictions (1h), largest drift PSI, revenue at risk scored, predictions by source, risk mix, predictions by operator and circle, probability distribution, PSI per feature, live vs training model quality |

Verified locally: every panel query returns data. Two notes:
- The "live" model-quality bars appear only after labelled outcomes are uploaded.
- Docker Desktop does not expose per-pod network counters, so the network panel shows node traffic there. Per-pod traffic appears on EKS.

## Alert rules (`monitoring/prometheus/alert-rules.yaml`)

| Alert | Fires when | Severity |
|---|---|---|
| ChurnApiDown | No backend pod reachable for 2 min | critical |
| ChurnApiHighErrorRate | > 5% of requests are 5xx for 5 min (with real traffic) | warning |
| ChurnApiSlowResponses | p95 latency > 1 s for 5 min | warning |
| ChurnPodRestarting | > 3 restarts of a pod in 15 min | warning |
| ChurnBackendAtMaxReplicas | HPA at its maximum for 10 min (needs more capacity) | warning |
| ChurnFeatureDriftSignificant | Largest feature PSI > 0.25 for 5 min | warning |
| ChurnModelPerformanceDegraded | PR-AUC on labelled outcomes is 0.05+ below training | critical |
| ChurnHighRiskShareSpike | > 50% of the last 30 min's predictions are High risk (with > 100 predictions) | info |

None of them should fire on a healthy, idle system. In testing they behaved as expected:
- The tariff-hike upload raised the drift alert.
- The load test raised the max-replicas alert.
- An earlier load test repeated **one** high-risk customer. That raised the high-risk spike alert, but it
  also filled the drift window with copies of that customer, so drift looked "significant" (max PSI 9.1 on
  EKS) although nothing had changed. Two fixes (1 December 2026): the load test now scores random real
  customers, and the drift window keeps only **distinct** customers. Result: 2,902 load-test requests
  gave a stable drift reading (max PSI 0.019), and the tariff-hike upload still showed significant drift (4.79).

The chart's built-in `Watchdog` alert always fires **on purpose**: it proves the alert pipeline works.

**Notifications (e-mail):** the whole Alertmanager configuration, including the SMTP app password,
lives only in the Kubernetes Secret `alertmanager-churn-email`, never in Git.

1. `powershell -File infra/aws/set-alert-email.ps1` asks for the receiving address, the sending
   account and its app password (hidden prompt). It fills `monitoring/alertmanager/alertmanager-email.template.yaml`
   in memory and sends the Secret to the cluster through standard input, with no file on disk.
2. `powershell -File infra/aws/install-monitoring.ps1` finds the Secret and adds
   `helm/monitoring-values-email.yaml` (`useExistingSecret` + `configSecret`). Alertmanager reloads
   its configuration without a restart.

Routing: every alert goes to e-mail (one e-mail per alert type and namespace, a reminder every 12 h,
and a "resolved" e-mail), except `Watchdog` and `InfoInhibitor`, which go to `null`.

Tested on the local Docker Desktop cluster with dummy values (1 December 2026): `amtool check-config`
SUCCESS; Alertmanager loaded the Secret, and its API shows the password as `<secret>`; a test alert
was routed to the `email` receiver and Alertmanager tried to send it (it failed only because the dummy
mail server did not exist). Delivery to a real inbox can only be checked with real credentials.

Send a test alert (with the Alertmanager tunnel open):

```powershell
Invoke-RestMethod -Method Post http://localhost:9093/api/v2/alerts -ContentType "application/json" -Body '[{"labels":{"alertname":"EmailTest","severity":"warning","namespace":"churn-platform"},"annotations":{"summary":"Test e-mail from the churn platform"}}]'
```

Without the Secret, Alertmanager uses the chart default (receiver `null`): alerts are then visible only
in the Alertmanager UI, in Prometheus (Alerts tab) and in Grafana.

## Drift vs degradation

- **Drift** (`churn_feature_drift_psi`): the inputs look different from the training data.
  It is computed per pod over the last 1,000 **distinct** scored customers (scoring the same customer
  again adds nothing); dashboards use the maximum over pods. The window lives in memory, so it starts
  empty after a pod restart.
- **Degradation** (`churn_model_live_metric`): measured only from real outcomes via
  `POST /api/monitoring/outcomes`.
- Drift should trigger an outcome check, not automatic retraining.

## Useful PromQL

| Question | PromQL |
|---|---|
| Requests per second | `sum(rate(http_requests_total{namespace="churn-platform"}[1m]))` |
| p95 latency | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{namespace="churn-platform"}[5m])))` |
| Error rate | `sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))` |
| Predictions by risk (1h) | `sum by (risk_level) (increase(churn_predictions_total[1h]))` |
| Most drifted features | `topk(5, max by (feature) (churn_feature_drift_psi))` |
| Active model | `churn_model_info` |
| Backend replicas | `kube_horizontalpodautoscaler_status_current_replicas{namespace="churn-platform"}` |

## Troubleshooting (found during setup)

| Problem | Cause | Fix |
|---|---|---|
| node-exporter `CrashLoopBackOff`: "path / is mounted on / but it is not a shared or slave mount" | Docker Desktop's root filesystem is not shared | `helm/monitoring-values-local.yaml` turns off `hostRootFsMount` |
| `TargetDown` / etcd / scheduler alerts | Control plane cannot be scraped (EKS and Docker Desktop) | `monitoring-values.yaml` disables those scrapes |
| Helm release stuck in `pending-install` | Interrupted install | `helm uninstall monitoring -n monitoring`, then install again |
| Chart download "connection forcibly closed" | Network dropped the download | Retry, or `helm pull` and install from the `.tgz` |
| Pod network panel empty locally | Docker Desktop kubelet exposes no per-pod network metrics | Node traffic is shown instead |
