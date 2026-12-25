@echo off
rem Builds QuantumOfSolace.exe (launcher + installer) from qos_launcher.py and the project files.
rem Run from this folder (installer\) in any terminal with Python on PATH.
rem
rem   build_installer.bat [SDK folder]
rem
rem The SDK folder is a ReXGlue SDK install made by ..\tools\build_native.bat (our SDK patches and
rem Skullburglar's native Vulkan renderer with this project's patches, native-plugin\patches). It's
rem zipped into the exe, so the installer needs no SDK download. Default:
rem <QOS_SDK_WORK, else C:\rexglue-src-007>\rexglue-sdk\out\install\win-amd64 if it exists (007's own SDK folder; the Bourne
rem and Eat Lead ports build theirs in C:\rexglue-src). SDK_ZIP (environment) names a ready-made bundle zip
rem to use instead (GitHub's build, ..\.github\workflows\launcher.yml, takes it from the "sdk" release).
setlocal
cd /d "%~dp0"

set "SDK_FOLDER=%~1"
set "SDK_WORK=%QOS_SDK_WORK%"
if "%SDK_WORK%"=="" set "SDK_WORK=C:\rexglue-src-007"
if "%SDK_FOLDER%"=="" if exist "%SDK_WORK%\rexglue-sdk\out\install\win-amd64\lib\cmake\rexglue" set "SDK_FOLDER=%SDK_WORK%\rexglue-sdk\out\install\win-amd64"
rem Name of the bundled SDK: bump the suffix whenever the SDK or the native renderer's patches change,
rem so existing installs replace their SDK on the next install.
set "SDK_BUNDLE=rexglue-sdk-0.10.1-qos33-win-amd64.zip"

if not defined SDK_ZIP if not exist "%SDK_FOLDER%\bin\rexgpu-native*.dll" if not exist "%SDK_FOLDER%\lib\rexgpu-native*.dll" (
  echo Note: no rexgpu-native DLL found in "%SDK_FOLDER%". Quantum of Solace needs the native renderer:
  echo build the SDK with ..\tools\build_native.bat first.
)

echo Collecting project files into payload\project ...
if exist payload rmdir /s /q payload
mkdir payload\project\src payload\project\generated
for %%F in (qos_manifest.toml default_functions.toml default_functions_scan.toml CMakeLists.txt CMakePresets.json) do copy /y "..\%%F" payload\project\ >nul || goto :missing
copy /y ..\src\*.* payload\project\src\ >nul || goto :missing
copy /y ..\generated\rexglue.cmake payload\project\generated\ >nul || goto :missing
rem Read by the native renderer from beside qos.exe (the game's build copies them there): the menu hint
rem pictures, the PlayStation button pictures and their texture list, and the shader refs; thirdparty\ (miniz, built
rem into qos.exe); cmake\ and editions\ (the game's editions: the build picks one from default.xex, both programs).
for %%D in (hints prompts pipelines thirdparty cmake editions) do (
  mkdir payload\project\%%D
  xcopy /e /i /q /y ..\%%D payload\project\%%D >nul || goto :missing
)
rem Multiplayer (mp\: default_mp.xex, built as qosmp.exe beside single player's build; it uses ..\src's crash
rem handler and ..\prompts, ..\pipelines).
mkdir payload\project\mp\src payload\project\mp\generated
for %%F in (qosmp_manifest.toml mp_functions.toml mp_functions_scan.toml CMakeLists.txt CMakePresets.json) do copy /y "..\mp\%%F" payload\project\mp\ >nul || goto :missing
copy /y ..\mp\src\*.* payload\project\mp\src\ >nul || goto :missing
copy /y ..\mp\generated\rexglue.cmake payload\project\mp\generated\ >nul || goto :missing
rem Codegen writes these two anew when the game is built in this folder, without the line of ours that has it take another
rem edition's manifest: the Italian disc's multiplayer didn't build then (25 Dec). The committed ones instead.
for %%F in (generated/rexglue.cmake mp/generated/rexglue.cmake) do call :committed %%F || goto :fail
mkdir payload\licenses
copy /y ..\licenses\*.txt payload\licenses\ >nul || goto :missing

rem A ready-made SDK bundle (SDK_ZIP: the path of a zip named like SDK_BUNDLE, as GitHub's build downloads
rem from the "sdk" release) is used as it is instead of zipping an SDK folder.
if defined SDK_ZIP (
  if not exist "%SDK_ZIP%" (
    echo SDK_ZIP "%SDK_ZIP%" doesn't exist.
    exit /b 1
  )
  echo Using the SDK bundle %SDK_ZIP%
  mkdir payload\sdk
  copy /y "%SDK_ZIP%" "payload\sdk\%SDK_BUNDLE%" >nul || goto :fail
  goto :pyinstaller
)
if "%SDK_FOLDER%"=="" (
  echo No SDK folder: the installer would download the stock ReXGlue SDK, which has no native renderer.
  echo Build the SDK with ..\tools\build_native.bat first.
  exit /b 1
)
if not exist "%SDK_FOLDER%\lib\cmake\rexglue" (
  echo "%SDK_FOLDER%" doesn't look like a ReXGlue SDK install.
  exit /b 1
)
echo Packing the SDK from %SDK_FOLDER% ...
mkdir payload\sdk
python -c "import os,sys,zipfile; src=sys.argv[1]; z=zipfile.ZipFile(sys.argv[2],'w',zipfile.ZIP_DEFLATED); [z.write(os.path.join(d,f), os.path.relpath(os.path.join(d,f),src)) for d,_,fs in os.walk(src) if not os.path.relpath(d,src).replace(os.sep,'/').startswith('share/vulkan') for f in fs]; z.close()" "%SDK_FOLDER%" "payload\sdk\%SDK_BUNDLE%" || goto :fail

:pyinstaller
echo Installing PyInstaller (first time only) ...
python -m pip install --upgrade pyinstaller || goto :fail

echo Building the installer ...
python -m PyInstaller --noconfirm --onefile --windowed --name QuantumOfSolace --icon icon.ico --add-data "payload;payload" --add-data "icon.ico;." qos_launcher.py || goto :fail

echo.
echo Done: %~dp0dist\QuantumOfSolace.exe
exit /b 0

:missing
echo A project file is missing. Run this from the installer folder inside the project.
exit /b 1
:fail
echo Build failed, see the messages above.
exit /b 1

:committed
set "PACKED=payload\project\%~1"
set "PACKED=%PACKED:/=\%"
findstr /c:"QOS_CODEGEN_MANIFEST" "%PACKED%" >nul && exit /b 0
echo %~1 was written anew by codegen: packing the committed one.
git -C .. show "HEAD:%~1" > "%PACKED%"
findstr /c:"QOS_CODEGEN_MANIFEST" "%PACKED%" >nul && exit /b 0
echo Couldn't get it from git. Run: git restore %~1
exit /b 1
