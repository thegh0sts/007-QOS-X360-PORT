@echo off
rem Xenia Web Services for 007: Quantum of Solace's Xbox LIVE, on Windows without Docker
rem (docs\xbox-live-server.md). Installs Node.js, MongoDB (as a Windows service) and Git with winget,
rem downloads AdrianCassar's Xenia-WebServices (MIT) at a tested version and the title storage
rem archive into a "xenia-ws" folder beside this script, builds it, and opens port 36000 in the
rem firewall. Run it once (from an administrator Command Prompt for the firewall rule); then start.bat.
setlocal
set "HERE=%~dp0"
set "APP=%HERE%xenia-ws"
set "VERSION=f256139"

echo === 1/4 Node.js, MongoDB and Git
winget install --silent --accept-source-agreements --accept-package-agreements OpenJS.NodeJS.LTS
winget install --silent --accept-source-agreements --accept-package-agreements MongoDB.Server
winget install --silent --accept-source-agreements --accept-package-agreements Git.Git
rem winget changes PATH for new windows only: add the usual folders for this one.
set "PATH=%PATH%;%ProgramFiles%\nodejs;%ProgramFiles%\Git\cmd"
where node >nul 2>nul || (echo Node.js isn't on PATH yet: open a new Command Prompt and run setup.bat again. & exit /b 1)
where git >nul 2>nul || (echo Git isn't on PATH yet: open a new Command Prompt and run setup.bat again. & exit /b 1)

echo === 2/4 The server and the title storage archive
if not exist "%APP%\.git" git clone https://github.com/AdrianCassar/Xenia-WebServices "%APP%" || exit /b 1
git -C "%APP%" fetch -q origin || exit /b 1
git -C "%APP%" -c advice.detachedHead=false checkout -q %VERSION% || exit /b 1
if not exist "%APP%\src\xstorage\title\.git" git clone --depth 1 https://github.com/AdrianCassar/TitleManagedStorageArchiveXbox360 "%APP%\src\xstorage\title" || exit /b 1

echo === 3/4 Building the server
pushd "%APP%"
call npm ci || (popd & exit /b 1)
call npm run build || (popd & exit /b 1)
popd

echo === 4/4 Firewall: port 36000 for other PCs
netsh advfirewall firewall show rule name="Xenia Web Services" >nul 2>nul
if not errorlevel 1 goto firewall_done
netsh advfirewall firewall add rule name="Xenia Web Services" dir=in action=allow protocol=TCP localport=36000 >nul 2>nul
if errorlevel 1 (
  echo Couldn't add the firewall rule: run setup.bat from an administrator Command Prompt,
  echo or allow TCP port 36000 in Windows Firewall yourself.
) else (
  echo Port 36000 opened.
)
:firewall_done
echo.
echo Done. Start the server with start.bat.
