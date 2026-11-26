@echo off
REM MediaEyeBrowser build script (MSVC + WebView2 SDK)
setlocal
set VSROOT=D:\VS2022BT
set SDKROOT=D:\AIbrower\webview2\sdk\build\native
set OUT=D:\AIbrower\MediaEyeBrowser
set SQLDIR=D:\AIbrower\MediaEyeBrowser\sqlite\sqlite-amalgamation-3450300

if not exist "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" (
    echo [ERROR] VS Build Tools not found: %VSROOT%
    exit /b 1
)
call "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" x64
if errorlevel 1 exit /b 1

cd /d "%OUT%"
echo [1/4] Compiling resources...
rc /nologo /fo app.res app.rc
if errorlevel 1 exit /b 1

echo [2/4] Compiling C++...
cl /nologo /EHsc /std:c++17 /O2 /MD /utf-8 /DUNICODE /D_UNICODE ^
    /I "%SDKROOT%\include" /I "%SQLDIR%" /DSQLITE_THREADSAFE=1 ^
    main.cpp core.cpp web\capture_js.cpp web\spoof_js.cpp net/alert_api.cpp ^
    "%SQLDIR%\sqlite3.c" app.res ^
    /link "%SDKROOT%\x64\WebView2Loader.dll.lib" /SUBSYSTEM:WINDOWS ^
    /OUT:MediaEyeBrowser.exe
if errorlevel 1 exit /b 1

echo [3/4] Deploying runtime...
copy /y "%SDKROOT%\x64\WebView2Loader.dll" "%OUT%\WebView2Loader.dll" >nul

echo [4/4] Generating mediaeye.ini ...
if not exist "%OUT%\mediaeye.ini" (
    echo server_dir=E:/media-monitor> "%OUT%\mediaeye.ini"
    echo python=E:/media-monitor/.venv/Scripts/python.exe>> "%OUT%\mediaeye.ini"
    echo port=3310>> "%OUT%\mediaeye.ini"
    echo url=http://127.0.0.1:3310>> "%OUT%\mediaeye.ini"
)

echo.
echo ============================================
echo   BUILD OK: %OUT%\MediaEyeBrowser.exe
echo ============================================
endlocal
