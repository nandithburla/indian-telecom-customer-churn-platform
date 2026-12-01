# Creates (or updates) the Kubernetes Secret that gives Alertmanager an e-mail receiver.
#
# Why a script: the SMTP app password must never be typed into a chat, a file in this public
# repository, or a command line (command lines can be seen by other programs). The script asks
# for it with a hidden prompt, fills monitoring/alertmanager/alertmanager-email.template.yaml
# in memory, and sends the Secret to the cluster through standard input. Nothing is saved to disk.
#
# It ONLY creates the Secret. Alertmanager starts using it after the monitoring release is
# upgraded with helm/monitoring-values-email.yaml (install-monitoring.ps1 does that).
#
# Usage (EKS, the default):  powershell -File infra/aws/set-alert-email.ps1
# Local test cluster:        powershell -File infra/aws/set-alert-email.ps1 -KubeContext docker-desktop
param(
    [string]$To = "",                          # who receives the alerts
    [string]$From = "",                        # sending account, also the SMTP user name
    [string]$SmtpHost = "smtp.gmail.com:587",  # host:port of the mail server (STARTTLS)
    [string]$KubeContext = ""                  # empty = telecom-churn-eks (own kubeconfig file)
)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path (Join-Path $PSScriptRoot "..\.."))

# Target cluster. For EKS: account check first, and a separate kubeconfig file so no other
# project's cluster can be selected by mistake.
if ($KubeContext -eq "") {
    powershell -File infra/aws/check-account.ps1
    if ($LASTEXITCODE -ne 0) { exit 1 }
    $kube = Join-Path $HOME ".kube\telecom-churn-eks.yaml"
    aws eks update-kubeconfig --name telecom-churn-eks --region eu-north-1 --profile telecom-churn --kubeconfig $kube | Out-Null
    $kubectlArgs = @("--kubeconfig", $kube)
} else {
    $kubectlArgs = @("--context", $KubeContext)
}

if ($To -eq "") { $To = Read-Host "E-mail address that should RECEIVE the alerts" }
if ($From -eq "") { $From = Read-Host "E-mail account that SENDS the alerts (SMTP user, e.g. your Gmail)" }
$secure = Read-Host "App password for $From (hidden; for Gmail: an App Password, not your normal password)" -AsSecureString

# Turns the hidden password into plain text only in memory, for the moment it is needed.
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    if ($password.Length -eq 0) { throw "Empty password. Nothing was changed." }

    # Fills the template. Single quotes inside a YAML single-quoted string are written twice.
    $config = Get-Content monitoring/alertmanager/alertmanager-email.template.yaml -Raw
    $values = @{ "__TO__" = $To; "__FROM__" = $From; "__SMTP_HOST__" = $SmtpHost; "__PASSWORD__" = $password }
    foreach ($key in $values.Keys) { $config = $config.Replace($key, $values[$key].Replace("'", "''")) }
    Remove-Variable values
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($config))

    # Secret manifest sent to kubectl through standard input ("-f -"): never written to a file.
    $manifest = @"
apiVersion: v1
kind: Secret
metadata:
  name: alertmanager-churn-email
  namespace: monitoring
  labels:
    app.kubernetes.io/part-of: telecom-churn
type: Opaque
data:
  alertmanager.yaml: $encoded
"@
    $manifest | kubectl @kubectlArgs apply -f -
    if ($LASTEXITCODE -ne 0) { throw "kubectl could not create the Secret." }
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    Remove-Variable password, config, encoded, manifest -ErrorAction SilentlyContinue
}

Write-Output ""
Write-Output "Secret alertmanager-churn-email saved in namespace monitoring."
Write-Output "Next step (changes the running monitoring release, needs approval):"
Write-Output "  powershell -File infra/aws/install-monitoring.ps1"
