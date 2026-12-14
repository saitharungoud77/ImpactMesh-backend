# Updates the backend on the EC2 instance to the latest commit on GitHub (main), the same steps the old
# GitHub workflow ran: upload knowledge + context docs, then git pull and update.sh on the instance through SSM.
# Push your commit first, then run from backend\terraform:   .\backend-deploy.ps1
param([string]$Region = "ap-south-1", [string]$Branch = "main")
$ErrorActionPreference = "Stop"
$env:AWS_PAGER = ""
function Check($step) { if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE)" } }

Push-Location $PSScriptRoot
try {
  $bucket = terraform output -raw docs_bucket; Check "terraform output docs_bucket"
  $id = terraform output -raw instance_id; Check "terraform output instance_id"

  aws s3 sync ..\knowledge "s3://$bucket/knowledge/" --delete --region $Region; Check "upload knowledge"
  aws s3 sync ..\context "s3://$bucket/context/" --delete --exclude "*" --include "*.md" --region $Region
  Check "upload context"

  # SSM runs as root with no HOME, so set it and pass safe.directory to each git call.
  $git = "git -c safe.directory=/opt/impactmesh/backend"
  $cmd = "export HOME=/root && cd /opt/impactmesh/backend && $git fetch --depth 1 origin $Branch && " +
         "$git reset --hard FETCH_HEAD && bash terraform/update.sh $bucket $Region"
  $params = @{ commands = @($cmd); executionTimeout = @("1800") } | ConvertTo-Json -Compress
  $file = Join-Path $env:TEMP "impactmesh-ssm.json"
  [System.IO.File]::WriteAllText($file, $params)
  $cid = aws ssm send-command --instance-ids $id --document-name AWS-RunShellScript `
    --parameters "file://$file" --region $Region --query Command.CommandId --output text
  Check "ssm send-command"
  Write-Host "Updating the backend on the instance ($cid)..."

  $tries = 0
  do {
    Start-Sleep -Seconds 10
    $tries++
    try {
      $status = aws ssm get-command-invocation --command-id $cid --instance-id $id --region $Region `
        --query Status --output text
    } catch { $status = "Pending" }   # the result can take a few seconds to appear
  } while ($tries -lt 180 -and $status -in @("Pending", "InProgress", "Delayed", $null, ""))

  if ($status -ne "Success") {
    aws ssm get-command-invocation --command-id $cid --instance-id $id --region $Region `
      --query StandardErrorContent --output text
    throw "Backend update ended with status $status"
  }
  Write-Host "Backend updated to the latest $Branch."
} finally { Pop-Location }
