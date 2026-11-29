# Start Cursor ACP bridge for Marimo Agents panel (port 3025).
# Leave this process running while you use Agents → Cursor in marimo.
#
# Usage (from AgentCursor):
#   .\scripts\start_cursor_acp.ps1

$ErrorActionPreference = "Stop"

$agent = Get-Command agent -ErrorAction SilentlyContinue
if (-not $agent) {
    Write-Error "Cursor CLI 'agent' not found on PATH. Install Cursor Agent CLI and run: agent login"
}

Write-Host "Cursor CLI: $($agent.Source)"
& agent status

Write-Host ""
Write-Host "Starting ACP WebSocket bridge on port 3025 ..."
Write-Host "In marimo: Settings → Lab → enable Agents → sidebar Agents → Cursor → Connect"
Write-Host "Stop with Ctrl+C"
Write-Host ""

npx --yes stdio-to-ws "cmd /c agent acp" --port 3025
