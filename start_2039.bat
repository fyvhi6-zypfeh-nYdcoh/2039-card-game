@echo off
chcp 65001 >nul
title 2039: 军科纪元 - 启动器
echo 正在启动 2039: 军科纪元...
echo.

:: 检查 PowerShell 是否可用
where powershell >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误: 未找到 PowerShell
    pause
    exit /b 1
)

:: 执行 PowerShell 脚本
powershell -ExecutionPolicy Bypass -File "%~dp0start_2039.ps1"

if %errorlevel% neq 0 (
    echo.
    echo 启动失败，请检查错误信息
    pause
)
