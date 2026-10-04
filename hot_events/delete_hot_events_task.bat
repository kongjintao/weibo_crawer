@echo off
set TASK_NAME=HotEventsSpider
set "SCRIPT_DIR=%~dp0"
set "TASK_SCRIPT=%SCRIPT_DIR%hot_events_exec.bat"

:: 删除任务
schtasks /Delete /TN "%TASK_NAME%" /F

:: 删除创建的执行脚本
if exist "%TASK_SCRIPT%" del "%TASK_SCRIPT%"

echo.
echo [√] 已删除任务 %TASK_NAME% 和关联执行脚本
pause
