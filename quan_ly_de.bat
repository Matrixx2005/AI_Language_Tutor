@echo off
rem Bam dup de quan ly De luyen: mo backend, web hoc va trang quan ly voi quyen admin cho email ban nhap.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -Admin %*
pause
