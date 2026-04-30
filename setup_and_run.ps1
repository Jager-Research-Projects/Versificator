# Quick setup and GUI launcher for German Meter Analyzer (PowerShell)
# Save this file as: setup_and_run.ps1
# Then run: powershell -ExecutionPolicy Bypass -File setup_and_run.ps1

Write-Host ""
Write-Host "================================" -ForegroundColor Cyan
Write-Host "German Meter Analyzer - Setup" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Check if venv exists
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Could not create virtual environment" -ForegroundColor Red
        exit 1
    }
}

# Activate venv
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& ".venv\Scripts\Activate.ps1"

if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Could not activate virtual environment" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Virtual environment activated" -ForegroundColor Green

# Check if dependencies installed
$requirements_hash = (Get-FileHash requirements.txt).Hash
$marker_file = ".venv\.requirements_installed"

if ((Test-Path $marker_file) -and ((Get-Content $marker_file) -eq $requirements_hash)) {
    Write-Host "✓ Dependencies already installed" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "Installing dependencies..." -ForegroundColor Yellow
    pip install -U pip setuptools wheel
    pip install -r requirements.txt
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Installing spaCy German model..." -ForegroundColor Yellow
        python -m spacy download de_core_news_sm
        
        Write-Host "Installing package in editable mode..." -ForegroundColor Yellow
        pip install -e .
        
        $requirements_hash | Out-File $marker_file
        Write-Host "✓ All dependencies installed" -ForegroundColor Green
    } else {
        Write-Host "✗ Error installing dependencies" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "Starting Streamlit GUI..." -ForegroundColor Cyan
Write-Host "Opening http://localhost:8501" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Start Streamlit
streamlit run app.py
