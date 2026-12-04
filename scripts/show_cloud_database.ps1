# Local read-only SQL viewer for the separate W3 PostgreSQL. Never prints a password.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$parkingDbVars = railway variable list --project 3e8a6462-be7b-4b99-a132-ea063cfbe6e7 --environment production --service c10ce63a-c51f-4a61-862d-3814b17de781 --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Railway authentication or W3 database access failed' }
$parkingDbUser = [uri]::EscapeDataString($parkingDbVars.PGUSER)
$parkingDbPassword = [uri]::EscapeDataString($parkingDbVars.PGPASSWORD)
$env:DATABASE_URL = "postgresql://${parkingDbUser}:${parkingDbPassword}@autorack.proxy.rlwy.net:18069/$($parkingDbVars.PGDATABASE)?sslmode=require"
Write-Host 'Read-only W3 SQL viewer: http://127.0.0.1:5002/tables (Ctrl+C to stop)'
& .\.venv\Scripts\python.exe scripts\sql_evidence.py
