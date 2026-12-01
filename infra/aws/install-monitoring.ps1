# Installs metrics-server (needed by the HPA) and Prometheus + Grafana + Alertmanager
# on telecom-churn-eks. Run once after the cluster is created.
# Usage:  powershell -File infra/aws/install-monitoring.ps1
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path (Join-Path $PSScriptRoot "..\.."))

powershell -File infra/aws/check-account.ps1
if ($LASTEXITCODE -ne 0) { exit 1 }

$kube = Join-Path $HOME ".kube\telecom-churn-eks.yaml"
aws eks update-kubeconfig --name telecom-churn-eks --region eu-north-1 --profile telecom-churn --kubeconfig $kube | Out-Null
$env:KUBECONFIG = $kube

helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ --force-update | Out-Null
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update | Out-Null

# metrics-server WITHOUT the local values file: EKS kubelet certificates are valid.
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 -n kube-system --wait

# Use ONLY monitoring-values.yaml (the -local file is for Docker Desktop).
# If the e-mail Secret exists (made by set-alert-email.ps1), Alertmanager also gets its
# e-mail receiver from it. Without the Secret, the chart's default config is used.
$valueFiles = @("-f", "helm/monitoring-values.yaml")
# --ignore-not-found prints nothing (and no error) when the Secret does not exist.
$emailSecret = kubectl -n monitoring get secret alertmanager-churn-email --ignore-not-found -o name
if ($emailSecret) {
    $valueFiles += @("-f", "helm/monitoring-values-email.yaml")
    Write-Output "E-mail Secret found: Alertmanager will send alert e-mails."
}
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack `
    --version 94.2.2 -n monitoring --create-namespace `
    @valueFiles --wait --timeout 12m
Write-Output "Monitoring installed. After the app is deployed, run: kubectl apply -k monitoring/"
