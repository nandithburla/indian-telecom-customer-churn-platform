# Safety check run BEFORE every AWS command for the Telecom Churn project.
# Stops with an error unless the "telecom-churn" profile is signed in to the project account
# as the telecom-churn-deployer user. Prints no secrets.
#
# The expected account ID is read from infra/aws/local/values.json (git-ignored, so the
# account ID is not published) or from the environment variable TELECOM_CHURN_ACCOUNT_ID.
#
# Usage:  powershell -File infra/aws/check-account.ps1
param(
    [string]$Profile = "telecom-churn",
    [string]$ExpectedAccount = $env:TELECOM_CHURN_ACCOUNT_ID,
    [string]$ExpectedUser = "telecom-churn-deployer"
)

if (-not $ExpectedAccount) {
    $valuesFile = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "local\values.json"
    if (Test-Path $valuesFile) { $ExpectedAccount = (Get-Content $valuesFile -Raw | ConvertFrom-Json).ACCOUNT_ID }
}
if (-not $ExpectedAccount) {
    Write-Error "Expected account ID unknown: set TELECOM_CHURN_ACCOUNT_ID or create infra/aws/local/values.json."
    exit 1
}

$raw = aws sts get-caller-identity --profile $Profile --output json 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Profile '$Profile' is not signed in: $raw"
    exit 1
}
$identity = $raw | ConvertFrom-Json
$expectedArn = "arn:aws:iam::${ExpectedAccount}:user/$ExpectedUser"

if ($identity.Account -ne $ExpectedAccount) {
    Write-Error "WRONG ACCOUNT: profile '$Profile' is account $($identity.Account), expected $ExpectedAccount. Stopping."
    exit 1
}
if ($identity.Arn -ne $expectedArn) {
    Write-Error "WRONG IDENTITY: $($identity.Arn), expected $expectedArn. Stopping."
    exit 1
}

Write-Output "OK: account $($identity.Account), identity $($identity.Arn), region $(aws configure get region --profile $Profile)"
