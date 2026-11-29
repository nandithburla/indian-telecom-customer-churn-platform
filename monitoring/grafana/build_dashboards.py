"""Generates the three Grafana dashboards as JSON files ("dashboards as code").

Each panel is one short line below: title, type, PromQL query, unit, position.
Run from the project root after changing a panel:
    python monitoring/grafana/build_dashboards.py
"""

import json
from pathlib import Path

OUT = Path(__file__).parent / "dashboards"
DATASOURCE = {"type": "prometheus", "uid": "prometheus"}
NS = 'namespace="churn-platform"'


# One panel. "queries" is a list of (PromQL, legend) pairs.
def panel(pid, title, kind, queries, x, y, w=8, h=8, unit=None, description="", thresholds=None, decimals=None,
          instant=False, min_=None, max_=None):
    defaults = {}
    if unit:
        defaults["unit"] = unit
    if decimals is not None:
        defaults["decimals"] = decimals
    if min_ is not None:
        defaults["min"] = min_
    if max_ is not None:
        defaults["max"] = max_
    if thresholds:
        defaults["thresholds"] = {"mode": "absolute",
                                  "steps": [{"color": c, "value": v} for v, c in thresholds]}
        defaults["color"] = {"mode": "thresholds"}
    item = {
        "id": pid, "title": title, "type": kind, "description": description, "datasource": DATASOURCE,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"refId": chr(65 + i), "expr": q, "legendFormat": legend, "instant": instant or kind in ("stat", "bargauge", "gauge")}
                    for i, (q, legend) in enumerate(queries)],
        "fieldConfig": {"defaults": defaults, "overrides": []},
    }
    if kind in ("stat", "bargauge", "gauge"):
        item["options"] = {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "value",
                           "orientation": "horizontal", "displayMode": "basic", "textMode": "auto"}
    return item


def dashboard(uid, title, description, panels):
    return {"uid": uid, "title": title, "description": description, "tags": ["churn-platform"],
            "timezone": "browser", "schemaVersion": 39, "refresh": "30s",
            "time": {"from": "now-1h", "to": "now"}, "panels": panels}


INFRA = dashboard("churn-infra", "Churn Platform - 1. Kubernetes Infrastructure",
                  "Node and pod health, CPU, memory, network, restarts and HPA scaling.", [
    panel(1, "Nodes ready", "stat", [('sum(kube_node_status_condition{condition="Ready",status="true"})', "")], 0, 0, 4, 4,
          thresholds=[(None, "red"), (1, "green")]),
    panel(2, "Running pods (app)", "stat", [(f'sum(kube_pod_status_phase{{{NS},phase="Running"}})', "")], 4, 0, 4, 4),
    panel(3, "Not-ready pods (app)", "stat", [(f'sum(kube_pod_status_ready{{{NS},condition="false"}}) or vector(0)', "")], 8, 0, 4, 4,
          thresholds=[(None, "green"), (1, "red")]),
    panel(4, "Container restarts (1h)", "stat", [(f"sum(increase(kube_pod_container_status_restarts_total{{{NS}}}[1h])) or vector(0)", "")],
          12, 0, 4, 4, decimals=0, thresholds=[(None, "green"), (3, "orange"), (10, "red")]),
    panel(5, "Backend replicas (HPA)", "stat", [(f"kube_horizontalpodautoscaler_status_current_replicas{{{NS}}}", "")], 16, 0, 4, 4),
    panel(6, "HPA max replicas", "stat", [(f"kube_horizontalpodautoscaler_spec_max_replicas{{{NS}}}", "")], 20, 0, 4, 4),
    panel(7, "Node CPU usage", "timeseries", [('100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))', "{{instance}}")],
          0, 4, 12, 8, unit="percent", min_=0, max_=100),
    panel(8, "Node memory usage", "timeseries", [("100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)", "{{instance}}")],
          12, 4, 12, 8, unit="percent", min_=0, max_=100),
    panel(9, "Pod CPU usage", "timeseries", [(f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{NS},container=""}}[2m]))', "{{pod}}")],
          0, 12, 12, 8, unit="cores", description="Pod-level cAdvisor series (container=\"\"), present on Docker Desktop and EKS."),
    panel(10, "Pod memory (working set)", "timeseries", [(f'sum by (pod) (container_memory_working_set_bytes{{{NS},container=""}})', "{{pod}}")],
          12, 12, 12, 8, unit="bytes"),
    panel(11, "Network traffic", "timeseries", [
        ('sum by (instance) (rate(node_network_receive_bytes_total{device!~"lo|veth.*|docker.*|cni.*|flannel.*"}[2m]))', "node {{instance}} in"),
        ('sum by (instance) (rate(node_network_transmit_bytes_total{device!~"lo|veth.*|docker.*|cni.*|flannel.*"}[2m]))', "node {{instance}} out"),
        (f"sum by (pod) (rate(container_network_receive_bytes_total{{{NS}}}[2m]))", "pod {{pod}} in")],
          0, 20, 12, 8, unit="Bps",
          description="Node traffic from node-exporter. Per-pod traffic appears where the kubelet exposes it (e.g. EKS; not Docker Desktop)."),
    panel(12, "Backend replicas: current vs desired", "timeseries", [
        (f"kube_horizontalpodautoscaler_status_current_replicas{{{NS}}}", "current"),
        (f"kube_horizontalpodautoscaler_status_desired_replicas{{{NS}}}", "desired")], 12, 20, 12, 8, decimals=0),
])

APP = dashboard("churn-app", "Churn Platform - 2. Application",
                "API traffic, latency, errors, availability and endpoint usage.", [
    panel(1, "API availability", "stat", [(f'100 * sum(up{{{NS},service="backend"}}) / count(up{{{NS},service="backend"}})', "")],
          0, 0, 6, 4, unit="percent", thresholds=[(None, "red"), (99, "green")], description="Share of backend pods Prometheus can scrape."),
    panel(2, "Requests per second", "stat", [(f'sum(rate(http_requests_total{{{NS},route!="/metrics"}}[5m]))', "")], 6, 0, 6, 4, unit="reqps", decimals=2),
    panel(3, "Error rate (5xx)", "stat", [(f'100 * (sum(rate(http_requests_total{{{NS},status=~"5.."}}[5m])) or vector(0)) / clamp_min(sum(rate(http_requests_total{{{NS}}}[5m])), 1e-9)', "")],
          12, 0, 6, 4, unit="percent", decimals=2, thresholds=[(None, "green"), (1, "orange"), (5, "red")]),
    panel(4, "p95 latency (all routes)", "stat", [(f'histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{{NS},route!="/metrics"}}[5m])))', "")],
          18, 0, 6, 4, unit="s", decimals=3, thresholds=[(None, "green"), (0.5, "orange"), (1, "red")]),
    panel(5, "Requests per second by route", "timeseries", [(f'sum by (route) (rate(http_requests_total{{{NS},route!="/metrics"}}[2m]))', "{{route}}")],
          0, 4, 12, 9, unit="reqps"),
    panel(6, "p95 latency by route", "timeseries", [(f'histogram_quantile(0.95, sum by (le, route) (rate(http_request_duration_seconds_bucket{{{NS},route!="/metrics"}}[5m])))', "{{route}}")],
          12, 4, 12, 9, unit="s"),
    panel(7, "Responses by status code", "timeseries", [(f'sum by (status) (rate(http_requests_total{{{NS},route!="/metrics"}}[2m]))', "{{status}}")],
          0, 13, 12, 8, unit="reqps"),
    panel(8, "Endpoint usage (last 1h)", "bargauge", [(f'sort_desc(sum by (route) (increase(http_requests_total{{{NS},route!="/metrics"}}[1h])))', "{{route}}")],
          12, 13, 12, 8, decimals=0),
])

ML = dashboard("churn-ml", "Churn Platform - 3. ML Model Monitoring",
               "Predictions, risk mix, model version, data drift (PSI) and model quality on labelled outcomes.", [
    panel(1, "Active model version", "stat", [(f"max by (model_version) (churn_model_info{{{NS}}})", "{{model_version}}")], 0, 0, 6, 4,
          description="From the churn_model_info metric."),
    panel(2, "Predictions (last 1h)", "stat", [(f"sum(increase(churn_predictions_total{{{NS}}}[1h])) or vector(0)", "")], 6, 0, 6, 4, decimals=0),
    panel(3, "Largest feature drift (PSI)", "stat", [(f"max(churn_drift_max_psi{{{NS}}})", "")], 12, 0, 6, 4, decimals=3,
          thresholds=[(None, "green"), (0.1, "orange"), (0.25, "red")],
          description="PSI < 0.10 stable, 0.10-0.25 moderate, > 0.25 significant. Drift does not by itself mean lower accuracy."),
    panel(4, "Revenue at risk scored (last 1h)", "stat", [(f"sum(increase(churn_revenue_at_risk_rupees_total{{{NS}}}[1h])) or vector(0)", "")],
          18, 0, 6, 4, unit="currencyINR", decimals=0),
    panel(5, "Predictions per second by source", "timeseries", [(f"sum by (source) (rate(churn_predictions_total{{{NS}}}[2m]))", "{{source}}")],
          0, 4, 12, 8, unit="reqps"),
    panel(6, "Risk level mix (last 1h)", "bargauge", [(f"sum by (risk_level) (increase(churn_predictions_total{{{NS}}}[1h]))", "{{risk_level}}")],
          12, 4, 12, 8, decimals=0),
    panel(7, "Predictions by operator (last 1h)", "bargauge", [(f"sum by (operator) (increase(churn_predictions_total{{{NS}}}[1h]))", "{{operator}}")],
          0, 12, 8, 9, decimals=0),
    panel(8, "Top circles by predictions (last 1h)", "bargauge", [(f"topk(10, sum by (circle) (increase(churn_predictions_total{{{NS}}}[1h])))", "{{circle}}")],
          8, 12, 8, 9, decimals=0),
    panel(9, "Churn probability distribution (last 1h)", "bargauge", [(f"sum by (le) (increase(churn_probability_bucket{{{NS}}}[1h]))", "<= {{le}}")],
          16, 12, 8, 9, decimals=0, description="Cumulative histogram buckets of predicted probabilities."),
    panel(10, "Feature drift (PSI) - most shifted features", "bargauge", [(f"topk(10, max by (feature) (churn_feature_drift_psi{{{NS}}}))", "{{feature}}")],
          0, 21, 12, 9, decimals=3, thresholds=[(None, "green"), (0.1, "orange"), (0.25, "red")]),
    panel(11, "Model quality: live (labelled outcomes) vs training", "bargauge", [
        (f"max by (metric) (churn_model_live_metric{{{NS},metric=~\"roc_auc|pr_auc|recall|precision\"}})", "live {{metric}}"),
        (f"max by (metric) (churn_model_training_metric{{{NS}}})", "training {{metric}}")],
          12, 21, 12, 9, decimals=3, min_=0, max_=1,
          description="'live' appears only after labelled outcomes are uploaded (POST /api/monitoring/outcomes)."),
])

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, board in [("infrastructure-dashboard.json", INFRA), ("application-dashboard.json", APP), ("ml-dashboard.json", ML)]:
        (OUT / name).write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {name}: {len(board['panels'])} panels")
