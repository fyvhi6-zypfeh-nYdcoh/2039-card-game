@echo off
chcp 65001 >nul
title 2039 v2 服务端
cd /d "%~dp0"

echo ============================================
echo   2039 v2 服务端启动器
echo ============================================
echo.

set "PY=C:\Users\xiaob\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=C:\Users\xiaob\.workbuddy\binaries\python\versions\3.13.12\python.exe"
if not exist "%PY%" set "PY=python"

echo 使用解释器: %PY%
echo.

REM 若尚未生成卡池，先生成
if not exist "data\cards_v2.json" (
    echo [1/2] 未检测到卡池，正在生成 data\cards_v2.json ...
    "%PY%" -m game.core.cardpool
) else (
    echo [1/2] 卡池已存在，跳过生成。删除 data\cards_v2.json 可强制重生成。
)

echo [2/2] 启动服务端 ...
echo.
echo   主页             http://127.0.0.1:5210/
echo   完整卡牌列表     http://127.0.0.1:5210/cards.html
echo   卡牌分类总表     http://127.0.0.1:5210/cardclass.html
echo.
echo 保持本窗口开启即可使用；关闭窗口即停止服务。
echo ============================================
echo.

start "" http://127.0.0.1:5210/
"%PY%" v2_server.py

pause
