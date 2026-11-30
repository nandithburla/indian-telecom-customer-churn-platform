# Deploys the current commit to telecom-churn-eks from this computer.
# It does exactly what the CI/CD "deploy" job does (push images to ECR, helm upgrade
# --atomic, verify the model version), for when GitHub deployment is not enabled yet.
#
# Before running: build the images first, tagged with the commit SHA:
#   docker build -f backend/Dockerfile -t churn-backend:<sha> .
#   docker build -t churn-frontend:<sha> ./frontend
# Usage:  powershell -File infra/aws/deploy-from-workstation.ps1 [-Sha <commit the images were built from>]
param([string]$Sha = "")
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root

# 1. Safety: only continue in the Telecom Churn account, as telecom-churn-deployer.
powershell -File infra/aws/check-account.ps1
if ($LASTEXITCODE -ne 0) { exit 1 }

$region   = "eu-north-1"
$cluster  = "telecom-churn-eks"
$awsProfile = "telecom-churn"
$kube     = Join-Path $HOME ".kube\telecom-churn-eks.yaml"   # separate file: other clusters' contexts are never touched
$sha      = if ($Sha) { $Sha } else { (git rev-parse HEAD).Trim() }   # image tag = model version
$account  = (aws sts get-caller-identity --profile $awsProfile --query Account --output text).Trim()
$registry = "$account.dkr.ecr.$region.amazonaws.com"

# 2. Kubeconfig for this cluster only (written to its own file).
aws eks update-kubeconfig --name $cluster --region $region --profile $awsProfile --kubeconfig $kube | Out-Null
$env:KUBECONFIG = $kube

# 3. Log Docker in to ECR (short-lived token) and push both images tagged with the commit SHA.
aws ecr get-login-password --region $region --profile $awsProfile | docker.exe login --username AWS --password-stdin $registry
foreach ($app in "backend", "frontend") {
    docker.exe tag "churn-${app}:$sha" "$registry/churn-${app}:$sha"
    docker.exe push "$registry/churn-${app}:$sha"
    if ($LASTEXITCODE -ne 0) { throw "push failed for churn-$app" }
}

# 4. Helm upgrade. --atomic rolls back automatically if pods do not become healthy.
#    The ServiceMonitor is enabled only when the Prometheus Operator is installed.
kubectl get crd servicemonitors.monitoring.coreos.com 2>$null | Out-Null
$sm = if ($LASTEXITCODE -eq 0) { "true" } else { "false" }
helm upgrade --install churn helm/churn-platform `
    --namespace churn-platform --create-namespace `
    --set backend.image.repository=$registry/churn-backend --set backend.image.tag=$sha `
    --set frontend.image.repository=$registry/churn-frontend --set frontend.image.tag=$sha `
    --set serviceMonitor.enabled=$sm `
    --wait --atomic --timeout 10m
if ($LASTEXITCODE -ne 0) { throw "helm upgrade failed (rolled back)" }

# 5. Verify: the running API must report the model version of this commit.
$info = kubectl -n churn-platform exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/api/model-info').read().decode())"
if ($info -notmatch $sha) { throw "deployed model version does not match $sha" }
Write-Output "Deployed $sha. Frontend URL:"
kubectl -n churn-platform get svc frontend -o jsonpath="{.status.loadBalancer.ingress[0].hostname}"
