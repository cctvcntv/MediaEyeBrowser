@echo off
REM ---- MiniMT 本地翻译服务：冻结为单文件 exe（PyInstaller）----
REM 依赖：tools\MiniMT\.venv 已安装 ctranslate2 + sentencepiece + pyinstaller
REM 产物：tools\MiniMT\MiniMT.exe（约 45MB，纯 CPU 推理，模型目录外置）
setlocal
set HERE=%~dp0
cd /d "%HERE%"

set PY=%HERE%.venv\Scripts\python.exe
set PYI=%HERE%.venv\Scripts\pyinstaller.exe
set SP=%HERE%.venv\Lib\site-packages

if not exist "%PY%" (
    echo [ERROR] 未找到 .venv，请先执行：
    echo         uv venv --python 3.11 .venv
    echo         set UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
    echo         uv pip install --python .venv\Scripts\python.exe ctranslate2 sentencepiece pyinstaller
    exit /b 1
)
if not exist "%PYI%" (
    echo [ERROR] 未安装 pyinstaller：uv pip install --python .venv\Scripts\python.exe pyinstaller
    exit /b 1
)

echo [1/2] 清理旧产物
if exist _pyi_build rmdir /s /q _pyi_build
if exist dist rmdir /s /q dist

echo [2/2] 打包 MiniMT.exe
REM 必须显式带入 ctranslate2 的 DLL 与 sentencepiece 的原生 pyd（PyInstaller 自动分析会漏）
"%PYI%" --noconfirm --onefile --name MiniMT ^
    --add-binary "%SP%\ctranslate2\ctranslate2.dll;ctranslate2" ^
    --add-binary "%SP%\ctranslate2\libiomp5md.dll;ctranslate2" ^
    --add-binary "%SP%\sentencepiece\_sentencepiece.cp311-win_amd64.pyd;sentencepiece" ^
    --distpath dist --workpath _pyi_build --specpath _pyi_build server.py
if errorlevel 1 exit /b 1

copy /y dist\MiniMT.exe "%HERE%MiniMT.exe" >nul
echo.
echo [OK] 输出：%HERE%MiniMT.exe
echo      模型目录（外置，不入包）：%HERE%models\
echo      首次部署请执行：python fetch_models.py install en-zh
echo.
echo 自检：MiniMT.exe --port 18462 --models-dir "%HERE%models"
echo       curl http://127.0.0.1:18462/health
endlocal
