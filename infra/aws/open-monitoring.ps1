# Opens Grafana and Prometheus on telecom-churn-eks in your browser.
#
# Why a tunnel: the monitoring tools are deliberately NOT public (no load balancer,
# no internet address). "kubectl port-forward" makes a private tunnel from this
# laptop to the cluster, so only you can open them, and it costs nothing extra.
#
# Usage:  powershell -File infra/aws/open-monitoring.ps1
#   Grafana     -> http://localhost:3000  (user admin, password is copied to your clipboard)
#   Prometheus  -> http://localhost:9090
#   Alertmanager-> http://localhost:9093
# Close this window (or press Ctrl+C) to close the tunnels.
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path (Join-Path $PSScriptRoot "..\.."))

powershell -File infra/aws/check-account.ps1
if ($LASTEXITCODE -ne 0) { exit 1 }

# Separate kubeconfig file, so this never touches any other cluster's context.
$kube = Join-Path $HOME ".kube\telecom-churn-eks.yaml"
aws eks update-kubeconfig --name telecom-churn-eks --region eu-north-1 --profile telecom-churn --kubeconfig $kube | Out-Null
$env:KUBECONFIG = $kube

# The Grafana password is random (made by the Helm chart). It goes to the clipboard,
# never to the screen, so it does not end up in screenshots or recordings.
$b64 = kubectl -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}"
Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64)))

# One background tunnel per tool.
$tunnels = @(
    Start-Process kubectl -ArgumentList "-n monitoring port-forward svc/monitoring-grafana 3000:80" -NoNewWindow -PassThru
    Start-Process kubectl -ArgumentList "-n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090" -NoNewWindow -PassThru
    Start-Process kubectl -ArgumentList "-n monitoring port-forward svc/monitoring-kube-prometheus-alertmanager 9093:9093" -NoNewWindow -PassThru
)
Start-Sleep -Seconds 4
Start-Process "http://localhost:3000"
Start-Process "http://localhost:9090/targets"

Write-Output ""
Write-Output "Grafana:      http://localhost:3000   user: admin   password: in your clipboard (Ctrl+V)"
Write-Output "Prometheus:   http://localhost:9090"
Write-Output "Alertmanager: http://localhost:9093"
Write-Output "Dashboards in Grafana: Dashboards -> 'Churn Platform - 1. Kubernetes Infrastructure', '2. Application', '3. ML Model Monitoring'."
Write-Output "Press Ctrl+C to close the tunnels."
try { Wait-Process -Id ($tunnels | ForEach-Object Id) }
finally { $tunnels | Where-Object { -not $_.HasExited } | Stop-Process -Force }
