# Creates ready-to-paste IAM policies with the real account and resource IDs.
# The real IDs live only in infra/aws/local/values.json (git-ignored), so they are
# never committed to the public repository. Output goes to infra/aws/local/ (also git-ignored).
#
# Usage:  powershell -File infra/aws/fill-policies.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$valuesFile = Join-Path $here "local\values.json"
if (-not (Test-Path $valuesFile)) {
    Write-Error "Missing $valuesFile. Create it with the keys ACCOUNT_ID, MANDI_VPC_ID, MANDI_NAT_GATEWAY_ID, MANDI_INSTANCE_ID_1..3, MANDI_TARGET_GROUP_NAME."
    exit 1
}
$values = Get-Content $valuesFile -Raw | ConvertFrom-Json

foreach ($file in Get-ChildItem (Join-Path $here "iam\*.json")) {
    $text = Get-Content $file.FullName -Raw
    foreach ($prop in $values.PSObject.Properties) {
        $text = $text.Replace("<$($prop.Name)>", [string]$prop.Value)
    }
    if ($text -match "<[A-Z_0-9]+>") {
        Write-Error "$($file.Name) still has placeholders: $($Matches[0])"
        exit 1
    }
    $null = $text | ConvertFrom-Json        # stops here if the result is not valid JSON
    $out = Join-Path $here "local\$($file.BaseName).filled.json"
    [IO.File]::WriteAllText($out, $text)
    Write-Output "wrote local\$($file.BaseName).filled.json"
}
