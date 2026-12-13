$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
function New-NexoRandom([int]$Size) {
  $Bytes = New-Object byte[] $Size
  $Random = [Security.Cryptography.RandomNumberGenerator]::Create()
  $Random.GetBytes($Bytes)
  $Random.Dispose()
  return [Convert]::ToBase64String($Bytes).Replace('+','-').Replace('/','_')
}
if (!(Test-Path .env)) {
  $Data = (Get-Content .env.example -Raw).Replace('POSTGRES_PASSWORD=',"POSTGRES_PASSWORD=$(New-NexoRandom 30)").Replace('SETUP_TOKEN=',"SETUP_TOKEN=$(New-NexoRandom 24)").Replace('MASTER_KEY=',"MASTER_KEY=$(New-NexoRandom 32)")
  Set-Content -Path .env -Value $Data -Encoding ascii
}
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Fallo de Docker Compose' }
Write-Host 'Abre http://localhost:8080 y usa SETUP_TOKEN del archivo .env'
