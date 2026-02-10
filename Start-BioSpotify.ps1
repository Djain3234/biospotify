# BioSpotify Launcher
Write-Host "============================================" -ForegroundColor Green
Write-Host "   BioSpotify - Plant Music Visualizer" -ForegroundColor Green  
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

# Kill any existing Python processes that might be using the ports
Write-Host "Closing any existing sessions..." -ForegroundColor Yellow
Get-Process -Name python -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Set-Location "C:\Users\DC\Desktop\BioSpotify"

# Start HTTP Server in background
Write-Host "Starting HTTP Server on port 8080..." -ForegroundColor Yellow
$httpJob = Start-Process python -ArgumentList "-m", "http.server", "8080" -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 2


# Open Chrome browser if available, otherwise use default
Write-Host "Opening browser..." -ForegroundColor Yellow
$chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"
if (Test-Path $chromePath) {
	Start-Process $chromePath "http://localhost:8080/meditation_visualizer.html"
} else {
	Start-Process "http://localhost:8080/meditation_visualizer.html"
}

Start-Sleep -Seconds 1

# Start bridge
Write-Host ""
Write-Host "Starting WebSocket Bridge..." -ForegroundColor Yellow
Write-Host "(Press Ctrl+C to stop)" -ForegroundColor Cyan
Write-Host ""

python visualizer_bridge.py

# Cleanup when bridge stops
Stop-Process -Id $httpJob.Id -ErrorAction SilentlyContinue
