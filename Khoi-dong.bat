@echo off
chcp 65001 >nul
title Tro ly phan cong van
cd /d "%~dp0"
set PYTHONUTF8=1
python may_chu.py %*
if errorlevel 1 pause
