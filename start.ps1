$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv") -or -not (Test-Path "web/node_modules")) {
  npm.cmd run setup
}
npm.cmd run dev

