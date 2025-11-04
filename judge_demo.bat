@echo off
echo 🎯 NETRA Q Judge Demo Setup
echo ===========================
echo.
echo This will start the complete real-time demo for judges:
echo 1. Web dashboard (http://localhost:5000)
echo 2. Real-time alert generator
echo.
echo Press any key to start the dashboard...
pause >nul

echo 🌐 Starting dashboard...
start "NETRA Q Dashboard" python src/dashboard/app.py

echo.
echo ⏳ Waiting 5 seconds for dashboard to start...
timeout /t 5 /nobreak >nul

echo 🌍 Opening dashboard in browser...
start http://localhost:5000

echo.
echo 🚨 Starting real-time alert generator...
echo Press Ctrl+C in the alert window to stop sending alerts
echo.
python realtime_demo.py