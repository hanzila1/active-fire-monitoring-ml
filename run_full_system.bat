@echo off
echo ============================================
echo  Active Fire Monitoring System
echo ============================================
echo.

echo Starting the complete system...
echo.

echo Step 1: Running data pipeline...
cd "d:\ML Projects\active-fire-monitoring-pipeline"
python pipeline.py

echo.
echo Step 2: Starting frontend dashboard...
cd frontend
npm start

echo.
echo ============================================
echo  System Status:
echo  - Pipeline: Complete
echo  - Frontend: Running on http://localhost:3000
echo ============================================