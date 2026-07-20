# Builds the ProjectPilot AI Lambda deployment package (dist\projectpilot-ai-lambda.zip).
#
# Run from Windows even though the target is AWS Lambda's Linux runtime: pip
# downloads prebuilt manylinux wheels for compiled deps (pydantic-core) via
# --platform/--only-binary, so no Docker or Linux box is required.

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path "$PSScriptRoot\.."
$buildDir = Join-Path $repoRoot "build\lambda_package"
$distDir = Join-Path $repoRoot "dist"
$zipPath = Join-Path $distDir "projectpilot-ai-lambda.zip"

if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir }
New-Item -ItemType Directory -Force -Path $buildDir | Out-Null
New-Item -ItemType Directory -Force -Path $distDir | Out-Null

Write-Host "Installing Lambda dependencies (linux/x86_64 wheels) into $buildDir ..."
python -m pip install `
    -r "$repoRoot\backend\requirements-lambda.txt" `
    --target $buildDir `
    --platform manylinux2014_x86_64 `
    --python-version 3.11 `
    --implementation cp `
    --only-binary=:all: `
    --upgrade
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Write-Host "Copying application code..."
Copy-Item -Recurse -Force "$repoRoot\backend" -Destination $buildDir
Copy-Item -Recurse -Force "$repoRoot\lambda" -Destination $buildDir

Write-Host "Stripping caches and non-runtime files..."
Get-ChildItem -Path $buildDir -Recurse -Directory -Filter "__pycache__" |
    Remove-Item -Recurse -Force
Remove-Item -Force "$buildDir\backend\Dockerfile" -ErrorAction SilentlyContinue
Remove-Item -Force "$buildDir\backend\requirements*.txt" -ErrorAction SilentlyContinue

if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
Write-Host "Zipping package to $zipPath ..."
Compress-Archive -Path "$buildDir\*" -DestinationPath $zipPath -CompressionLevel Optimal

$sizeMb = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
Write-Host "Done: $zipPath ($sizeMb MB)"
if ($sizeMb -gt 45) {
    Write-Warning "Package exceeds Lambda's 50MB direct-upload limit's safety margin -- consider uploading via S3 instead (aws lambda update-function-code --s3-bucket ... --s3-key ...)."
}
