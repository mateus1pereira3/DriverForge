@echo off
REM Abre o DriverForge (modo normal: análise, drivers, sistema).
start "" powershell -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0launch.ps1"
