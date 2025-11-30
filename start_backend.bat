@echo off
echo Starting Illegal Mining Detection Backend Server...
cd /d %~dp0
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
pause

