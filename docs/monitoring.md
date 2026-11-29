# Monitoring Setup (Prometheus + Grafana)

## What gets installed

| Component | Installed by | Purpose |
|---|---|---|
| metrics-server | Helm (`helm/metrics-server-values.yaml`) | Gives the HPA live CPU usage |
| Prometheus | Helm (`kube-prometheus-stack`) | Collects and stores metrics |
| Grafana | same chart | Dashboards |
| Alertmanager | same chart | Receives alerts from Prometheus |
| node-exporter, kube-state-metrics | same chart | Node and Kubernetes object metrics |
| ServiceMonitor, alert rules, our dashboard | `kubectl apply -k monitoring/` | Connect Prometheus/Grafana to our app |

## Install (local Docker Desktop cluster)

For EKS, follow [eks-setup.md](eks-setup.md) step 6 instead.

Always pass `--context docker-desktop` / `--kube-context docker-desktop`,
so nothing is applied to a cloud cluster by mistake. Chart versions are pinned,
so every install gets the same, tested version.

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update

# metrics-server (LOCAL values file, skips kubelet TLS checks; not for EKS)
helm --kube-context docker-desktop upgrade --install metrics-server metrics-server/metrics-server \
  --version 3.14.0 -n kube-system -f helm/metrics-server-values.yaml

# Prometheus + Grafana + Alertmanager
# The second values file is LOCAL ONLY: it fixes node-exporter on Docker Desktop.
# On EKS, use only helm/monitoring-values.yaml.
helm --kube-context docker-desktop upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 94.2.2 -n monitoring --create-namespace \
  -f helm/monitoring-values.yaml -f helm/monitoring-values-local.yaml --wait --timeout 12m

# Our ServiceMonitor, alert rules and dashboard
kubectl --context docker-desktop apply -k monitoring/
```

## Open Grafana

```bash
kubectl --context docker-desktop -n monitoring port-forward svc/monitoring-grafana 3001:80
```

Open http://localhost:3001 and log in as `admin`. The password is randomly generated
and stored in a Kubernetes Secret. Read it with:

```powershell
$p = kubectl --context docker-desktop -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p))
```

Our dashboard is **Churn Platform - Application and Model**. The chart also adds ready-made
Kubernetes dashboards (nodes, pods, CPU and memory). We use those for infrastructure monitoring.

## Open Prometheus

```bash
kubectl --context docker-desktop -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9091:9090
```

Open http://localhost:9091 → Status → Targets. `churn-platform/backend` should be **UP**.

## Useful PromQL queries

| Question | PromQL |
|---|---|
| Requests per second | `sum(rate(http_requests_total{namespace="churn-platform"}[1m]))` |
| p95 latency | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` |
| Error rate | `sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))` |
| Predictions by risk | `sum by (risk_level) (increase(churn_predictions_total[1h]))` |
| Active model version | `churn_model_info` |
| Backend replicas | `kube_horizontalpodautoscaler_status_current_replicas{namespace="churn-platform"}` |

## Alerts defined (`monitoring/prometheus/alert-rules.yaml`)

| Alert | Fires when |
|---|---|
| ChurnApiDown | No backend pod reachable for 2 minutes |
| ChurnApiHighErrorRate | More than 5% of requests fail (5xx) for 5 minutes |
| ChurnApiSlowResponses | p95 latency above 1 second for 5 minutes |
| ChurnPodRestarting | A pod restarts more than 3 times in 15 minutes |

Notification channels (email or Slack) for Alertmanager are configured in Stage 3.

## Troubleshooting notes (found during setup)

| Problem | Cause | Fix |
|---|---|---|
| node-exporter `CrashLoopBackOff`: "path / is mounted on / but it is not a shared or slave mount" | Docker Desktop's root filesystem is not a shared mount | `helm/monitoring-values-local.yaml` turns off `hostRootFsMount` (local only) |
| Helm release stuck in `pending-install` | The install was interrupted | `helm uninstall monitoring -n monitoring`, then install again |
| Chart download "connection forcibly closed" | Network dropped the GitHub download | Retry. `helm pull` first and install from the `.tgz` file |
| `TargetDown` / `etcdMembersDown` / `KubeSchedulerInstanceUnreachable` alerts firing | Prometheus tried to scrape control-plane parts it cannot reach (on Docker Desktop and EKS) | `monitoring-values.yaml` turns off `kubeEtcd`, `kubeScheduler`, `kubeControllerManager` and `kubeProxy` |
| `Watchdog` alert always firing | This is intentional. It proves the alerting pipeline works | Nothing to fix |
