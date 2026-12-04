@echo off
cd /d "%~dp0backend"
echo ============================================
echo  CodePilot AI Coding Assistant
echo  Starting server on http://127.0.0.1:8000
echo  Phone: http://192.168.1.17:8000  (or your current Wi-Fi IP)
echo  Password: see backend\.env
echo ============================================
echo.
echo Starting MCP bridge on http://127.0.0.1:8001/mcp ...
start "CodePilot MCP" /B "%~dp0start_mcp.bat"
python -m uvicorn app:app --host 0.0.0.0 --port 8000
echo.
echo Server stopped. Press any key to close.
pause
