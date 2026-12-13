$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/../agent"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path agent.json)) {
  Copy-Item example.json agent.json
  Write-Host 'Configura url en agent/agent.json y ejecuta el script otra vez.'
  exit
}
.\.venv\Scripts\python.exe main.py
