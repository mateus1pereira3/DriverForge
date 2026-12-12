@echo off
REM Abre o DriverForge com privilegios de administrador
REM (necessario para instalar drivers, backup e ponto de restauro).
powershell -ExecutionPolicy Bypass -File "%~dp0launch.ps1" -Admin
