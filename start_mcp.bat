@echo off
cd /d "%~dp0"
set CODEPILOT_MCP_TRANSPORT=streamable-http
set CODEPILOT_MCP_PORT=8001
python mcp_server.py
