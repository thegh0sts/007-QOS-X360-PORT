@echo off
rem Starts Xenia Web Services (set up by setup.bat) on port 36000. Leave the window open while
rem playing; close it to stop the server. Players put this PC's address and :36000 in the
rem launcher's Multiplayer tab, "Xbox LIVE server".
setlocal
set "APP=%~dp0xenia-ws"
if not exist "%APP%\dist\main.js" (echo The server isn't built yet: run setup.bat first. & exit /b 1)
rem A Command Prompt opened before setup.bat installed Node.js doesn't have it on PATH yet.
set "PATH=%PATH%;%ProgramFiles%\nodejs"
where node >nul 2>nul || (echo Node.js isn't installed: run setup.bat first. & exit /b 1)
set "API_PORT=36000"
set "MONGO_URI=mongodb://127.0.0.1:27017/"
set "SWAGGER_API=true"
set "nginx=false"
set "xstorage=true"
cd /d "%APP%"
node dist\main
