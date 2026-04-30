@echo off
REM Quick activation and GUI launcher for German Meter Analyzer
REM Save this file as: run_gui.bat
REM Then double-click it to start the GUI

echo.
echo ================================
echo German Meter Analyzer - GUI
echo ================================
echo.

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Check if activation was successful
if errorlevel 1 (
    echo Error: Could not activate virtual environment
    echo Make sure you have run setup.ps1 first
    pause
    exit /b 1
)

echo Virtual environment activated ✓
echo.
echo Starting Streamlit GUI...
echo Opening http://localhost:8501 in your browser...
echo.
echo Press Ctrl+C to stop the server
echo.

REM Start Streamlit
streamlit run app.py

pause
